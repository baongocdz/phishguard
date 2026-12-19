import asyncio
from contextlib import asynccontextmanager
from pathlib import Path
from urllib.parse import urlsplit

from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pymongo import ASCENDING, DESCENDING, AsyncMongoClient

from . import accounts, admin, chat, gemini_client, page_facts, service, threatfeeds
from .config import settings
from .deps import get_db
from .rate_limit import client_ip, limit_by_ip, limit_chat_by_ip
from .schemas import (AccountCheckResponse, AccountRequest, AnalyzeRequest, AnalyzeResponse, ChatRequest,
                      ChatResponse, EmailRequest,
                      PredictUrlRequest, PredictUrlResponse, ReportRequest)

WEB_DIR = Path(__file__).parent / "web"
EVAL_DIR = Path(__file__).parent.parent / "eval" / "results"


@asynccontextmanager
async def lifespan(app: FastAPI):
    client = AsyncMongoClient(settings.mongo_uri)
    db = client[settings.db_name]
    await db["whitelist"].create_index([("domain", ASCENDING)], unique=True)
    await db["blacklist"].create_index([("domain", ASCENDING)], unique=True)
    await db["cache"].create_index([("key", ASCENDING)], unique=True)
    # TTL index: MongoDB tự xóa bản ghi cache cũ (kiểm tra mỗi ~60 giây)
    await db["cache"].create_index(
        [("created_at", ASCENDING)], expireAfterSeconds=settings.cache_ttl_seconds
    )
    # Lịch sử kiểm tra cho dashboard, tự xóa sau 90 ngày.
    await db["events"].create_index([("at", DESCENDING)], expireAfterSeconds=90 * 24 * 3600)
    await db["reports"].create_index([("at", DESCENDING)])
    await db["account_reports"].create_index([("bank", ASCENDING), ("account", ASCENDING), ("at", DESCENDING)])
    await db["scam_accounts"].create_index([("bank", ASCENDING), ("account", ASCENDING)], unique=True)
    app.state.db = db
    # Cập nhật danh sách đen từ OpenPhish ở nền (không chặn khởi động).
    feed_task = asyncio.create_task(threatfeeds.sync_if_stale(db))
    yield
    feed_task.cancel()
    await client.close()


app = FastAPI(title="PhishGuard API", version="0.2.0", lifespan=lifespan)

# Extension gửi JSON nên trình duyệt sẽ preflight (OPTIONS) trước khi POST.
app.add_middleware(
    CORSMiddleware,
    allow_origins=[o.strip() for o in settings.cors_origins.split(",") if o.strip()],
    allow_methods=["GET", "POST", "DELETE", "OPTIONS"],
    allow_headers=["Content-Type", "X-Admin-Token"],
)
app.include_router(admin.router)


# Trang web và file tĩnh: bắt trình duyệt hỏi lại server mỗi lần (không đổi thì chỉ nhận 304).
# Không có header này, trình duyệt tự giữ style.css cũ hàng giờ → HTML mới + CSS cũ là vỡ giao diện.
@app.middleware("http")
async def no_stale_web_files(request: Request, call_next):
    response = await call_next(request)
    path = request.url.path
    if request.method == "GET" and (path in ("/", "/about", "/dashboard", "/manifest.webmanifest")
                                    or path.startswith("/static/")):
        response.headers.setdefault("Cache-Control", "no-cache")
    return response


app.mount("/static", StaticFiles(directory=WEB_DIR), name="static")
# Ảnh ROC / ma trận nhầm lẫn của phần đánh giá, cho trang /about.
if EVAL_DIR.is_dir():
    app.mount("/eval", StaticFiles(directory=EVAL_DIR), name="eval")


@app.get("/health")
async def health():
    # "gemini": lớp AI có đang chạy không (hết hạn mức thì tạm ngừng) — xem trước khi demo.
    return {"status": "ok", "gemini": gemini_client.status()}


@app.post("/analyze", response_model=AnalyzeResponse, dependencies=[Depends(limit_by_ip)])
async def analyze(req: AnalyzeRequest, db=Depends(get_db)):
    result = await service.analyze(db, req)
    await service.record_event(db, req.kind, req.hostname.lower(), result)
    return result


@app.post("/analyze-email", response_model=AnalyzeResponse, dependencies=[Depends(limit_by_ip)])
async def analyze_email(req: EmailRequest, db=Depends(get_db)):
    result = await service.analyze_email(db, req)
    await service.record_event(db, "email", service.sender_domain(req), result)
    return result


