"""Luật phát hiện email lừa đảo. Chạy trước Gemini, giống run_heuristics cho trang web."""
import re
import unicodedata
from urllib.parse import parse_qs, unquote

from .domains import registrable_domain, urlsplit
from .heuristics import (BRANDS, USER_CONTENT, Tally, _is_official, _tokens, brand_in_token, is_trusted_host,
                         run_heuristics, verdict_of)
from .shortlinks import is_shortener, is_tracker
from .threatfeeds import USER_CONTENT as FEED_USER_CONTENT
from .popular import is_popular
from .schemas import AnalyzeRequest, AnalyzeResponse, Check, EmailLink, EmailRequest, Signal

EMAIL_RE = re.compile(r"[\w.+-]+@([\w-]+(?:\.[\w-]+)+)")
DOMAIN_IN_TEXT = re.compile(r"\b((?:[a-z0-9-]+\.)+[a-z]{2,})\b")

# Lời lẽ hối thúc / đe dọa (đã bỏ dấu tiếng Việt trước khi so).
URGENCY = [
    "khan cap", "ngay lap tuc", "bi khoa", "tam khoa", "vo hieu hoa", "trong 24 gio",
    "trong vong 24", "het han", "canh bao", "dinh chi", "urgent", "immediately",
    "suspended", "locked", "expire", "within 24 hours", "final notice", "unusual activity",
]
# Đòi thông tin nhạy cảm hoặc tiền.
SENSITIVE = [
    "mat khau", "ma otp", "otp", "so the", "cvv", "ma pin", "chuyen khoan", "the cao",
    "password", "verify your account", "confirm your identity", "credit card",
    "bank account", "gift card", "wire transfer",
]
# Mồi nhử trúng thưởng.
PRIZE = ["trung thuong", "qua tang", "nhan thuong", "tri an khach hang", "you have won",
         "congratulations", "lottery", "prize", "free iphone"]


# "Link hết hạn sau 30 phút" là câu bình thường trong thư đặt lại mật khẩu / mã OTP, không phải hối thúc.
SHORT_EXPIRY_RE = re.compile(r"(?:hết hạn|het han|expires?)(?: sau| trong| in| after)? \d+ ?(?:phút|phut|minutes?|mins?)\b", re.I)

# Kịch bản lừa đảo phổ biến ở VN (chữ đã bỏ dấu). Mỗi kịch bản cần đủ MỌI nhóm từ, vì từng từ riêng lẻ là bình thường.
_PAY = r"chuyen khoan|chuyen tien|chuyen gap|chuyen ngay|\bstk\b|so tai khoan|nop tien|dong phi|nop phi|nop phat"
SCAM_SCRIPTS = [
    ("giả danh công an, tòa án, cơ quan nhà nước", False, [
        r"cong an|vien kiem sat|toa an|co quan dieu tra|canh sat|csgt|phat nguoi",
        _PAY + r"|rua tien|lenh bat|tai ung dung|cai dat|cai ung dung|chua dong bo|phong toa"]),
    ("tuyển việc nhẹ lương cao, làm nhiệm vụ online", False, [
        r"viec nhe|tai nha|cong tac vien|\bctv\b|lam nhiem vu|like video|giat don|chot don|tha tim",
        r"moi ngay|/ ?ngay|1 ngay|hoa hong|luong cao", r"zalo|telegram|ket ban|inbox|nhan viec|nhan tin|lien he"]),
    ("người thân gặp nạn, cần tiền gấp", False, [
        r"cap cuu|tai nan|nhap vien|vien phi|nam vien|bi bat giu|mat dien thoai|hong dien thoai", _PAY]),
    ("đầu tư cam kết lãi cao", False, [
        r"dau tu|chung khoan|tien ao|forex|crypto|bitcoin|san giao dich|coin", r"cam ket|bao lai|khong rui ro|chac thang|lai \d+ ?%|loi nhuan \d+",
        r"nhom|telegram|zalo|\bnap\b|lien he"]),
    ("cho vay nhưng bắt đóng phí trước", False, [
        r"khoan vay|vay von|vay tien|giai ngan", r"dong phi|nop phi|phi bao hiem|phi ho so|dong truoc|nop truoc|coc truoc"]),
    ("giả sếp, bạn bè nhờ mua thẻ cào / thẻ quà tặng", False, [
        r"the cao|the qua tang|the dien thoai|gift card", r"mua (?:giup|ho|dum|cho)|chup ma|gui ma|doc ma|cao roi"]),
    ("dọa khóa SIM / thuê bao", False, [
        r"thue bao|\bsim\b", r"bi khoa|se khoa|khoa 2 chieu|khoa hai chieu|thu hoi", r"goi|bam phim|xac minh|truy cap|lien he"]),
    ("tống tiền, dọa phát tán hình ảnh", False, [
        r"phat tan|tung anh|tung clip|tung video|da hack|quay video|quay lai video", r"bitcoin|\bbtc\b|usdt|" + _PAY]),
    ("giả thông báo phạt nguội", True, [r"phat nguoi|vi pham giao thong", r"nop|tra cuu|thanh toan"]),
    ("giả bưu điện, giao hàng, điện lực đòi phí", True, [
        r"goi hang|hai quan|buu dien|buu pham|buu kien|don hang|giao hang|tien dien|dien luc|cat dien|tien nuoc",
        r"dong phi|nop phi|khong giao duoc|giao khong thanh cong|that bai|thanh toan|cat dien|no tien"]),
    ("hứa hoàn thuế, hoàn tiền, trợ cấp", True, [
        r"hoan thue|hoan tien|tro cap|tien ho tro|goi ho tro", r"xac minh|xac nhan|so the|dang nhap|nhap thong tin|bam vao|truy cap|nhan tien"]),
]
_SCRIPTS = [(name, need_link, [re.compile(g) for g in groups]) for name, need_link, groups in SCAM_SCRIPTS]
# Tin cảnh báo lừa đảo của ngân hàng, công an cũng kể lại các kịch bản này.
ADVICE_RE = re.compile(r"khong bao gio yeu cau|khong yeu cau|khong chuyen khoan|de cao canh giac|tranh bi lua|canh bao lua dao|thu doan lua dao")


