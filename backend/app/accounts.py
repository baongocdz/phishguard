"""Số tài khoản ngân hàng bị tố cáo lừa đảo (đọc từ mã VietQR).

Ở Việt Nam, lừa chuyển khoản (mã QR "thanh toán" dán đè, shop ảo, giả người thân) phổ biến không kém link giả.
Cộng đồng báo STK → đủ settings.report_threshold NGƯỜI KHÁC NHAU (băm IP, như báo trang web) trong
ACCOUNT_WINDOW_DAYS ngày thì cảnh báo "đáng ngờ"; quản trị viên xác nhận thì "lừa đảo".
Một người không thể tự mình bôi đen STK của người khác. STK chưa ai báo KHÔNG được gọi là "an toàn".
"""
from datetime import datetime, timedelta, timezone

from .config import settings
from .schemas import AccountCheckResponse, AccountRequest
from .service import reporter_id

ACCOUNT_WINDOW_DAYS = 90

# Mã BIN (6 số đầu trong VietQR, do NAPAS cấp) → tên ngân hàng. Chỉ để hiển thị; mã lạ vẫn tra được.
BANKS = {
    "970436": "Vietcombank", "970415": "VietinBank", "970418": "BIDV", "970405": "Agribank",
    "970407": "Techcombank", "970422": "MB Bank", "970423": "TPBank", "970403": "Sacombank",
    "970432": "VPBank", "970416": "ACB", "970441": "VIB", "970443": "SHB", "970448": "OCB",
    "970437": "HDBank", "970426": "MSB", "970431": "Eximbank", "970440": "SeABank", "970449": "LPBank",
    "970454": "BVBank", "970429": "SCB", "970409": "Bac A Bank", "970412": "PVcomBank",
    "970428": "Nam A Bank", "970425": "ABBANK", "970419": "NCB", "970433": "Vietbank",
    "970452": "KienlongBank", "970400": "Saigonbank", "970438": "BaoViet Bank", "970427": "VietABank",
}


def bank_name(bank: str) -> str:
    return BANKS.get(bank, f"ngân hàng mã {bank}")


def _key(req: AccountRequest) -> dict:
    return {"bank": req.bank, "account": req.account.upper()}


async def count_account_reporters(db, bank: str, account: str) -> int:
    since = datetime.now(timezone.utc) - timedelta(days=ACCOUNT_WINDOW_DAYS)
    ids = await db["account_reports"].distinct(
        "reporter", {"bank": bank, "account": account.upper(), "at": {"$gte": since}})
    return len([i for i in ids if i])


async def save_account_report(db, req: AccountRequest, ip: str = "") -> None:
    await db["account_reports"].insert_one({
        **_key(req), "note": req.note, "reporter": reporter_id(ip), "at": datetime.now(timezone.utc),
    })


async def check_account(db, req: AccountRequest) -> AccountCheckResponse:
    key = _key(req)
    name = bank_name(req.bank)
    reporters = await count_account_reporters(db, req.bank, req.account)
    if await db["scam_accounts"].find_one(key):
        return AccountCheckResponse(
            verdict="phishing", bank_name=name, reporters=reporters,
            reasons=[f"Số tài khoản {key['account']} ({name}) nằm trong danh sách lừa đảo đã được quản trị viên xác nhận.",
                     "Đừng chuyển tiền. Nếu đã chuyển, gọi ngay tổng đài ngân hàng để yêu cầu phong tỏa và báo công an."])
    if reporters >= settings.report_threshold:
        return AccountCheckResponse(
            verdict="suspicious", bank_name=name, reporters=reporters,
            reasons=[f"{reporters} người dùng khác nhau đã báo số tài khoản {key['account']} ({name}) là lừa đảo "
                     f"trong {ACCOUNT_WINDOW_DAYS} ngày qua.",
                     "Chỉ chuyển tiền khi bạn chắc chắn người nhận là ai (gọi điện / gặp trực tiếp để xác nhận)."])
    return AccountCheckResponse(
        verdict="unknown", bank_name=name, reporters=reporters,
        reasons=["Chưa có đủ người báo số tài khoản này. Điều đó KHÔNG có nghĩa là an toàn: "
                 "xem kỹ tên người nhận hiện trong app ngân hàng trước khi chuyển."])
