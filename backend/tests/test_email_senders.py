"""Bản tin / thông báo THẬT hay bị báo nhầm, và thư lừa đảo cố lợi dụng quy tắc "tên miền lâu năm".
Chạy cả luồng /analyze-email, học máy ép ở mức xấu nhất (99% lừa đảo), Gemini tắt, tuổi tên miền giả lập."""
import pytest

from app import domain_age, gemini_client, text_ml
from app.config import settings
from tests.test_api import make_client

# Tên miền đăng ký lâu năm nhưng không nằm trong danh sách phổ biến. Không có ở đây = mới đăng ký 5 ngày.
OLD = {"neteasegamer.com", "narakathegame.com", "albiononline.com", "smallshop.com", "shoptrack.net", "oldhacked.com",
       "weebly.com", "oldcompany.com"}


@pytest.fixture(autouse=True)
def worst_case(monkeypatch):
    async def age(host):
        return 2600 if host in OLD else 5
    monkeypatch.setattr(domain_age, "age_days", age)
    monkeypatch.setattr(text_ml, "predict", lambda text: 0.99)


def check(sender, subject, body, links):
    c, _ = make_client()
    return c.post("/analyze-email", json={"sender": sender, "subject": subject, "body": body, "links": [
        {"text": t, "href": h} for t, h in links]}).json()


LEGIT = {
    "NARAKA (tên miền anh em)": ("NetEase Gamer Premium <gm@service.netease.com>", "NARAKA collaboration goes live",
        "The Antarctic adventure goes live on November 18. Free rewards.",
        [("narakathegame.com", "https://www.neteasegamer.com/c/abc"), ("Unsubscribe", "https://www.neteasegamer.com/u/1")]),
    "Bản tin cửa hàng, link đếm lượt bấm riêng": ("Small Shop <news@mail.smallshop.com>", "Sale ends tonight",
        "Congratulations, free gift with every order. Offer expires today.",
        [("smallshop.com", "https://go.shoptrack.net/c/1"), ("Instagram", "https://www.instagram.com/smallshop")]),
    "Mã đăng nhập không có link": ("Albion Online <accounts@albiononline.com>", "Your login code",
        "Your code is 123456. It will expire soon. Never share your password.", []),
    "Đặt lại mật khẩu, kèm link mạng xã hội": ("Albion Online <accounts@albiononline.com>", "Reset your password",
        "Reset your password immediately.", [("Reset", "https://albiononline.com/reset"),
                                              ("Discord", "https://discord.com/invite/albion")]),
    "Steam mã đăng nhập": ("Steam Support <noreply@steampowered.com>", "Your Steam account: Access from new computer",
        "Here is the Steam Guard code. If this wasn't you, change your password immediately.",
        [("help.steampowered.com", "https://help.steampowered.com/wizard")]),
    "Link http về chính người gửi": ("Small Shop <a@smallshop.com>", "Welcome", "Your account is ready.",
        [("Login", "http://account-login.smallshop.com/start")]),
}


@pytest.mark.parametrize("name", LEGIT)
def test_real_sender_is_safe(name):
    r = check(*LEGIT[name])
    assert r["verdict"] == "safe", r["reasons"]


# (thư, có bắt buộc kết luận "lừa đảo" không; False: ít nhất phải là "đáng ngờ")
PHISH = {
    "Chữ hiển thị paypal.com, link trang cũ bị chiếm": (("Old Co <a@oldcompany.com>", "Invoice", "Pay your invoice.",
        [("paypal.com/invoice", "https://oldhacked.com/pp")]), True),
    "Hộp thư công ty bị chiếm, link tên miền mới": (("Old Co <a@oldcompany.com>", "Mailbox full",
        "Your mailbox will expire. Confirm your password immediately.", [("Keep password", "https://mail-keep.example/x")]), True),
    "Hộp thư công ty bị chiếm, link trang cũ bị chiếm": (("Old Co <a@oldcompany.com>", "Mailbox full",
        "Your mailbox will expire. Confirm your password immediately.", [("Keep password", "https://oldhacked.com/x")]), False),
    "Trang tự tạo trên Weebly": (("Old Co <a@oldcompany.com>", "Mailbox full",
        "Your mailbox will expire. Confirm your password.", [("Keep password", "https://mailbox-keep.weebly.com/")]), True),
    "Mạo danh tên thương hiệu từ tên miền lâu năm": (("PayPal <a@oldcompany.com>", "Notice", "See your account.",
        [("Open", "https://oldcompany.com/x")]), True),
    "Đòi thẻ quà tặng, không link": (("Boss <boss@oldcompany.com>", "Urgent", "Buy a gift card and send me the code.", []), False),
    "Tên miền mới tự mua": (("Support <a@acct-help.example>", "Account locked", "Your account is locked, enter password.",
        [("Open", "https://acct-help.example/x")]), False),
    "Một link tốt che một link xấu": (("Old Co <a@oldcompany.com>", "Notice", "Confirm your password, account suspended.",
        [("Home", "https://oldcompany.com/"), ("Confirm", "https://new-evil.example/x")]), True),
    "Link hiển thị khác thật thứ nhất vô hại, thứ hai mượn Vietcombank": (("Old Co <a@oldcompany.com>", "Tin", "Xem tin.",
        [("smallshop.com", "https://go.shoptrack.net/1"), ("vietcombank.com.vn", "https://oldhacked.com/v")]), True),
}


@pytest.mark.parametrize("name", PHISH)
def test_abusing_old_domains_is_still_flagged(name):
    mail, must_be_phishing = PHISH[name]
    r = check(*mail)
    assert r["verdict"] == "phishing" if must_be_phishing else r["verdict"] != "safe", r


def test_popular_sender_is_explained():
    r = check(*LEGIT["NARAKA (tên miền anh em)"])
    assert any(c["status"] == "ok" and "netease.com" in c["text"] for c in r["checks"])


def test_gemini_is_told_which_domains_are_established(monkeypatch):
    monkeypatch.setattr(settings, "gemini_api_key", "fake-key")
    seen = []

    async def fake(prompt, system):
        seen.append(system)
        return None
    monkeypatch.setattr(gemini_client, "_classify", fake)
    check(*LEGIT["NARAKA (tên miền anh em)"])
    assert "neteasegamer.com" in seen[0] and "netease.com" in seen[0]
    check(*PHISH["Tên miền mới tự mua"][0])
    assert "acct-help" not in seen[1]
