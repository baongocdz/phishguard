import re
import unicodedata

from .domains import is_ip, is_lan_host
from .popular import is_popular
from .schemas import AnalyzeRequest, AnalyzeResponse, Signal


def verdict_of(score: float) -> str:
    return "phishing" if score >= 0.6 else "suspicious" if score >= 0.3 else "safe"


class Tally:
    """Cộng điểm và ghi lại từng tín hiệu để giải thích kết quả."""

    def __init__(self, layer: str = "rule"):
        self.layer = layer
        self.signals: list[Signal] = []

    def add(self, points: float, reason: str) -> None:
        self.signals.append(Signal(layer=self.layer, label=reason, points=round(points, 2)))

    @property
    def reasons(self) -> list[str]:
        return [s.label for s in self.signals]

    @property
    def score(self) -> float:
        return min(1.0, round(sum(s.points for s in self.signals), 2))

# Từ khóa thương hiệu -> các tên miền chính thức. Tên miền chứa từ khóa nhưng
# không thuộc tên miền chính thức thì nhiều khả năng là giả mạo.
# Giữ đồng bộ với BRANDS trong extension/src/analyzer.ts.
BRANDS: dict[str, list[str]] = {
    "paypal": ["paypal.com", "paypal.me", "paypalobjects.com", "paypal-community.com"],
    # Apple gửi thư từ email.apple.com, id.apple.com, insideapple.apple.com (đều thuộc apple.com); apple.co là link rút gọn.
    "apple": ["apple.com", "icloud.com", "apple.co", "me.com", "itunes.com", "mzstatic.com", "apple.com.cn",
              "icloud-content.com", "applebank.com"],  # applebank.com: ngân hàng Mỹ, không liên quan Apple
    "icloud": ["icloud.com", "apple.com", "icloud-content.com"],
    # Cảnh báo bảo mật gửi từ accountprotection.microsoft.com; aka.ms là link rút gọn của Microsoft.
    "microsoft": ["microsoft.com", "microsoftonline.com", "live.com", "office.com", "office365.com", "outlook.com",
                  "microsoft365.com", "aka.ms", "msn.com", "bing.com", "skype.com", "xbox.com", "windows.com",
                  "azure.com", "microsoftstore.com"],
    "office365": ["office365.com", "office.com", "microsoft.com"],
    "outlook": ["outlook.com", "live.com", "office.com", "office365.com"],
    # .gle là đuôi riêng của Google: c.gle, goo.gle (link rút gọn trong thư của Google), g.co.
    # .google / .youtube cũng là đuôi riêng (blog.google, ai.google, blog.youtube): chỉ Google đăng ký được.
    "google": ["google.com", "google.com.vn", "googleusercontent.com", "googleblog.com", "c.gle", "g.co", "goo.gle",
               "googleadservices.com", "googlesyndication.com", "doubleclick.net", "gstatic.com", "googleapis.com",
               "withgoogle.com", "android.com", "youtube.com", "gmail.com", "google", "google.org", "googleplay.com",
               "googledrive.com"],
    "gmail": ["gmail.com", "google.com"],
    "youtube": ["youtube.com", "youtu.be", "ytimg.com", "google.com", "youtube", "youtube-nocookie.com"],
    # Facebook gửi thông báo từ facebookmail.com (cả em.facebookmail.com); fb.me, fb.watch là link rút gọn.
    "facebook": ["facebook.com", "fb.com", "facebook.net", "fbcdn.net", "facebookmail.com", "fb.me", "fb.watch",
                 "messenger.com", "meta.com", "facebookcorewwwi.onion"],
    "instagram": ["instagram.com", "ig.me", "cdninstagram.com"],
    "netflix": ["netflix.com", "netflix.net", "nflxext.com", "nflximg.net"],
    "amazon": ["amazon.com", "amazonaws.com", "amazonses.com", "a.co", "amzn.to", "primevideo.com",
               "amazon.co.uk", "amazon.de", "amazon.fr", "amazon.it", "amazon.es", "amazon.nl", "amazon.se",
               "amazon.pl", "amazon.ca", "amazon.com.mx", "amazon.com.br", "amazon.in", "amazon.co.jp",
               "amazon.com.au", "amazon.sg", "amazon.ae", "amazon.sa", "amazon.com.tr"],
    "github": ["github.com", "github.io", "githubusercontent.com", "githubassets.com"],
    "binance": ["binance.com"],
    "zalo": ["zalo.me", "zaloapp.com", "zalopay.vn", "zadn.vn", "zdn.vn"],
    "shopee": ["shopee.vn", "shopee.com", "shp.ee", "shope.ee", "shopeefood.vn", "shopeepay.vn",
               "shopeemobile.com", "spx.vn"],
    "lazada": ["lazada.vn", "lazada.com", "lzd.co", "lazada.co.th", "lazada.com.my", "lazada.sg", "lazada.co.id",
               "lazada.com.ph"],
    "vietcombank": ["vietcombank.com.vn"],
    "techcombank": ["techcombank.com", "techcombank.com.vn"],
    "vietinbank": ["vietinbank.vn"],
    "agribank": ["agribank.com.vn"],
    "bidv": ["bidv.com.vn", "bidv.vn"],
    "mbbank": ["mbbank.com.vn"],
    "tpbank": ["tpb.vn", "tpbank.vn"],
    "sacombank": ["sacombank.com", "sacombank.com.vn", "isacombank.com.vn"],
    "momo": ["momo.vn"],
    "vcb": ["vietcombank.com.vn", "vcbs.com.vn", "vcbf.com"],
    "evn": ["evn.com.vn", "evnspc.vn", "evnhcmc.vn", "evnhanoi.vn", "evnhanoi.com.vn", "cpc.vn", "npc.com.vn"],
    "vnpost": ["vnpost.vn"],
    "garena": ["garena.vn", "garena.com", "garenanow.com"],
    "vpbank": ["vpbank.com.vn", "vpbanks.com.vn"],
    "hdbank": ["hdbank.com.vn", "hdbank.vn"],
    "vnpay": ["vnpay.vn", "vnpayment.vn"],
    "vneid": ["vneid.gov.vn"],
    "viettel": ["viettel.vn", "viettel.com.vn", "vietteltelecom.vn", "viettelpost.vn", "viettelpost.com.vn", "viettelmoney.vn",
                "viettelpay.vn", "viettelstore.vn", "viettelidc.com.vn"],
    "vinaphone": ["vinaphone.com.vn"],
    "mobifone": ["mobifone.vn", "mobifone.com.vn"],
    "tiktok": ["tiktok.com", "tiktokshop.com", "tiktokv.com", "tiktokv.eu", "tiktokv.us", "tiktokw.eu", "tiktokw.us",
               "tiktokcdn.com", "tiktokcdn-eu.com", "tiktokcdn-us.com", "tiktokrow-cdn.com", "tiktok-row.net", "tiktoklb.eu",
               "tiktokpangle.us", "tiktokpangle-b.us", "tiktokpangle-cdn-us.com", "tiktok-minis.us", "tiktokglobalshopv.com"],
    "roblox": ["roblox.com", "roblox.net", "rbxcdn.com", "robloxlabs.com"],
    "steamcommunity": ["steamcommunity.com", "steampowered.com", "steamstatic.com"],
}

