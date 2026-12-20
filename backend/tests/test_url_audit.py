"""Rà báo nhầm / bỏ sót của link và mã QR (20/12/2026, xem docs/GHI_CHU_DU_AN.md). Mã QR chứa link đi cùng luồng /analyze."""
import pytest

from app import domain_age
from app.domains import registrable_domain
from app.heuristics import has_userinfo
from tests.test_api import make_client

OLD = {"krafton.com", "azdigi.com", "net.pl", "vh.net.pl", "weeblysite.com"}


@pytest.fixture(autouse=True)
def ages(monkeypatch):
    async def age(host):
        return 5000 if registrable_domain(host) in OLD else None
    monkeypatch.setattr(domain_age, "age_days", age)


def verdict(url, kind="page"):
    host = url.split("://")[1].split("/")[0].split("?")[0].split("@")[-1]
    c, _ = make_client()
    return c.post("/analyze", json={
        "url": url, "hostname": host, "protocol": url.split("//")[0], "title": "", "formCount": 1, "kind": kind,
        "hasPasswordField": True, "linkCount": 0, "externalLinkCount": 0, "collectedAt": 0}).json()


@pytest.mark.parametrize("kind", ["page", "qr", "manual"])
@pytest.mark.parametrize("url", [
    "https://www.tiktok.com/@vtv24news", "https://www.youtube.com/@VTV24", "https://medium.com/@a/b",
    "https://www.google.com/maps/@10.98,106.67,15z", "https://www.npmjs.com/package/@angular/core",
    "https://accounts.google.com/v3/signin?Email=a@gmail.com", "https://lpbank.com.vn/", "https://abbank.vn/",
    "https://online.acb.com.vn/", "https://accounts.krafton.com/", "https://my.azdigi.com/login",
    "https://phishguard-backend-g3w0.onrender.com/",
])
def test_real_site_is_safe(url, kind):
    r = verdict(url, kind)
    assert r["verdict"] == "safe", r["reasons"]


@pytest.mark.parametrize("kind", ["page", "qr"])
@pytest.mark.parametrize("url", [
    "https://vietcombank.com.vn@evil-site.top/login", "https://wwwroblox.com.pl/users/1/profile",
    "https://belep-telekom-hu.vh23952.vh.net.pl/", "https://updatebtemail.weeblysite.com/",
    "https://tpbamk.vn/", "https://tpbank-xacminh.com/", "https://vietcombank.id.vn/", "https://accounts-krafton.top/",
])
def test_phishing_link_is_flagged(url, kind):
    r = verdict(url, kind)
    assert r["verdict"] != "safe", r


def test_userinfo_only_before_host():
    assert has_userinfo("https://paypal.com@evil.com/") and has_userinfo("http://a:b@evil.com?x=1")
    assert not has_userinfo("https://evil.com?u=a@b") and not has_userinfo("https://x.com/@a")


def test_public_suffixes():
    assert registrable_domain("a.b.id.vn") == "b.id.vn" and registrable_domain("x.y.my.id") == "y.my.id"
    assert registrable_domain("a.vietcombank.com.vn") == "vietcombank.com.vn" and registrable_domain("id.vn") == "id.vn"