# Chữ Cyrillic / Hy Lạp trông y hệt chữ Latinh.
CONFUSABLES = str.maketrans("аеорсухіјѕԁһкмтвнАЕОРСУХІЈЅКМТВНΑΒΕΖΗΙΚΜΝΟΡΤΥΧοαν", "aeopcyxijsdhkmtbhAEOPCYXIJSKMTBHABEZHIKMNOPTYXoav")
_MIXED_RE = re.compile(r"\w*(?:[A-Za-z][Ͱ-ϿЀ-ӿԀ-ԯ]|[Ͱ-ϿЀ-ӿԀ-ԯ][A-Za-z])\w*")
_SPACED_RE = re.compile(r"(?<![\w.])(?:[^\W\d_][.*_-])+[^\W\d_](?![\w])")
_JOINED_RE = re.compile(r"(?<=[^\W\d_])[-_](?=[^\W\d_])")
BODY_URL_RE = re.compile(
    r"(?:https?://[^\s\"'<>]+)|(?<![\w@./-])(?:[a-z0-9-]+\.)+(?:com|net|org|info|vn|top|xyz|cc|vip|shop|online|site|club|click|"
    r"icu|life|live|me|io|app|co|asia|biz|store|fun|pro|link|work)(?![\w@-])(?:/[^\s\"'<>]*)?", re.I)


def mixed_script_words(text: str) -> str:
    """Từ trộn chữ Latinh với Cyrillic / Hy Lạp (pаsswоrd): người viết bình thường không gõ ra được."""
    text = unicodedata.normalize("NFKC", text)
    return ", ".join(f"“{w}”" for w in list(dict.fromkeys(_MIXED_RE.findall(text)))[:3])


def _plain_text(text: str) -> str:
    """Gỡ các cách che chữ: ký tự ẩn, chữ kiểu (𝐚), chữ giống Latinh, k.h.ó.a."""
    text = "".join(c for c in unicodedata.normalize("NFKC", text) if unicodedata.category(c) != "Cf")
    text = re.sub(r"\S+", lambda m: m.group().translate(CONFUSABLES) if _MIXED_RE.search(m.group()) else m.group(), text)
    return _SPACED_RE.sub(lambda m: re.sub(r"[.*_-]", "", m.group()), text)