# Thuộc hãng lớn nhưng NỘI DUNG DO NGƯỜI DÙNG TỰ TẠO: ai cũng dựng được trang lừa đảo trên đó (Google Sites/Forms,
# GitHub Pages, S3, SharePoint, tenant *.onmicrosoft.com...). Không được tin như tên miền chính chủ.
USER_CONTENT = [
    "sites.google.com", "docs.google.com", "drive.google.com", "script.google.com", "googleusercontent.com",
    "storage.googleapis.com", "firebasestorage.googleapis.com", "github.io", "githubusercontent.com",
    "gist.github.com", "amazonaws.com", "sharepoint.com", "onmicrosoft.com", "paypal.me",
]

# Tên thương hiệu ngắn (apple, zalo, momo...) chỉ coi là "chứa thương hiệu" khi đứng một mình hoặc ghép với đuôi
# kẻ gian hay dùng (appleid, zalopay, momo-hotro...). Nếu không, zalora.com.vn / applebees.com bị bắt nhầm.
SHORT_BRAND = 6
BRAND_SUFFIXES = (
    "id", "pay", "support", "care", "help", "hotro", "cskh", "login", "signin", "secure", "security", "verify",
    "xacminh", "xacthuc", "account", "online", "service", "team", "store", "app", "vn", "bank", "card", "wallet",
    "update", "official", "vip", "khuyenmai", "uudai", "qua", "gift", "reward", "hoantien", "refund",
)

# Đuôi tên miền rẻ/miễn phí, thường bị dùng cho trang lừa đảo.
SUSPICIOUS_TLDS = {
    "top", "xyz", "click", "icu", "buzz", "cyou", "rest", "monster", "sbs", "cfd",
    "quest", "tk", "ml", "ga", "cf", "gq", "zip", "mov",
}

