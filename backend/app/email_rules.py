"""Luật phát hiện email lừa đảo. Chạy trước Gemini, giống run_heuristics cho trang web."""
import re
import unicodedata
from urllib.parse import parse_qs, unquote, urlsplit

from .domains import registrable_domain
from .heuristics import (BRANDS, USER_CONTENT, Tally, _is_official, _tokens, brand_in_token, is_trusted_host,
                         run_heuristics, verdict_of)
from .shortlinks import is_tracker
from .popular import is_popular
from .schemas import AnalyzeRequest, AnalyzeResponse, Check, EmailRequest, Signal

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
    m = EMAIL_RE.search(address.lower())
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


def run_email_rules(req: EmailRequest) -> AnalyzeResponse:
    t = Tally()
    sender_domain = _domain_of(req.sender)
    display_name = req.sender.split("<")[0]

    # 1. Tên hiển thị mạo danh thương hiệu nhưng gửi từ tên miền khác.
    name_tokens = set(_tokens(_strip_accents(display_name).replace(" ", "-")))
    for brand, official in BRANDS.items():
        if any(brand_in_token(t, brand) for t in name_tokens) and sender_domain \
                and not _is_official(sender_domain, official):
            t.add(0.4, f"Người gửi xưng là '{brand}' nhưng gửi từ tên miền {sender_domain}.")
            break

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
        shown = DOMAIN_IN_TEXT.search(link.text.lower())
        if mismatch is None and shown and _base(shown.group(1)) != _base(href_host):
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
        t.add(0.3 if risky[1].verdict == "phishing" else 0.15, f"Email chứa link đáng ngờ: {risky[0]}.")

    # 4. Nội dung: hối thúc, đòi thông tin nhạy cảm, mồi trúng thưởng.
    #    Thư từ tên miền chính thức mà link đều sạch (thông báo bảo mật của Google, ngân hàng)
    #    thì chữ "cảnh báo", "OTP" là bình thường, không cộng điểm. Thư giả mạo người gửi mà
    #    kèm link lạ vẫn bị bắt ở bước 3. Có link tới nơi người dùng tự đăng nội dung (Google Sites/Docs, GitHub
    #    Pages...) thì không tin luôn: chia sẻ Google Docs chứa link lừa đảo là chiêu thật hay gặp.
    user_content = any(_is_official(_host(link.href), USER_CONTENT) for link in req.links)
    if sender_domain and _official_host(sender_domain) and not t.score and not user_content:
        t.add(0.0, f"{OFFICIAL_SENDER_NOTE} ({sender_domain}), người gửi và link không có dấu hiệu giả mạo.")
        return AnalyzeResponse(verdict="safe", score=0.0, reasons=t.reasons, source="email",
                               breakdown=t.signals)
    text = f"{req.subject}\n{req.body}"
    if words := _found(URGENCY_RE, text):
        t.add(0.15, f"Có lời lẽ hối thúc hoặc đe dọa: {words}.")
    if words := _found(SENSITIVE_RE, text):
        t.add(0.15, f"Nhắc tới mật khẩu, OTP, thẻ hoặc chuyển tiền: {words}.")
    if words := _found(PRIZE_RE, text):
        t.add(0.15, f"Hứa hẹn quà tặng hoặc trúng thưởng: {words}.")

    score = t.score
    verdict = verdict_of(score)
    return AnalyzeResponse(verdict=verdict, score=score, reasons=t.reasons, source="email",
                           breakdown=t.signals)


# ---------- Đối chiếu người gửi với link, và danh sách "đã kiểm tra" ----------
FREE_MAIL = {"gmail.com", "googlemail.com", "yahoo.com", "yahoo.com.vn", "outlook.com", "hotmail.com", "live.com",
             "icloud.com", "proton.me", "protonmail.com", "aol.com", "gmx.com", "mail.com", "mail.ru", "yandex.com",
             "zoho.com"}
OLD_DOMAIN_DAYS = 365


def is_free_mail(domain: str) -> bool:
    return _base(domain) in FREE_MAIL


def _targets(req: EmailRequest) -> list[str]:
    """Tên miền thật của các link, theo thứ tự xuất hiện, không trùng."""
    hosts = (_host(_real_target(link.href)) for link in req.links)
    return list(dict.fromkeys(h for h in hosts if h))


def own_links_only(req: EmailRequest) -> bool:
    """Có ít nhất một link về chính tên miền người gửi, các link còn lại chỉ tới trang chính chủ / link theo dõi.
    Giả địa chỉ người gửi thì link phải trỏ đi nơi khác mới lừa được, nên khớp là dấu hiệu tốt."""
    domain = _domain_of(req.sender)
    if not domain or is_free_mail(domain) or _is_official(domain, USER_CONTENT):
        return False
    hosts = _targets(req)
    own = [h for h in hosts if _base(h) == _base(domain)]
    return bool(own) and all(h in own or _official_host(h) or is_tracker(h) for h in hosts)


def soften_wording_only(req: EmailRequest, rules: AnalyzeResponse, result: AnalyzeResponse,
                        age: int | None) -> AnalyzeResponse:
    """Thư mã đăng nhập thật nào cũng có "password", "expire"... nên chỉ riêng câu chữ (luật từ khóa + học máy) thì
    không đủ kết luận lừa đảo khi người gửi và link khớp nhau. Tên miền lâu năm / phổ biến: về an toàn.
    Tên miền mới hoặc không rõ tuổi: tối đa "đáng ngờ", vì kẻ gian cũng tự mua được tên miền."""
    wording = {"Có lời lẽ", "Nhắc tới", "Hứa hẹn"}
    if any(s.points > 0 and not any(s.label.startswith(w) for w in wording) for s in rules.breakdown):
        return result  # có dấu hiệu thật (mạo danh, link lạ, Reply-To khác)
    if not own_links_only(req):
        return result
    domain = _base(_domain_of(req.sender))
    trusted = is_popular(domain) or (age is not None and age >= OLD_DOMAIN_DAYS)
    cap = 0.2 if trusted else 0.45
    if result.score <= cap:
        return result
    why = "tên miền hoạt động lâu năm" if trusted else "nhưng chưa rõ độ tin cậy của tên miền"
    label = f"Giảm điểm: người gửi và link cùng thuộc {domain}, {why}; chỉ có câu chữ là giống thư lừa đảo."
    signal = Signal(layer="rule", label=label, points=round(cap - result.score, 2))
    return result.model_copy(update={"score": cap, "verdict": verdict_of(cap), "reasons": result.reasons + [label],
                                     "breakdown": result.breakdown + [signal]})


def _age_text(days: int) -> str:
    return f"{days // 365} năm" if days >= 365 else f"{days} ngày"


def email_checks(req: EmailRequest, age: int | None) -> list[Check]:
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

    hosts = _targets(req)
    if not hosts:
        add("info", "Không có link nào trong thư.")
    else:
        shown = ", ".join(hosts[:4]) + (f" và {len(hosts) - 4} nơi khác" if len(hosts) > 4 else "")
        foreign = [h for h in hosts if not (domain and _base(h) == _base(domain)) and not _official_host(h)
                   and not is_tracker(h)]
        if foreign:
            add("warn" if domain and not is_free_mail(domain) else "info",
                f"Link dẫn tới tên miền khác người gửi: {', '.join(foreign[:4])}.")
        elif domain and all(_base(h) == _base(domain) for h in hosts):
            add("ok", f"Mọi link đều về đúng tên miền người gửi: {shown}.")
        else:
            add("info", f"Link dẫn tới: {shown}.")
    return checks
