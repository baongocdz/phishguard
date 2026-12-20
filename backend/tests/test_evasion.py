"""Kẻ gian cố lách bộ lọc, và dữ liệu hỏng không được làm máy chủ lỗi (20/12/2026)."""
import pytest

from app.email_rules import is_official_and_clean, run_email_rules
from app.heuristics import fake_gov
from app.schemas import EmailLink, EmailRequest
from tests.test_api import make_client, payload

Z = "\u200b"


def rules(body="", sender="", links=()):
    return run_email_rules(EmailRequest(sender=sender, body=body, links=[EmailLink(text=t, href=h) for t, h in links]))


@pytest.mark.parametrize("body", [
    f"Tài kho{Z}ản bị kh{Z}óa, nhập mật kh{Z}ẩu",                              # ký tự ẩn
    "Your аccount is suspendеd, enter your pаsswоrd immediаtely",              # chữ Cyrillic
    "T.à.i k.h.o.ả.n b.ị k.h.ó.a, nhập mật-khẩu",                              # tách chữ
    "Tai khoan bi khoa, vao https://vietcombank-xacminh.top",                  # link nằm trong chữ
    "Tai khoan bi khoa, vao vcb-mokhoa.com/login",                             # link không có https://
    "Đề cao cảnh giác. Bạn liên quan rửa tiền, công an yêu cầu chuyển khoản vào STK 123.",
])
def test_disguised_text_is_flagged(body):
    r = rules(body)
    assert r.verdict != "safe", r.reasons


@pytest.mark.parametrize("sender", [
    '"no-reply@vietcombank.com.vn" <abc@xyz-mail.com>', "vietcombank.com.vn <abc@xyz-mail.com>", "Viеtcombank <a@xyz-mail.com>"])
def test_display_name_cannot_borrow_official_address(sender):
    r = rules("Xem thông báo.", sender)
    assert r.verdict != "safe" and not is_official_and_clean(r), r.reasons


@pytest.mark.parametrize("body", ["Привет, как дела? Встреча завтра.", "Học lúc 9h tại P.A.1, v.v. Xem tdmu.edu.vn nhé.",
                                  "Dùng Node.js và file main.py để chạy."])
def test_normal_text_is_not_flagged(body):
    r = rules(body)
    assert r.verdict == "safe", r.reasons


def test_fake_government_hosts():
    for h in ("dichvucong.gov-vn.cc", "bocongan-gov.com", "chinhphu-hotro.com", "vneid.gov.vn-capnhat.com"):
        assert fake_gov(h), h
    for h in ("dichvucong.gov.vn", "dichvucong.binhduong.gov.vn", "chinhphu.vn", "www.gov.uk", "usa.gov", "govtech.com"):
        assert not fake_gov(h), h


@pytest.mark.parametrize("url", ["http://[::1", "https://a.com:99999/", "", "https://%%%", "http://a:b:c/"])
def test_broken_addresses_do_not_crash(url):
    c, _ = make_client()
    assert c.post("/analyze", json=payload(url, "x")).status_code == 200
    assert c.post("/predict-url", json={"url": url}).status_code == 200
    assert c.post("/analyze-email", json={"body": f"xem {url}", "links": [{"text": "a", "href": url}]}).status_code == 200