# Từ ngữ dụ người dùng đăng nhập/xác minh, xuất hiện ngay trong tên miền.
LURE_WORDS = [
    "login", "signin", "verify", "secure", "security", "account", "update",
    "confirm", "recover", "unlock", "xacminh", "xacthuc", "dangnhap", "baomat",
    "khoataikhoan", "nhanqua", "trungthuong", "hoantien",
]

# Tên cơ quan nhà nước: trang thật nằm dưới .gov.vn (hoặc các tên miền dưới đây).
GOV_NAMES = ["dichvucong", "bocongan", "chinhphu", "csgt", "tongcucthue", "baohiemxahoi", "canhsatgiaothong"]
GOV_OFFICIAL = ["gov.vn", "chinhphu.vn", "baochinhphu.vn", "csgt.vn"]
_GOV_SUFFIX = re.compile(r"(^|\.)gov(\.[a-z]{2})?$")


def fake_gov(host: str) -> bool:
    """dichvucong.gov-vn.cc, bocongan-gov.com: mượn chữ "gov" / tên cơ quan nhưng không nằm dưới đuôi .gov thật."""
    if _GOV_SUFFIX.search(host) or _is_official(host, GOV_OFFICIAL):
        return False
    parts = re.split(r"[.-]", host)
    return "gov" in parts or any(p.startswith(n) for p in parts for n in GOV_NAMES)

# Trang cờ bạc / cá cược trực tuyến (bất hợp pháp ở VN, hay lừa nạp tiền) — đích của quảng cáo trên
# web phim lậu (vd "NET88 - Nhà cái uy tín, Thể thao, Casino, Nổ hũ, Tài xỉu"). So trên chữ đã bỏ dấu.
# Chỉ dùng từ quảng cáo của nhà cái; không dùng "đánh bạc" để bài báo về triệt phá cờ bạc không bị bắt.
GAMBLING_WORDS = {  # chữ đã bỏ dấu -> chữ hiển thị trong lý do
    "nha cai": "nhà cái", "ca cuoc": "cá cược", "ca do": "cá độ", "casino": "casino", "no hu": "nổ hũ",
    "tai xiu": "tài xỉu", "game bai": "game bài", "ban ca": "bắn cá", "xoc dia": "xóc đĩa", "lo de": "lô đề",
    "baccarat": "baccarat", "roulette": "roulette", "sportsbook": "sportsbook", "slot game": "slot game",
    "da ga": "đá gà", "game doi thuong": "game đổi thưởng", "danh bai": "đánh bài", "quay hu": "quay hũ",
    "cuoc the thao": "cược thể thao", "nap rut": "nạp rút", "rong ho": "rồng hổ", "jackpot": "jackpot", "poker": "poker",
    "slots": "slots",
}
GAMBLING_RE = re.compile(r"\b(" + "|".join(GAMBLING_WORDS) + r")\b")


GAMBLING_REASON = "Trang cờ bạc / cá cược trực tuyến (bất hợp pháp tại Việt Nam, hay lừa nạp tiền)"
MIN_PAGE_WORDS = 4  # chữ trong cả trang (extension tự dò): cần nhiều từ hơn tiêu đề, vì bài báo cũng nhắc vài từ

# Tên miền nhà cái: nhà cái đổi tên miền liên tục (new88a.com, new88.vip...) nên so theo TÊN, không theo địa chỉ cụ thể.
# So trên từng cụm của tên miền (tách theo . và -). Cú pháp phải chạy được cả ở JavaScript (extension dùng chung).
_BOOKIES = ("new88|net88|yo88|hi88|jun88|fb88|fun88|w88|m88|vn88|ae88|ae888|sv88|sv388|bong88|qh88|lixi88|tk88|xin88|j88|bet88|mu88|"
            "ee88|sky88|hello88|uk88|88vin|88clb|789club|33win|win79|vin777|go88|68gamebai|kubet|f8bet|shbet|okvip|mb66|nohu90|123b|"
            "dafabet|oxbet|debet|sunwin|hitclub|b52club|rikvip|iwinclub|manclub|nhatvip|cwin|1xbet|bet365|stake|bk8")
GAMBLING_HOST = (
    rf"^(?:link|vao|dangky|tai|app|nhacai)?(?:{_BOOKIES})(?:\d{{1,3}}|[a-z]|vip|club|casino|bet|link|app|win|vn|com|pro|top|online|vietnam)?$"
    r"|^\d{1,3}[a-z]{0,2}bet\d{0,3}$|^[a-z]{1,6}bet\d{2,4}$"            # 789bet, 8xbet, abc + bet88
    r"|nhacai|taixiu|xocdia|gamebai|casino|^nohu(?:\d|$)|danhbai(?!hat)|cacuoc(?!thi|song|hop)")