def normalize_email(req: EmailRequest) -> EmailRequest:
    body = _plain_text(req.body)
    links = req.links
    if not links:  # tin nhắn dán vào: link nằm ngay trong chữ
        urls = dict.fromkeys(u.rstrip(".,;:!?)") for u in BODY_URL_RE.findall(body))
        links = [EmailLink(text="", href=u if "://" in u else f"https://{u}") for u in list(urls)[:20] if len(u) < 2000]
    return req.model_copy(update={"sender": _plain_text(req.sender), "subject": _plain_text(req.subject),
                                  "body": body, "links": links})


def scam_script(text: str, strange_link: bool) -> str | None:
    """Tên kịch bản lừa đảo mà nội dung giống, hoặc None. strange_link: có link tới nơi không rõ gốc gác."""
    plain = re.sub(r"\s+", " ", _strip_accents(text))
    if ADVICE_RE.search(plain) and not strange_link and not re.search(r"\bstk\b|so tai khoan:? ?\d", plain):
        return None
    return next((name for name, need_link, groups in _SCRIPTS
                 if (strange_link or not need_link) and all(g.search(plain) for g in groups)), None)


def _strip_accents(text: str) -> str:
    text = unicodedata.normalize("NFD", text.lower()).replace("đ", "d")
    return "".join(c for c in text if unicodedata.category(c) != "Mn")


def _word_re(words: list[str]) -> re.Pattern:
    # Đầu từ phải khớp ("locked" không dính "blocked"), đuôi thì thoáng ("expire" khớp "expires").
    return re.compile(r"(?<!\w)(?:" + "|".join(map(re.escape, words)) + r")\w*")


URGENCY_RE, SENSITIVE_RE, PRIZE_RE = _word_re(URGENCY), _word_re(SENSITIVE), _word_re(PRIZE)


def _found(pattern: re.Pattern, text: str, limit: int = 3) -> str:
    """Các từ khớp, trích nguyên văn (còn dấu) để người dùng tìm được trong thư. Rỗng nếu không có."""
    original = unicodedata.normalize("NFC", text)
    # Bỏ dấu từng ký tự, giữ nguyên độ dài để vị trí khớp dùng được trên bản gốc.
    plain = "".join((_strip_accents(c) or " ")[0] for c in original)
    words = dict.fromkeys(original[m.start():m.end()].lower() for m in pattern.finditer(plain))
    return ", ".join(f"“{w}”" for w in list(words)[:limit])


def _domain_of(address: str) -> str:
    """Tên miền của địa chỉ THẬT: phần trong <...> cuối cùng. Tên hiển thị do người gửi tự đặt, có thể ghi hẳn
    "no-reply@vietcombank.com.vn" để đánh lừa."""
    real = re.findall(r"<([^<>]*)>", address)
    m = EMAIL_RE.search((real[-1] if real else address).lower())
    return m.group(1) if m else ""


_base = registrable_domain  # mail.paypal.com -> paypal.com, x.com.vn -> x.com.vn


def _host(url: str) -> str:
    try:
        return (urlsplit(url).hostname or "").lower()
    except ValueError:
        return ""


OFFICIAL_SENDER_NOTE = "Gửi từ tên miền chính thức"  # service.py dựa vào câu này để bỏ qua học máy / Gemini


def is_official_and_clean(result: AnalyzeResponse) -> bool:
    """Kết quả luật: người gửi chính chủ, link sạch → tin luôn, không hỏi thêm học máy / Gemini."""
    return result.score == 0 and any(s.label.startswith(OFFICIAL_SENDER_NOTE) for s in result.breakdown)


def _official_host(host: str) -> bool:
    """Tên miền chính chủ ĐÁNG TIN (google.com, vietcombank.com.vn...), không gồm nơi người dùng tự đăng nội dung
    (sites.google.com, github.io, *.amazonaws.com...: kẻ gian dựng trang lừa đảo ở đó được)."""
    return is_trusted_host(host)


def _names_brand(host: str) -> bool:
    """Chữ hiển thị mượn tên thương hiệu (paypal.com, vietcombank-vn.net): trỏ đi nơi khác là dấu hiệu lừa đảo."""
    return _official_host(host) or any(brand_in_token(t, b) for t in _tokens(host) for b in BRANDS)


EMBEDDED_URL = re.compile(r"https?://[^\s\"'<>]+", re.I)


