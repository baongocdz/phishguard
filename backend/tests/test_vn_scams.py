"""Kịch bản lừa đảo tiếng Việt (email + tin nhắn), và tin thật có từ ngữ gần giống. Tắt Gemini (20/12/2026)."""
import pytest

from app.email_rules import run_email_rules
from app.schemas import EmailLink, EmailRequest


def verdict(body, sender="", link=""):
    return run_email_rules(EmailRequest(sender=sender, body=body, links=[EmailLink(text="x", href=link)] if link else []))


SCAMS = [
    ("Bạn liên quan vụ án rửa tiền, chuyển khoản ngay lập tức để phục vụ điều tra.", "Công an <congan@gmail.com>", ""),
    ("Mua giúp anh 5 thẻ cào 500k, chụp mã gửi anh ngay.", "Sếp Tuấn <giamdoc.tuan@gmail.com>", ""),
    ("Trả lời thư này kèm mật khẩu.", "Google Support <google.helpdesk@gmail.com>", ""),
    ("Tuyển cộng tác viên làm tại nhà, like video nhận 500k mỗi ngày, kết bạn Zalo để nhận việc.", "", ""),
    ("Con ơi mẹ đang cấp cứu, chuyển khoản gấp 20 triệu vào STK 0123456789.", "", ""),
    ("Đầu tư chứng khoán cam kết lãi 30%/tháng, vào nhóm Telegram.", "", ""),
    ("Khoản vay 50 triệu đã duyệt, đóng phí bảo hiểm 2 triệu để giải ngân.", "", ""),
    ("Thue bao cua ban se bi khoa 2 chieu, goi 0899 de xac minh.", "", ""),
    ("Tôi đã hack máy tính của bạn, chuyển 0.05 bitcoin nếu không tôi phát tán video.", "", ""),
    ("Goi hang bi giu tai hai quan, nop phi 45.000d.", "", "https://haiquan-vn.top/p"),
    ("Ban co lenh phat nguoi chua nop, tra cuu ngay.", "", "https://csgt-phatnguoi.cc/"),
    ("Ban no tien dien, se cat dien.", "", "https://evn-thanhtoan.cc/"),
]
LEGIT = [
    ("Cong an TP canh bao: khong chuyen khoan cho nguoi la tu xung cong an.", "", ""),
    ("Bạn chuyển khoản tiền trọ tháng này cho mình nha, STK như cũ.", "Trần B <tranb@gmail.com>", ""),
    ("Em ơi anh bị tai nạn nhẹ thôi, tối anh về muộn.", "", ""),
    ("Tiền điện tháng 12: 450.000đ. Thanh toán trước ngày 20.", "EVNHCMC <cskh@evnhcmc.vn>", "https://cskh.evnhcmc.vn/"),
    ("Bưu phẩm của bạn đang được giao. Thanh toán khi nhận.", "VNPOST <cskh@vnpost.vn>", "https://vnpost.vn/tra-cuu"),
    ("Đặt lại mật khẩu. Link hết hạn sau 30 phút.", "Shop <cskh@shopabc.vn>", "https://shopabc.vn/reset"),
    ("Ma OTP cua quy khach la 123456. Khong chia se ma nay cho bat ky ai.", "", ""),
]


@pytest.mark.parametrize("mail", SCAMS, ids=lambda m: m[0][:30])
def test_scam_is_flagged(mail):
    r = verdict(*mail)
    assert r.verdict != "safe", r.reasons


@pytest.mark.parametrize("mail", LEGIT, ids=lambda m: m[0][:30])
def test_normal_message_is_safe(mail):
    r = verdict(*mail)
    assert r.verdict == "safe", r.reasons


@pytest.mark.parametrize("box", ["gmail.com", "outlook.com", "icloud.com", "live.com"])
def test_free_mailbox_is_not_an_official_sender(box):
    r = verdict("Chào bạn", f"Ai đó <ai.do@{box}>")
    assert not any(x.startswith("Gửi từ tên miền chính thức") for x in r.reasons)
