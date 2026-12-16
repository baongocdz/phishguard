"""Cho backend trên Render gọi được mô hình đang chạy ở máy này (LM Studio) qua Cloudflare Tunnel.

Chạy: bấm đúp `chay_ai.bat` ở thư mục gốc (hoặc `python -m scripts.share_ai` trong backend/). Để cửa sổ mở suốt buổi demo.

    Render --(https + key)--> Cloudflare --> cổng gác (file này, 127.0.0.1:1235) --> LM Studio (127.0.0.1:1234)

Không mở thẳng LM Studio ra internet vì nó nhận mọi yêu cầu, kể cả tải / gỡ model. Cổng gác chỉ cho đúng một việc:
POST /v1/chat/completions, có key đúng, model cố định, giới hạn độ dài. Không ghi lại nội dung chat."""
import ctypes
import hmac
import itertools
import os
import re
import shutil
import subprocess
import sys
import threading
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Literal

import httpx
import uvicorn
from fastapi import Depends, FastAPI, Header, HTTPException, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field
from pymongo import MongoClient
from pymongo.errors import PyMongoError

from app.config import settings

LM_STUDIO = "http://127.0.0.1:1234/v1"
PORT = 1235
MODEL_KEY = "phishguard-qwen3-4b"
MAX_TOKENS = 400
MAX_TOTAL_CHARS = 20000  # system prompt + đoạn chat dài nhất backend gửi vẫn dưới mức này

gate = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)


# ---------- Hiển thị luồng dữ liệu ----------
# Chỉ in số liệu (độ dài, số token, thời gian), KHÔNG in nội dung chat, địa chỉ IP hay key: web hứa không lưu nội dung chat.
GREEN, RED, CYAN, YELLOW, GRAY, BOLD = "32", "31", "36", "33", "90", "1"
REJECTED = {401: "sai key hoặc thiếu key", 404: "chức năng không được mở", 405: "chức năng không được mở",
            413: "nội dung quá dài", 422: "dữ liệu sai định dạng"}
_count = itertools.count(1)


def paint(text: str, color: str) -> str:
    return f"\033[{color}m{text}\033[0m"


def show(n: int, color: str, route: str, detail: str) -> None:
    print(f"{paint(time.strftime('%H:%M:%S'), GRAY)} {paint(f'#{n:<3}', BOLD)} {paint(f'{route:<34}', color)} {detail}", flush=True)


WIDTH = 66


def machine_specs() -> list[str]:
    """Cấu hình máy để in lên sơ đồ. Không lấy tên máy hay tên người dùng."""
    script = ("(Get-CimInstance Win32_Processor | Select -First 1).Name; "
              "(Get-CimInstance Win32_VideoController | Sort AdapterRAM -Desc | Select -First 1).Name; "
              "[math]::Round((Get-CimInstance Win32_ComputerSystem).TotalPhysicalMemory / 1GB)")
    try:
        out = subprocess.run(["powershell", "-NoProfile", "-Command", script], capture_output=True, text=True, timeout=20).stdout
        cpu, gpu, ram = [x.strip() for x in out.strip().splitlines()][:3]
        return [f"CPU: {cpu}", f"Card đồ họa: {gpu} (chạy mô hình AI)", f"RAM: {ram} GB"]
    except (OSError, ValueError, subprocess.SubprocessError):
        return []


def banner(specs: list[str]) -> str:
    def box(title: str, lines: list[str]) -> list[str]:
        return [f"  ╔═ {title} " + "═" * (WIDTH - len(title) - 3) + "╗",
                *(f"  ║ {x[:WIDTH - 2]:<{WIDTH - 2}} ║" for x in lines), "  ╚" + "═" * WIDTH + "╝"]
    def link(how: str) -> list[str]:
        return [f"          │ {'câu hỏi (' + how + ')':<30} ▲ câu trả lời", f"          ▼ {'':<30} │"]
    return "\n".join([
        *box("NGƯỜI DÙNG", ["Trang web PhishGuard / tiện ích Chrome"]), *link("HTTPS"),
        *box("MÁY CHỦ WEB (Render)", ["Quét link, chấm điểm, gọi trợ lý AI"]), *link("HTTPS + key"),
        *box("ĐƯỜNG HẦM (Cloudflare Tunnel)", ["Nối Render tới máy chủ AI, không mở cổng trên modem"]), *link("tunnel mã hóa"),
        *box("MÁY CHỦ AI (máy tính cá nhân này)",
             ["Cổng gác :1235  kiểm tra key, chỉ mở chức năng chat",
              "LM Studio :1234 chạy mô hình Qwen3-4B đã fine-tune", *specs]), ""])