GAMBLING_HOST_RE = re.compile(GAMBLING_HOST)
NOT_GAMBLING = ["casino.fr", "groupe-casino.fr"]  # chuỗi siêu thị Casino của Pháp


def gambling_host(host: str) -> str | None:
    """Cụm trong tên miền giống nhà cái (không xét đuôi .com/.vn), hoặc None."""
    if _is_official(host, NOT_GAMBLING):
        return None
    return next((t for t in re.split(r"[.-]", host.rsplit(".", 1)[0]) if GAMBLING_HOST_RE.search(t)), None)


def strip_accents(text: str) -> str:
    text = unicodedata.normalize("NFD", text.lower()).replace("đ", "d")
    return "".join(c for c in text if unicodedata.category(c) != "Mn")


def gambling_words(title: str, text: str) -> tuple[set[str], set[str]]:
    """Từ khóa cờ bạc khác nhau trong tiêu đề, và trong cả tiêu đề + nội dung."""
    in_title = set(GAMBLING_RE.findall(strip_accents(title)))
    return in_title, in_title | set(GAMBLING_RE.findall(strip_accents(text)))


# Đổi chữ số giả chữ cái về chữ (faceb00k -> facebook, paypa1 -> paypal).
LEET = str.maketrans({"0": "o", "1": "l", "3": "e", "4": "a", "5": "s", "7": "t"})


def _tokens(host: str) -> list[str]:
    """Tách tên miền theo '.' và '-', đổi chữ số giả chữ cái về chữ."""
    parts = (t.removeprefix("www") or t for t in re.split(r"[.-]", host) if t)  # wwwroblox.com.pl: "www" dính liền
    return [t.translate(LEET) for t in parts]


def has_userinfo(url: str) -> bool:
    """'@' nằm TRƯỚC tên miền (https://vietcombank.com.vn@evil.top): trình duyệt mở evil.top. '@' ở phần sau là bình
    thường (tiktok.com/@ten, google.com/maps/@10.9, ?email=a@b)."""
    return "@" in re.split(r"[/?#\\]", url.split("://", 1)[-1], maxsplit=1)[0]


# Cặp ký tự trông giống một chữ khác: vietcornbank -> vietcombank, vvebsite -> website.
HOMOGLYPHS = [("rn", "m"), ("vv", "w")]

# Từ thông dụng / thương hiệu thật chỉ cách tên thương hiệu 1 ký tự: cloud.mongodb.com không phải nhái "icloud",
# finance.gov.au không nhái "binance", vpbank.com.vn / otpbank.com.ua không nhái "tpbank". Rà trên 134.792 tên miền
# hợp lệ của PhiUSIIL.
LOOKALIKE_WORDS = {"cloud", "finance", "vpbank", "otpbank", "arena", "tpbank"}


def _edit_distance(a: str, b: str, limit: int) -> int:
    """Khoảng cách Levenshtein, dừng sớm khi vượt limit (trả limit + 1)."""
    if abs(len(a) - len(b)) > limit:
        return limit + 1
    prev = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        cur = [i]
        for j, cb in enumerate(b, 1):
            cur.append(min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (ca != cb)))
        if min(cur) > limit:
            return limit + 1
        prev = cur
    return prev[-1]


def lookalike_brand(host: str, tokens: list[str]) -> str | None:
    """Thương hiệu mà tên miền "na ná" (không chứa đúng tên, nhưng gần giống)."""
    for b, official in BRANDS.items():
        if len(b) < 6 or _is_official(host, official):
            continue  # tên ngắn (zalo, bidv...) so gần đúng dễ nhầm, bỏ qua
        limit = 2 if len(b) >= 9 else 1
        for t in tokens:
            fixed = t
            for fake, real in HOMOGLYPHS:
                fixed = fixed.replace(fake, real)
            if fixed != t and fixed.startswith(b):
                return b
            if len(b) <= 6 and b.endswith("bank") and t.endswith("bank"):
                continue  # tên ngân hàng ngắn chỉ khác phần đầu là ngân hàng khác: LPBank, ABBANK, GPBank, mBank
            if t != b and t not in LOOKALIKE_WORDS and _edit_distance(t, b, limit) <= limit:
                return b
    return None


def _is_official(host: str, domains: list[str]) -> bool:
    return any(host == d or host.endswith("." + d) for d in domains)


ALL_OFFICIAL = sorted({d for domains in BRANDS.values() for d in domains})