def _real_target(href: str) -> str:
    """Link chính chủ / link theo dõi mà mang theo địa chỉ đích (google.com/url?q=https://..., l.facebook.com/l.php?u=,
    Outlook SafeLinks ?url=, awstrack.me/L0/https:%2F%2F...) thì xét địa chỉ đích đó. Kẻ gian hay mượn trang chuyển
    hướng của Google để giấu link lừa đảo."""
    host = _host(href)
    if not (_official_host(host) or is_tracker(host)):
        return href
    try:
        parts = urlsplit(href)
        candidates = [v for values in parse_qs(parts.query).values() for v in values] + [unquote(parts.path)]
    except ValueError:
        return href
    for c in candidates:
        for m in EMBEDDED_URL.finditer(c):
            if _host(m.group(0)) and not _official_host(_host(m.group(0))):
                return m.group(0)
    return href


def run_email_rules(req: EmailRequest, trusted: frozenset[str] = frozenset()) -> AnalyzeResponse:
    """`trusted`: tên miền gốc đã xác minh là lâu năm / phổ biến (established_domains), để bớt báo nhầm bản tin thật
    dùng tên miền "anh em" hoặc tên miền đếm lượt bấm riêng."""
    if mixed := mixed_script_words(f"{req.sender}\n{req.subject}\n{req.body}"):
        disguised = f"Dùng chữ cái lạ trông giống chữ thường để che giấu: {mixed}."
    else:
        disguised = ""
    req = normalize_email(req)
    t = Tally()
    if disguised:
        t.add(0.3, disguised)
    sender_domain = _domain_of(req.sender)
    display_name = req.sender.split("<")[0]

    # 1. Tên hiển thị mạo danh thương hiệu nhưng gửi từ tên miền khác.
    name_tokens = set(_tokens(_strip_accents(display_name).replace(" ", "-")))
    for brand, official in BRANDS.items():
        if any(brand_in_token(t, brand) for t in name_tokens) and sender_domain \
                and (is_free_mail(sender_domain) or not _is_official(sender_domain, official)):
            t.add(0.4, f"Người gửi xưng là '{brand}' nhưng gửi từ tên miền {sender_domain}.")
            break

    fake = DOMAIN_IN_TEXT.search(display_name.lower()) if "<" in req.sender else None
    if fake and sender_domain and _base(fake.group(1)) != _base(sender_domain) and not t.score \
            and ("@" in display_name or _names_brand(fake.group(1))):
        t.add(0.4, f"Tên người gửi ghi '{fake.group(1)}' nhưng địa chỉ thật là {sender_domain}.")

    # 2. Reply-To khác người gửi: trả lời sẽ đi tới kẻ gian.
    reply_domain = _domain_of(req.reply_to)
    if reply_domain and sender_domain and _base(reply_domain) != _base(sender_domain):
        t.add(0.2, f"Địa chỉ trả lời ({reply_domain}) khác tên miền người gửi.")

    # 3. Link: chữ hiển thị một tên miền nhưng thực ra trỏ tới tên miền khác,
    #    hoặc bản thân link trông như trang lừa đảo.
    mismatch = risky = None
    for link in req.links:
        href = _real_target(link.href)
        href_host = _host(href)
        if not href_host:
            continue
        # Link về đúng trang chính thức thì không lừa được ai: Google, ngân hàng hay dẫn link qua hệ thống
        # chuyển hướng của chính họ (chữ "tdmu.edu.vn" trỏ tới c.gle của Google), và luật trang web sẽ thấy
        # "@", "account" trong accounts.google.com/...?Email=a@b rồi báo nhầm.
        # Link theo dõi của dịch vụ gửi thư mà không mở ra được: không biết đích thật nên không kết luận.
        if _official_host(href_host) or is_tracker(href_host):
            continue
        target = _base(href_host)
        if target in trusted and target == _base(sender_domain):
            continue  # link về chính tên miền lâu năm của người gửi
        shown = DOMAIN_IN_TEXT.search(link.text.lower())
        if mismatch is None and shown and _base(shown.group(1)) != target \
                and not (target in trusted and not _names_brand(shown.group(1))):
            mismatch = (shown.group(1), href_host)
        if risky is None:
            r = run_heuristics(AnalyzeRequest(
                url=href, hostname=href_host,
                protocol=(urlsplit(href).scheme or "http") + ":",
            ))
            if r.verdict != "safe":
                risky = (href_host, r)
    if mismatch:
        t.add(0.4, f"Link hiển thị '{mismatch[0]}' nhưng thực ra dẫn tới {mismatch[1]}.")
    if risky:
        t.add(0.45 if risky[1].verdict == "phishing" else 0.3, f"Email chứa link đáng ngờ: {risky[0]}.")

    # 4. Nội dung: hối thúc, đòi thông tin nhạy cảm, mồi trúng thưởng.
    #    Thư từ tên miền chính thức mà link đều sạch (thông báo bảo mật của Google, ngân hàng)
    #    thì chữ "cảnh báo", "OTP" là bình thường, không cộng điểm. Thư giả mạo người gửi mà
    #    kèm link lạ vẫn bị bắt ở bước 3. Có link tới nơi người dùng tự đăng nội dung (Google Sites/Docs, GitHub
    #    Pages...) thì không tin luôn: chia sẻ Google Docs chứa link lừa đảo là chiêu thật hay gặp.
    user_content = any(_is_official(_host(link.href), USER_CONTENT) for link in req.links)
    #    Hộp thư miễn phí (gmail.com, outlook.com) thuộc Google / Microsoft nhưng ai cũng tạo được: không tin.
    if sender_domain and _official_host(sender_domain) and not is_free_mail(sender_domain) and not t.score and not user_content:
        t.add(0.0, f"{OFFICIAL_SENDER_NOTE} ({sender_domain}), người gửi và link không có dấu hiệu giả mạo.")
        return AnalyzeResponse(verdict="safe", score=0.0, reasons=t.reasons, source="email",
                               breakdown=t.signals)
    text = _JOINED_RE.sub(" ", f"{req.subject}\n{req.body}")
    # Tin khuyến cáo ("Công an cảnh báo: không chuyển khoản cho...") không phải hối thúc, miễn là không kèm link.
    advice = not req.links and ADVICE_RE.search(_strip_accents(text))
    if not advice and (words := _found(URGENCY_RE, SHORT_EXPIRY_RE.sub(" ", unicodedata.normalize("NFC", text)))):
        t.add(0.15, f"Có lời lẽ hối thúc hoặc đe dọa: {words}.")
    if words := _found(SENSITIVE_RE, text):
        t.add(0.15, f"Nhắc tới mật khẩu, OTP, thẻ hoặc chuyển tiền: {words}.")
    if words := _found(PRIZE_RE, text):
        t.add(0.15, f"Hứa hẹn quà tặng hoặc trúng thưởng: {words}.")

    strange_link = any(not _official_host(h) and _base(h) not in trusted and not is_popular(h) for h in _targets(req))
    if script := scam_script(f"{display_name}\n{text}", strange_link):
        t.add(0.35, f"Giống kịch bản lừa đảo hay gặp: {script}.")

    score = t.score
    verdict = verdict_of(score)
    return AnalyzeResponse(verdict=verdict, score=score, reasons=t.reasons, source="email",
                           breakdown=t.signals)