@gate.middleware("http")
async def show_rejected(request: Request, call_next):
    request.state.n = next(_count)
    response = await call_next(request)
    if reason := REJECTED.get(response.status_code):
        show(request.state.n, RED, "Internet ──X MÁY CHỦ AI", f"TỪ CHỐI {response.status_code}: {reason}")
    return response


class Message(BaseModel):
    role: Literal["system", "user", "assistant"]
    content: str


class Completion(BaseModel):
    """Chỉ nhận các trường này; trường khác (model, stream, tools...) bị bỏ qua."""
    messages: list[Message] = Field(min_length=1, max_length=12)
    max_tokens: int = Field(default=MAX_TOKENS, ge=1)


def check_key(authorization: str = Header(default="")) -> None:
    expected = f"Bearer {settings.llm_api_key}"
    if not settings.llm_api_key or not hmac.compare_digest(authorization.encode(), expected.encode()):
        raise HTTPException(status_code=401, detail="Sai key.")


async def _forward(body: dict) -> tuple[int, dict]:
    async with httpx.AsyncClient(timeout=httpx.Timeout(settings.llm_timeout_seconds, connect=5.0)) as client:
        res = await client.post(f"{LM_STUDIO}/chat/completions", json=body)
        return res.status_code, res.json()


@gate.post("/v1/chat/completions", dependencies=[Depends(check_key)])
async def completions(req: Completion, request: Request):
    n, chars = request.state.n, sum(len(m.content) for m in req.messages)
    if chars > MAX_TOTAL_CHARS:
        raise HTTPException(status_code=413, detail="Nội dung quá dài.")
    show(n, CYAN, "Cloudflare ──> MÁY CHỦ AI", f"key đúng, {len(req.messages)} tin nhắn, {chars} ký tự")
    show(n, YELLOW, "Cổng gác ──> LM Studio", f"mô hình '{settings.llm_model}' đang soạn câu trả lời...")
    start = time.monotonic()
    try:
        status, data = await _forward({
            "model": settings.llm_model, "messages": [m.model_dump() for m in req.messages],
            "temperature": 0, "repeat_penalty": 1.0, "max_tokens": min(req.max_tokens, MAX_TOKENS),
        })
    except (httpx.HTTPError, ValueError):
        show(n, RED, "LM Studio ──X Cổng gác", "mô hình không trả lời, web sẽ chuyển sang Gemini")
        raise HTTPException(status_code=502, detail="Mô hình không trả lời.")
    usage = (data.get("usage") if isinstance(data, dict) else None) or {}
    show(n, GREEN if status == 200 else RED, "MÁY CHỦ AI ──> Cloudflare ──> Web",
         f"mã {status}, {time.monotonic() - start:.1f} giây, đọc {usage.get('prompt_tokens', '?')} token, "
         f"viết {usage.get('completion_tokens', '?')} token")
    return JSONResponse(data, status_code=status)


# ---------- Khởi động ----------
def find_exe(name: str, *places: str) -> str:
    for p in (shutil.which(name), *places):
        if p and Path(p).exists():
            return str(p)
    sys.exit(f"Không tìm thấy {name}. Hãy cài trước rồi chạy lại.")


def start_model() -> None:
    lms = find_exe("lms", str(Path.home() / ".lmstudio/bin/lms.exe"))

    def run(*args: str) -> str:
        res = subprocess.run([lms, *args], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=180)
        return res.stdout + res.stderr

    run("server", "start", "--port", "1234")
    if not re.search(rf"^{re.escape(settings.llm_model)}\s", run("ps"), re.M):
        print("Đang nạp mô hình vào card đồ họa (khoảng nửa phút)...")
        out = run("load", MODEL_KEY, "--identifier", settings.llm_model, "--context-length", "4096", "--gpu", "max",
                  "--parallel", "1", "-y")
        if not re.search(rf"^{re.escape(settings.llm_model)}\s", run("ps"), re.M):
            sys.exit(f"Không nạp được mô hình:\n{out}")
    print("[1/3] Mô hình đã sẵn sàng.")


def start_gate() -> None:
    server = uvicorn.Server(uvicorn.Config(gate, host="127.0.0.1", port=PORT, log_level="warning"))
    threading.Thread(target=server.run, daemon=True).start()
    for _ in range(50):
        if server.started:
            print("[2/3] Cổng gác đã bật.")
            return
        time.sleep(0.1)
    sys.exit(f"Không mở được cổng {PORT} (có thể chương trình này đang chạy ở cửa sổ khác).")


