from typing import Literal

from pydantic import BaseModel, ConfigDict, Field
from pydantic.alias_generators import to_camel


class AnalyzeRequest(BaseModel):
    """Khớp với PageInfo mà Extension gửi lên (camelCase)."""

    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True)

    url: str = Field(max_length=2048)
    hostname: str = Field(max_length=253)
    protocol: str
    title: str = Field(default="", max_length=512)
    form_count: int = 0
    has_password_field: bool = False
    link_count: int = 0
    external_link_count: int = 0
    # Đoạn văn bản hiển thị trên trang (Extension cắt sẵn), dùng cho Gemini
    text_snippet: str = Field(default="", max_length=4000)
    # Từ khóa cờ bạc extension tự dò trong trang (chỉ gửi từ khớp, không gửi nội dung trang).
    gambling_words: list[str] = Field(default_factory=list, max_length=50)
    # Nguồn của URL: trang đang mở, link quét từ mã QR (quishing), hay link do
    # người dùng dán vào trang web. Chỉ dùng để thống kê.
    kind: Literal["page", "qr", "manual"] = "page"


class Signal(BaseModel):
    """Một tín hiệu góp điểm, để giải thích vì sao ra kết luận (Explainable AI)."""

    layer: Literal["list", "intel", "rule", "ml", "ai", "link", "age", "community"]
    label: str
    points: float


class AnalyzeResponse(BaseModel):
    verdict: Literal["safe", "suspicious", "phishing"]
    score: float
    reasons: list[str]
    source: Literal["blacklist", "whitelist", "cache", "safebrowsing", "heuristic", "gemini", "email"]
    # Từng lớp góp bao nhiêu điểm (danh sách, luật, học máy, AI...).
    breakdown: list[Signal] = Field(default_factory=list)
    # Chỉ có với email: những gì đã kiểm tra (người gửi, tuổi tên miền, link đi đâu), kể cả mục không có vấn đề.
    checks: list["Check"] = Field(default_factory=list)


class Check(BaseModel):
    """Một mục đã kiểm tra, để người dùng tự đối chiếu. Không cộng điểm."""

    status: Literal["ok", "warn", "info"]
    text: str


class EmailLink(BaseModel):
    text: str = Field(default="", max_length=500)  # chữ hiển thị của link
    href: str = Field(max_length=2048)              # địa chỉ thật của link


class EmailRequest(BaseModel):
    """Email lấy từ Gmail (extension) hoặc người dùng dán vào trang web."""

    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True)

    sender: str = Field(default="", max_length=320)     # "Tên <a@b.com>"
    reply_to: str = Field(default="", max_length=320)
    subject: str = Field(default="", max_length=500)
    body: str = Field(default="", max_length=20000)
    links: list[EmailLink] = Field(default_factory=list, max_length=300)


class PredictUrlRequest(BaseModel):
    url: str = Field(max_length=2048)  # URL đầy đủ hoặc chỉ tên miền


class PredictUrlResponse(BaseModel):
    """Kết quả của riêng mô hình học máy (không phải kết luận cuối như /analyze)."""

    label: Literal["safe", "suspicious", "phishing"]
    probability: float | None  # None: là địa chỉ IP / chưa có mô hình
    reasons: list[str]          # đặc trưng đẩy điểm về phía lừa đảo nhiều nhất
    model: str                  # "xgboost" hoặc "logistic-regression"
    used_in_analyze: bool       # False: /analyze bỏ qua học máy với tên miền này (chính chủ, phổ biến...)


class AccountRequest(BaseModel):
    """Số tài khoản đọc từ mã VietQR: mã BIN ngân hàng (6 số) + số tài khoản."""

    bank: str = Field(pattern=r"^\d{6}$")
    account: str = Field(min_length=4, max_length=19, pattern=r"^[0-9A-Za-z]+$")
    note: str = Field(default="", max_length=500)  # chỉ dùng khi báo cáo


class AccountCheckResponse(BaseModel):
    # "unknown": chưa đủ người báo — KHÔNG gọi là "an toàn" (STK lừa đảo mới tinh cũng chưa ai báo).
    verdict: Literal["unknown", "suspicious", "phishing"]
    bank_name: str
    reporters: int
    reasons: list[str]


class ChatMessage(BaseModel):
    role: Literal["user", "assistant"]  # không nhận "system": chỉ backend đặt hướng dẫn cho mô hình
    content: str = Field(min_length=1, max_length=3000)


class PageSignals(BaseModel):
    """Extension đếm trên trang đang mở khi người dùng bấm "Phân tích độ an toàn" (không kèm `text`),
    hoặc hỏi AI về nội dung trang (kèm `text`)."""

    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True)

    has_password_field: bool | None = None  # None: không đọc được trang
    form_count: int = 0
    # Chữ trên trang, extension đã chọn phần liên quan tới câu hỏi. Không lưu, không ghi log.
    text: str = Field(default="", max_length=5000)


class ChatRequest(BaseModel):
    """Đoạn chat gần nhất, tin cuối là câu hỏi. Có `url` thì backend tự quét rồi đưa kết quả cho mô hình
    (không nhận kết quả quét do trình duyệt gửi lên, vì có thể bị sửa)."""

    messages: list[ChatMessage] = Field(min_length=1, max_length=20)
    url: str = Field(default="", max_length=2048)
    page: PageSignals | None = None  # chỉ dùng kèm `url`


class ChatResponse(BaseModel):
    reply: str
    # mô hình tự fine-tune, Gemini dự phòng, hay "none": AI không trả lời được nhưng vẫn có `facts`
    source: Literal["phishguard", "gemini", "none"]
    # Thông tin riêng của trang do code tra ra, không phải AI viết (app/page_facts.py). Chỉ có khi gửi `page`.
    facts: list[str] = Field(default_factory=list)
    read_page: bool = False  # câu trả lời có dựa trên nội dung trang (`page.text`)
    # Kết luận mà câu trả lời dựa vào (khi có `url`), để extension báo nếu khác kết quả đang hiện trên popup.
    verdict: Literal["safe", "suspicious", "phishing"] | None = None


class ReportRequest(BaseModel):
    """Người dùng báo kết quả sai: trang thật bị chặn nhầm, hoặc trang lừa đảo bị bỏ sót."""

    url: str = Field(max_length=2048)
    hostname: str = Field(max_length=253)
    kind: Literal["false_positive", "phishing"]
    note: str = Field(default="", max_length=1000)