# ---------- Đối chiếu người gửi với link, và danh sách "đã kiểm tra" ----------
FREE_MAIL = {"gmail.com", "googlemail.com", "yahoo.com", "yahoo.com.vn", "outlook.com", "hotmail.com", "live.com",
             "icloud.com", "proton.me", "protonmail.com", "aol.com", "gmx.com", "mail.com", "mail.ru", "yandex.com",
             "zoho.com"}
OLD_DOMAIN_DAYS = 365
# Đuôi chỉ cơ quan nhà nước / trường học mới đăng ký được (VNNIC cấp có kiểm tra).
RESTRICTED_SUFFIX = re.compile(r"\.(gov|edu|ac|mil|int)(\.[a-z]{2})?$")


def is_free_mail(domain: str) -> bool:
    return _base(domain) in FREE_MAIL


def _targets(req: EmailRequest) -> list[str]:
    """Tên miền thật của các link, theo thứ tự xuất hiện, không trùng."""
    hosts = (_host(_real_target(link.href)) for link in req.links)
    return list(dict.fromkeys(h for h in hosts if h))


# Nơi ai cũng tạo được trang / cửa hàng / biểu mẫu: tên miền gốc lâu năm không nói lên điều gì về người đăng.
HOSTING = {
    "blogspot.com", "weebly.com", "weeblysite.com", "wixsite.com", "wix.com", "wordpress.com", "netlify.app", "vercel.app", "pages.dev",
    "workers.dev", "web.app", "firebaseapp.com", "herokuapp.com", "glitch.me", "repl.co", "replit.app", "onrender.com",
    "000webhostapp.com", "square.site", "squarespace.com", "webflow.io", "framer.app", "framer.website", "carrd.co",
    "strikingly.com", "godaddysites.com", "mystrikingly.com", "jimdosite.com", "yolasite.com", "ucoz.com",
    "myshopify.com", "notion.site", "notion.so", "canva.site", "gitbook.io", "surge.sh", "ngrok.io",
    "ngrok-free.app", "trycloudflare.com", "azurewebsites.net", "windows.net", "cloudfront.net", "backblazeb2.com",
    "r2.dev", "duckdns.org", "linktr.ee", "jotform.com", "typeform.com", "dropbox.com", "altervista.org",
    "ladipage.com", "ladi.me", "google.site",
}
MAX_LOOKUPS = 8