def start_tunnel() -> tuple[subprocess.Popen, str]:
    exe = find_exe("cloudflared", r"C:\Program Files (x86)\cloudflared\cloudflared.exe",
                   r"C:\Program Files\cloudflared\cloudflared.exe")
    proc = subprocess.Popen([exe, "tunnel", "--no-autoupdate", "--url", f"http://127.0.0.1:{PORT}"],
                            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace")
    found, connected, lines = {}, threading.Event(), []

    def read() -> None:  # phải đọc suốt, không thì cloudflared bị nghẽn khi bộ đệm đầy
        for line in proc.stdout:
            if not connected.is_set():
                lines.append(line)
            if m := re.search(r"https://(?!api\.)[a-z0-9-]+\.trycloudflare\.com", line):
                found["url"] = m.group(0)
            if "Registered tunnel connection" in line:
                connected.set()
        connected.set()

    threading.Thread(target=read, daemon=True).start()
    if not connected.wait(60) or "url" not in found or proc.poll() is not None:
        proc.terminate()
        sys.exit("Không mở được tunnel:\n" + "".join(lines[-15:]))
    return proc, found["url"]


def self_test(url: str) -> bool:
    """Gọi qua internet như Render sẽ gọi. Tên miền mới cần vài giây mới dùng được."""
    body = {"messages": [{"role": "user", "content": "Có nên đưa mã OTP cho người khác không? Trả lời một câu."}]}
    time.sleep(5)
    for _ in range(12):
        try:
            res = httpx.post(f"{url}/v1/chat/completions", json=body, timeout=60,
                             headers={"Authorization": f"Bearer {settings.llm_api_key}"})
            if res.status_code == 200:
                return httpx.post(f"{url}/v1/chat/completions", json=body, timeout=20).status_code == 401
        except httpx.HTTPError:
            pass
        time.sleep(5)
    return False


def publish(url: str) -> bool:
    """Ghi địa chỉ vào MongoDB mà web đang dùng; backend trên Render đọc ở mỗi câu hỏi (app/chat.py)."""
    try:
        with MongoClient(settings.mongo_uri, serverSelectionTimeoutMS=15000) as client:
            client[settings.db_name]["runtime"].update_one(
                {"key": "llm_url"}, {"$set": {"url": f"{url}/v1", "at": datetime.now(timezone.utc)}}, upsert=True)
        return True
    except PyMongoError as err:
        print(f"Không ghi được địa chỉ vào MongoDB ({type(err).__name__}).")
        return False


def unpublish(url: str) -> None:
    """Chỉ xóa địa chỉ của chính lần chạy này, không xóa của cửa sổ mở sau."""
    try:
        with MongoClient(settings.mongo_uri, serverSelectionTimeoutMS=5000) as client:
            client[settings.db_name]["runtime"].delete_one({"key": "llm_url", "url": f"{url}/v1"})
    except PyMongoError:
        pass  # địa chỉ cũ không gọi được thì web tự chuyển sang Gemini


def main() -> None:
    os.system("")  # bật màu ANSI trong cửa sổ cmd
    print(paint("PHISHGUARD - MÁY CHỦ AI", BOLD) + "\n" + banner(machine_specs()))
    if len(settings.llm_api_key) < 24:
        sys.exit("Thiếu PHISHGUARD_LLM_API_KEY (ít nhất 24 ký tự) trong backend/.env.")
    start_model()
    start_gate()
    proc, url = start_tunnel()
    try:
        ok = self_test(url)
        print("[3/3] Tunnel đã mở, đã thử gọi qua internet: " + ("chạy tốt." if ok else "CHƯA được, đợi một phút rồi thử lại."))
        if publish(url):
            print("\nĐã báo địa chỉ mới cho web PhishGuard, KHÔNG cần sửa gì trên Render.")
        else:
            print(f"Hãy đặt tay trên Render > phishguard-backend > Environment:\n\n  PHISHGUARD_LLM_URL = {url}/v1\n")
        print("Để cửa sổ này mở; bấm Ctrl+C để tắt.\n\n" + paint("LUỒNG DỮ LIỆU (không hiện nội dung chat)", BOLD))
        if sys.platform == "win32":  # giữ máy không tự ngủ khi đang chia sẻ
            ctypes.windll.kernel32.SetThreadExecutionState(0x80000000 | 0x00000001)
        proc.wait()
        print("Tunnel đã bị ngắt. Chạy lại chương trình và web sẽ tự nhận địa chỉ mới.")
    except KeyboardInterrupt:
        print("Đã tắt. Chat trên web chuyển sang Gemini.")
    finally:
        proc.terminate()
        unpublish(url)


if __name__ == "__main__":
    main()
