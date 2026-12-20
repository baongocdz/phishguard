"""Thông tin riêng của từng trang cho nút "Phân tích độ an toàn" trong extension.

Tất cả do code tra ra (danh sách thương hiệu, trang phổ biến, RDAP, ô mật khẩu extension đếm được), KHÔNG do AI viết:
AI chỉ nhận các dòng này để khuyên nên làm gì. Không biết thì bỏ dòng đó, không đoán."""

from . import domain_age
from .domains import is_ip, registrable_domain, urlsplit
from .heuristics import BRANDS, USER_CONTENT, is_trusted_host
from .popular import VN_KNOWN, is_popular
from .schemas import AnalyzeResponse, PageSignals
from .service import RESTRICTED_SUFFIX
from .threatfeeds import USER_CONTENT as SHARED_PLATFORMS

NAMES = {"paypal": "PayPal", "icloud": "iCloud", "office365": "Office 365", "youtube": "YouTube", "github": "GitHub",
         "vietinbank": "VietinBank", "bidv": "BIDV", "mbbank": "MB Bank", "tpbank": "TPBank", "momo": "MoMo",
         "vpbank": "VPBank", "hdbank": "HDBank", "vnpay": "VNPAY", "vneid": "VNeID", "vinaphone": "VinaPhone",
         "mobifone": "MobiFone", "tiktok": "TikTok", "steamcommunity": "Steam", "vcb": "Vietcombank (VCB)",
         "evn": "EVN", "vnpost": "VNPost"}

# Rủi ro đặc trưng của từng loại dịch vụ, để lời khuyên cho trang chính chủ không giống hệt nhau.
_BANK = "Không đưa mã OTP cho bất kỳ ai, kể cả người tự xưng là nhân viên ngân hàng gọi tới."
_SHOP = "Chỉ thanh toán ngay trên sàn; người bán rủ chuyển khoản riêng hay nhắn tin ra ngoài để giao dịch thì từ chối."
_SOCIAL = "Cẩn thận tin nhắn vay tiền hay nhờ bình chọn, kể cả từ tài khoản người quen, vì tài khoản đó có thể đã bị chiếm."
_MAIL = "Đây là tài khoản dùng để lấy lại mật khẩu của nhiều dịch vụ khác, nên dùng mật khẩu riêng và bật xác thực hai lớp."
_GAME = "Không nhập tài khoản game vào trang tặng quà, và không mua bán vật phẩm qua người lạ."
_TELCO = "Không đọc mã OTP cho người gọi tới tự xưng nhân viên nhà mạng đòi nâng cấp SIM."
TIPS = {
    **dict.fromkeys(("vietcombank", "techcombank", "vietinbank", "agribank", "bidv", "mbbank", "tpbank", "sacombank", "vpbank",
                     "hdbank", "momo", "vnpay", "paypal", "vcb"), _BANK),
    **dict.fromkeys(("shopee", "lazada", "amazon"), _SHOP),
    **dict.fromkeys(("facebook", "instagram", "zalo", "tiktok"), _SOCIAL),
    **dict.fromkeys(("google", "gmail", "microsoft", "outlook", "office365", "apple", "icloud"), _MAIL),
    **dict.fromkeys(("garena", "roblox", "steamcommunity"), _GAME),
    **dict.fromkeys(("viettel", "vinaphone", "mobifone"), _TELCO),
    "youtube": "Link trong phần mô tả và bình luận do người dùng đăng, có thể dẫn sang trang lừa đảo: xem kỹ địa chỉ trước khi bấm.",
    "netflix": "Email báo hết hạn hay lỗi thanh toán thường bị giả mạo: tự mở ứng dụng để kiểm tra, không bấm link trong email.",
    "github": "Mã nguồn và file tải về do người dùng đăng, GitHub không bảo đảm an toàn: xem kỹ tác giả trước khi chạy.",
    "binance": "Không chuyển tiền theo hướng dẫn của nhóm chat hay người lạ rủ đầu tư, và không đưa mã xác thực cho ai.",
    "evn": "Tin nhắn dọa cắt điện kèm link thường là giả: tra và trả tiền điện trong ứng dụng EVN hoặc ngân hàng.",
    "vnpost": "Bưu điện không yêu cầu nhập số thẻ để nhận hàng: tra mã vận đơn trực tiếp trên trang này.",
    "vneid": "Cơ quan công an không gọi điện yêu cầu cài ứng dụng qua link: chỉ cài từ cửa hàng ứng dụng.",
}

# Lời dặn kèm theo: mô hình nhỏ hay chép lại thông tin thay vì khuyên.
INSTRUCTION = (
    "\n\nThông tin đúng về trang đang mở, người dùng ĐÃ nhìn thấy nên đừng liệt kê lại:\n{facts}\n"
    "Chỉ viết 2 đến 3 câu khuyên người dùng nên làm gì với riêng trang này, dựa đúng vào thông tin trên và kết luận trong "
    "<scan_result>. Không thêm chi tiết khác về trang, không đoán nội dung trang.")
# Trang an toàn: để mô hình tự nghĩ thì trang nào cũng ra cùng một câu, nên code chọn ý, mô hình chỉ diễn đạt.
SAFE_INSTRUCTION = (
    "\n\nNgười dùng ĐÃ thấy kết quả quét và thông tin trang, nên KHÔNG nhắc lại kết luận hay nói \"được đánh giá là an toàn\". "
    "Viết lại đúng các ý sau thành lời khuyên tự nhiên, gọn trong 2 đến 3 câu, không thêm ý nào khác:\n{points}")


def _under(host: str, domains) -> str | None:
    return next((d for d in domains if host == d or host.endswith("." + d)), None)