@app.post("/predict-url", response_model=PredictUrlResponse, dependencies=[Depends(limit_by_ip)])
async def predict_url(req: PredictUrlRequest):
    """Chỉ mô hình học máy chấm tên miền (không qua luật, danh sách, Gemini) — để thử / so sánh mô hình.
    Kết luận đầy đủ dùng /analyze."""
    return service.predict_url(req.url)


@app.post("/chat", response_model=ChatResponse, dependencies=[Depends(limit_chat_by_ip)])
async def ask_assistant(req: ChatRequest, db=Depends(get_db)):
    """Trợ lý an toàn thông tin (mô hình đã fine-tune, dự phòng Gemini). 503 = cả hai đều không dùng được."""
    if req.messages[-1].role != "user":
        raise HTTPException(status_code=422, detail="Tin nhắn cuối phải là câu hỏi của người dùng.")
    scan = None
    if req.url:
        try:
            parts = urlsplit(req.url)
            host = (parts.hostname or "").lower()
        except ValueError:
            host = ""
        if not host or len(host) > 253 or parts.scheme not in ("http", "https"):
            raise HTTPException(status_code=422, detail="Đường link không hợp lệ.")
        scan = await service.analyze(db, AnalyzeRequest(url=req.url, hostname=host, protocol=parts.scheme + ":",
                                                        kind="manual"))
    if scan and req.page and req.page.text.strip():
        known = await page_facts.page_facts(req.url, req.page, scan)
        await chat.refresh_shared_url(db)
        try:
            text, source = await chat.reply_about_page(req.messages, req.page.text, scan, known)
            return ChatResponse(reply=text, source=source, verdict=scan.verdict, read_page=True)
        except chat.ChatUnavailable:
            raise HTTPException(status_code=503, detail="Trợ lý AI đang tạm nghỉ.")
    facts = await page_facts.page_facts(req.url, req.page, scan) if scan and req.page else []
    await chat.refresh_shared_url(db)
    try:
        info = page_facts.instruction(req.url, req.page, scan, facts) if facts else ""
        # Trang sạch: không đưa <scan_result>, vì thấy "safe" là mô hình trả về câu mẫu giống nhau ở mọi trang.
        shown = None if facts and page_facts.is_clean(scan) else scan
        text, source = await chat.reply(req.messages, req.url, shown, info)
        return ChatResponse(reply=text, source=source, verdict=scan.verdict if scan else None, facts=facts)
    except chat.ChatUnavailable:
        if facts:  # AI tắt thì thông tin tra được vẫn có ích
            return ChatResponse(reply="", source="none", verdict=scan.verdict, facts=facts)
        raise HTTPException(status_code=503, detail="Trợ lý AI đang tạm nghỉ.")


@app.post("/report", dependencies=[Depends(limit_by_ip)])
async def report(req: ReportRequest, request: Request, db=Depends(get_db)):
    await service.save_report(db, req, client_ip(request))
    return {"ok": True}


@app.post("/check-account", response_model=AccountCheckResponse, dependencies=[Depends(limit_by_ip)])
async def check_account(req: AccountRequest, db=Depends(get_db)):
    """Số tài khoản trong mã VietQR có bị cộng đồng / quản trị viên báo lừa đảo không."""
    return await accounts.check_account(db, req)


@app.post("/report-account", dependencies=[Depends(limit_by_ip)])
async def report_account(req: AccountRequest, request: Request, db=Depends(get_db)):
    await accounts.save_account_report(db, req, client_ip(request))
    return {"ok": True}


# Trang web: kiểm tra URL / QR / email cho mọi người, và dashboard quản trị.
@app.get("/", include_in_schema=False)
async def home():
    return FileResponse(WEB_DIR / "index.html")


@app.get("/manifest.webmanifest", include_in_schema=False)
async def manifest():
    return FileResponse(WEB_DIR / "manifest.webmanifest", media_type="application/manifest+json")


@app.get("/sw.js", include_in_schema=False)
async def service_worker():
    return FileResponse(WEB_DIR / "sw.js", media_type="text/javascript",
                        headers={"Cache-Control": "no-cache"})


@app.get("/about", include_in_schema=False)
async def about():
    return FileResponse(WEB_DIR / "about.html")


@app.get("/public-stats")
async def public_stats(db=Depends(get_db)):
    """Số liệu công khai cho trang /about: chỉ con số tổng, không có tên miền."""
    return await service.public_stats(db, EVAL_DIR / "metrics.csv")


@app.get("/dashboard", include_in_schema=False)
async def dashboard():
    return FileResponse(WEB_DIR / "dashboard.html")