def is_trusted_host(host: str) -> bool:
    """Tên miền chính chủ của một thương hiệu VÀ không phải nơi người dùng tự đăng nội dung.
    Dùng khi TIN một tên miền (bỏ qua luật link email, học máy, báo cáo cộng đồng)."""
    host = host.lower().rstrip(".")
    return _is_official(host, ALL_OFFICIAL) and not _is_official(host, USER_CONTENT)


def brand_in_token(token: str, brand: str) -> bool:
    """Cụm tên miền có "chứa" thương hiệu không: 'paypal-verify', 'paypalhelp', 'appleid', 'zalopay' có;
    'pineapple', 'zalora', 'applebees' không (xem SHORT_BRAND)."""
    if not token.startswith(brand):
        return False
    rest = token[len(brand):]
    return len(brand) >= SHORT_BRAND or not rest or rest.isdigit() or rest.startswith(BRAND_SUFFIXES)


def run_heuristics(req: AnalyzeRequest) -> AnalyzeResponse:
    """Bản Python của luật ở Extension. Luật chưa chắc chắn thì service.py
    hỏi thêm Gemini."""
    t = Tally()
    host = req.hostname.lower().rstrip(".")
    if is_lan_host(host):
        t.add(0.0, "Thiết bị trong mạng nội bộ (modem, máy in, NAS...) — không xét lừa đảo.")
        return AnalyzeResponse(verdict="safe", score=0.0, reasons=t.reasons, source="heuristic",
                               breakdown=t.signals)

    if req.protocol != "https:":
        t.add(0.2, "Trang không dùng HTTPS.")
    if is_ip(host):
        t.add(0.4, "Địa chỉ trang là IP thay vì tên miền.")
    if has_userinfo(req.url):
        t.add(0.3, "Địa chỉ có ký tự '@' trước tên miền (che giấu tên miền thật).")
    if len(host) > 40 or host.count("-") >= 3:
        t.add(0.2, "Tên miền quá dài hoặc có nhiều dấu gạch ngang.")
    if "xn--" in host:
        t.add(0.3, "Tên miền dùng punycode (có thể giả mạo ký tự).")
    if req.has_password_field and req.protocol != "https:":
        t.add(0.4, "Có ô nhập mật khẩu trên kết nối không an toàn.")

    if not is_ip(host):
        tokens = _tokens(host)
        # Chỉ khớp khi thương hiệu đứng đầu một cụm: "paypal-verify", "paypalhelp"
        # khớp, còn "pineapple" thì không bị coi là "apple".
        brand = next(
            (b for b, official in BRANDS.items()
             if any(brand_in_token(t, b) for t in tokens) and not _is_official(host, official)),
            None,
        )
        if brand:
            t.add(0.4, f"Tên miền chứa tên thương hiệu '{brand}' nhưng không phải tên miền chính thức.")
        elif lookalike := lookalike_brand(host, tokens):
            t.add(0.4, f"Tên miền na ná thương hiệu '{lookalike}' (dùng ký tự gần giống để đánh lừa).")
        if fake_gov(host):
            t.add(0.4, "Tên miền giả dạng cơ quan nhà nước (trang thật có đuôi .gov.vn).")
        if host.rsplit(".", 1)[-1] in SUSPICIOUS_TLDS:
            t.add(0.2, "Đuôi tên miền thường bị dùng cho trang lừa đảo.")
        if not is_trusted_host(host) and any(w in t for t in tokens for w in LURE_WORDS):
            t.add(0.2, "Tên miền chứa từ ngữ dụ đăng nhập/xác minh.")

    # Nội dung: trang cờ bạc (≥ 2 từ khóa trong tiêu đề, hoặc ≥ 3 trong tiêu đề + chữ trên trang).
    # Extension mới còn tự dò cả trang và gửi danh sách từ khớp; trang phổ biến (báo, mạng xã hội) thì không xét phần này.
    in_title, in_page = gambling_words(req.title, req.text_snippet)
    scanned = in_page | (set(req.gambling_words) & GAMBLING_WORDS.keys())
    bookie = None if is_ip(host) else gambling_host(host)
    if bookie or len(in_title) >= 2 or len(in_page) >= 3 or (len(scanned) >= MIN_PAGE_WORDS and not is_popular(host)):
        found = ([f"tên miền '{bookie}'"] if bookie else []) + [GAMBLING_WORDS[w] for w in sorted(scanned)[:4]]
        t.add(0.35, f"{GAMBLING_REASON}: {', '.join(found)}.")

    score = t.score
    verdict = verdict_of(score)
    return AnalyzeResponse(verdict=verdict, score=score, reasons=t.reasons, source="heuristic",
                           breakdown=t.signals)