def _brand_key(host: str) -> str | None:
    """Thương hiệu sở hữu tên miền. Một tên miền có thể nằm ở nhiều mục (icloud.com thuộc cả apple):
    ưu tiên mục có tên nằm ngay trong tên miền."""
    owners = [b for b, official in BRANDS.items() if _under(host, official)]
    if not owners:
        return None
    base = registrable_domain(host)
    return next((b for b in owners if b in base), owners[0])


def brand_of(host: str) -> str:
    key = _brand_key(host) or ""
    return NAMES.get(key, key.capitalize())


def _age_text(days: int) -> str:
    if days < 60:
        return f"{days} ngày"
    return f"khoảng {days // 30} tháng" if days < 730 else f"khoảng {days // 365} năm"


async def page_facts(url: str, page: PageSignals, scan: AnalyzeResponse) -> list[str]:
    parts = urlsplit(url)
    host = (parts.hostname or "").lower().rstrip(".")
    facts = []
    platform = _under(host, USER_CONTENT) or _under(host, SHARED_PLATFORMS)
    if is_ip(host):
        facts.append(f"Địa chỉ là dãy số {host}, không có tên miền. Trang chính thức hiếm khi dùng kiểu này.")
    elif platform:
        facts.append(f"Trang nằm trên {platform}, nơi ai cũng tự đăng nội dung được: không chứng minh được ai là chủ trang.")
    else:
        base = registrable_domain(host)
        facts.append(f"Tên miền chính: {base}")
        if is_trusted_host(host):
            facts.append(f"Đúng tên miền chính thức của {brand_of(host)}.")
        elif RESTRICTED_SUFFIX.search(host):
            facts.append("Đuôi tên miền dành riêng cho cơ quan nhà nước, quân đội hoặc trường học.")
        elif base in VN_KNOWN:
            facts.append("Nằm trong danh sách trang lớn, quen thuộc ở Việt Nam do PhishGuard lập.")
        elif is_popular(host):
            facts.append("Nằm trong nhóm khoảng 10.000 trang được truy cập nhiều nhất thế giới (danh sách Tranco).")
        elif scan.source == "whitelist":
            facts.append("Nằm trong danh sách tin cậy của PhishGuard.")
        else:
            facts.append("Chưa có trong danh sách trang chính thức hay trang phổ biến của PhishGuard."
                         + (" Điều này không có nghĩa là trang lừa đảo." if scan.verdict == "safe" else ""))
        age = await domain_age.age_days(host)
        if age is not None:
            facts.append(f"Tên miền đã đăng ký được {_age_text(age)}.")
    facts.append("Kết nối có mã hóa (HTTPS). Trang lừa đảo cũng có thể có HTTPS." if parts.scheme == "https"
                 else "Kết nối KHÔNG mã hóa (HTTP): thông tin gõ vào có thể bị đọc trộm.")
    if page.has_password_field:
        facts.append("Trang có ô nhập mật khẩu.")
    elif page.has_password_field is False:
        facts.append("Không thấy ô nhập mật khẩu" + (", nhưng có biểu mẫu nhập thông tin." if page.form_count else "."))
    return facts


def _safe_points(url: str, page: PageSignals) -> list[str]:
    parts = urlsplit(url)
    host = (parts.hostname or "").lower().rstrip(".")
    if parts.scheme != "https":
        return ["Trang này không mã hóa: có thể xem, nhưng không gõ mật khẩu, số thẻ hay thông tin cá nhân vào."]
    if _under(host, USER_CONTENT) or _under(host, SHARED_PLATFORMS):
        return ["Nội dung do người dùng tự đăng, nên chỉ tin khi biết rõ ai gửi link này cho bạn.",
                "Không nhập mật khẩu hay thông tin thẻ, và không tải file lạ từ trang."]
    if is_trusted_host(host):
        name = brand_of(host)
        return [f"Đây đúng là trang của {name}, " + ("bạn có thể đăng nhập." if page.has_password_field else "bạn có thể dùng bình thường."),
                TIPS[_brand_key(host)]]
    if RESTRICTED_SUFFIX.search(host):
        return ["Đây là đuôi tên miền của cơ quan hoặc trường học, bạn có thể tra cứu thông tin ở đây.",
                "Nếu ai đó nhân danh đơn vị này đòi chuyển tiền thì gọi lại đơn vị để xác minh trước."]
    if is_popular(host):
        return ["Đây là trang có rất nhiều người dùng, " + ("bạn có thể đăng nhập nếu đã có tài khoản ở đây, nên dùng mật khẩu riêng."
                                                           if page.has_password_field else "bạn có thể xem bình thường."),
                "Không nhập thông tin vào những trang mà quảng cáo ở đây dẫn tới, vì đó là trang của người khác."]
    if page.has_password_field:
        return ["PhishGuard chưa biết trang này, nên chỉ đăng nhập nếu bạn tự tìm đến và đã có tài khoản ở đây.",
                "Không dùng chung mật khẩu với email hay ngân hàng."]
    return ["PhishGuard chưa biết trang này: có thể xem, nhưng hãy tìm hiểu ai là chủ trang trước khi mua hàng hay để lại thông tin."]


def is_clean(scan: AnalyzeResponse) -> bool:
    """An toàn và không lớp nào cộng điểm. Có cộng điểm (kể cả chưa tới 0,3) thì phải nói về chính các dấu hiệu đó."""
    return scan.verdict == "safe" and not any(s.points > 0 for s in scan.breakdown)


def instruction(url: str, page: PageSignals, scan: AnalyzeResponse, facts: list[str]) -> str:
    if is_clean(scan):
        return SAFE_INSTRUCTION.format(points="\n".join(f"- {p}" for p in _safe_points(url, page)))
    return INSTRUCTION.format(facts="\n".join(f"- {f}" for f in facts))