def can_be_established(domain: str) -> bool:
    return not (domain in FREE_MAIL or domain in HOSTING or _is_official(domain, USER_CONTENT)
                or is_shortener(domain) or domain in {_base(d) for d in [*USER_CONTENT, *FEED_USER_CONTENT]})


def domains_to_look_up(req: EmailRequest) -> list[str]:
    """Tên miền gốc cần tra tuổi: người gửi trước, rồi tới các link. Đã biết (phổ biến, chính chủ) thì khỏi tra."""
    bases = [_base(h) for h in [_domain_of(req.sender), *_targets(req)] if h and not _official_host(h) and not is_tracker(h)]
    return [d for d in dict.fromkeys(bases) if can_be_established(d) and not is_popular(d)][:MAX_LOOKUPS]


def established_domains(req: EmailRequest, ages: dict[str, int | None]) -> frozenset[str]:
    """Tên miền gốc đáng tin hơn bình thường: phổ biến, đuôi có kiểm duyệt (.gov, .edu), hoặc đăng ký từ 1 năm."""
    bases = {_base(h) for h in [_domain_of(req.sender), *_targets(req)] if h}
    return frozenset(d for d in bases if can_be_established(d) and (
        is_popular(d) or RESTRICTED_SUFFIX.search(d) or (ages.get(d) or 0) >= OLD_DOMAIN_DAYS))


# Đòi tiền / thông tin thẻ ngay trong thư: không cần link vẫn lừa được (bảo người nhận trả lời thư).
MONEY_RE = _word_re(["chuyen khoan", "the cao", "so the", "cvv", "credit card", "bank account", "gift card",
                     "wire transfer"])
WORDING = ("Có lời lẽ", "Nhắc tới", "Hứa hẹn", "Giống kịch bản")


def _wording_cap(req: EmailRequest, trusted: frozenset[str]) -> tuple[float, str] | None:
    """Điểm tối đa khi chỉ có câu chữ đáng ngờ, kèm lý do. None: không đủ căn cứ để giảm."""
    domain = _domain_of(req.sender)
    sender = _base(domain)
    if not domain or is_free_mail(domain) or _is_official(domain, USER_CONTENT):
        return None
    text = f"{req.subject}\n{req.body}"
    hosts = [h for h in _targets(req) if not _official_host(h) and not is_tracker(h)]
    foreign = {_base(h) for h in hosts} - {sender}
    unsure = (0.45, f"người gửi và link cùng thuộc {sender}, nhưng chưa rõ độ tin cậy của tên miền")
    if sender not in trusted and not _official_host(domain):
        return unsure if hosts and not foreign else None
    asks_secret = bool(_found(SENSITIVE_RE, text))
    if foreign - trusted:
        # Hộp thư công ty bị chiếm rồi gửi link lạ đòi mật khẩu là chiêu thật: giữ nguyên điểm.
        return None if asks_secret else (0.45, f"người gửi {sender} hoạt động lâu năm, nhưng có link tới nơi chưa rõ")
    if asks_secret and any(not is_popular(d) for d in foreign):
        return 0.45, f"người gửi {sender} và nơi link dẫn tới đều hoạt động lâu năm, nhưng thư nhắc tới thông tin nhạy cảm"
    if not _targets(req) and _found(MONEY_RE, text):
        return 0.45, f"người gửi {sender} hoạt động lâu năm, nhưng thư nhắc tới tiền hoặc thẻ"
    if foreign:
        return 0.2, f"người gửi {sender} và nơi link dẫn tới đều là tên miền hoạt động lâu năm"
    return 0.2, f"người gửi dùng tên miền lâu năm {sender}" + (", link không đi nơi lạ" if _targets(req) else ", thư không có link")


