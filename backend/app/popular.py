"""Tên miền phổ biến (Tranco top 10.000, đã bỏ nền tảng bị lạm dụng): học máy không cộng điểm.
Danh sách sinh bằng scripts/build_popular.py, xem lý do ở đó."""
from pathlib import Path

from .domains import registrable_domain

PATH = Path(__file__).with_name("popular_domains.txt")
# Ngân hàng, cơ quan, dịch vụ lớn ở VN không có trong Tranco top 10.000. Thêm tay vì đuôi .vn không tra được tuổi
# (RDAP). Chỉ thêm tên miền chính thức biết chắc, không thêm nơi người dùng tự tạo trang.
VN_KNOWN = frozenset({
    "acb.com.vn", "vib.com.vn", "msb.com.vn", "shb.com.vn", "ocb.com.vn", "seabank.com.vn", "eximbank.com.vn",
    "lpbank.com.vn", "lienvietpostbank.com.vn", "ncb-bank.vn", "namabank.com.vn", "scb.com.vn", "abbank.vn",
    "cake.vn", "timo.vn", "vnpt.com.vn", "fpt.vn", "evn.com.vn", "vnpost.vn", "ghn.vn", "ghtk.vn", "jtexpress.vn",
    "vietnamairlines.com", "vietjetair.com", "bambooairways.com", "dsvn.vn", "tiki.vn", "sendo.vn",
    "thegioididong.com", "dienmayxanh.com", "bachhoaxanh.com", "fptshop.com.vn", "cellphones.com.vn", "fahasa.com",
    "nhathuoclongchau.com.vn", "vinmec.com", "vnexpress.net", "tuoitre.vn", "thanhnien.vn", "dantri.com.vn",
    "vietnamnet.vn", "topcv.vn", "vietnamworks.com", "misa.vn", "vnggames.com", "zingmp3.vn", "fptplay.vn",
})
_domains: frozenset[str] | None = None


def is_popular(host: str) -> bool:
    global _domains
    if _domains is None:
        lines = PATH.read_text(encoding="utf-8").splitlines() if PATH.exists() else []
        _domains = frozenset(d for d in lines if d and not d.startswith("#"))
    base = registrable_domain(host)
    return base in _domains or base in VN_KNOWN