def soften_wording_only(req: EmailRequest, rules: AnalyzeResponse, result: AnalyzeResponse,
                        trusted: frozenset[str]) -> AnalyzeResponse:
    """Thư mã đăng nhập, bản tin thật nào cũng có "password", "expire", "free"... nên chỉ riêng câu chữ (luật từ khóa
    + học máy) thì không đủ kết luận lừa đảo khi người gửi và link đều có gốc gác. Có dấu hiệu thật (mạo danh, link
    lạ, Reply-To khác) thì giữ nguyên điểm."""
    if any(s.points > 0 and not s.label.startswith(WORDING) for s in rules.breakdown):
        return result
    found = _wording_cap(req, trusted)
    if not found or result.score <= found[0]:
        return result
    cap, why = found
    label = f"Giảm điểm: {why}; chỉ có câu chữ là giống thư lừa đảo."
    signal = Signal(layer="rule", label=label, points=round(cap - result.score, 2))
    return result.model_copy(update={"score": cap, "verdict": verdict_of(cap), "reasons": result.reasons + [label],
                                     "breakdown": result.breakdown + [signal]})


def _age_text(days: int) -> str:
    return f"{days // 365} năm" if days >= 365 else f"{days} ngày"


def email_checks(req: EmailRequest, age: int | None, trusted: frozenset[str] = frozenset()) -> list[Check]:
    """Những gì đã kiểm tra, viết cho người dùng tự đối chiếu. Chỉ nêu điều code tra được, không suy đoán."""
    checks: list[Check] = []

    def add(status, text):
        checks.append(Check(status=status, text=text))

    domain = _domain_of(req.sender)
    if not domain:
        add("info", "Không đọc được địa chỉ người gửi.")
    elif is_free_mail(domain):
        add("info", f"Gửi từ hộp thư miễn phí ({domain}): ai cũng tạo được, không chứng minh là công ty hay ngân hàng nào.")
    elif _official_host(domain):
        add("ok", f"Người gửi dùng tên miền chính thức: {domain}.")
    else:
        add("info", f"Tên miền người gửi: {domain} (không có trong danh sách thương hiệu PhishGuard biết).")
    if age is not None:
        status = "ok" if age >= OLD_DOMAIN_DAYS else "warn" if age < 90 else "info"
        add(status, f"Tên miền {_base(domain)} đã đăng ký {_age_text(age)}"
                    + (" (rất mới, hay gặp ở trang lừa đảo)." if age < 90 else "."))

    elif domain and not _official_host(domain) and _base(domain) in trusted:
        add("ok", f"{_base(domain)} là tên miền phổ biến hoặc thuộc cơ quan, trường học.")

    hosts = _targets(req)
    if not hosts:
        add("info", "Không có link nào trong thư.")
    else:
        shown = ", ".join(hosts[:4]) + (f" và {len(hosts) - 4} nơi khác" if len(hosts) > 4 else "")
        foreign = [h for h in hosts if not (domain and _base(h) == _base(domain)) and not _official_host(h)
                   and not is_tracker(h)]
        new = [h for h in foreign if _base(h) not in trusted]
        if foreign and not new:
            add("info", f"Link dẫn tới tên miền khác người gửi, nhưng hoạt động lâu năm: {', '.join(foreign[:4])}.")
        elif foreign:
            foreign = new
            add("warn" if domain and not is_free_mail(domain) else "info",
                f"Link dẫn tới tên miền khác người gửi: {', '.join(foreign[:4])}.")
        elif domain and all(_base(h) == _base(domain) for h in hosts):
            add("ok", f"Mọi link đều về đúng tên miền người gửi: {shown}.")
        else:
            add("info", f"Link dẫn tới: {shown}.")
    return checks
