"""Trợ lý chat: gọi mô hình đã fine-tune (Qwen3-4B) chạy trong LM Studio qua API kiểu OpenAI.

Mô hình chạy ở máy cá nhân nên có thể tắt bất cứ lúc nào: khi đó hỏi Gemini; Gemini cũng không được thì
ChatUnavailable (503) và trang web dùng câu soạn sẵn. Câu trả lời luôn kèm nguồn để người dùng biết AI nào trả lời.
Nội dung chat KHÔNG lưu vào database và không ghi log."""
import asyncio
import json
import logging
import re
import time
from pathlib import Path

import httpx

from . import gemini_client
from .chat_facts import facts_for
from .config import settings
from .heuristics import is_trusted_host
from .popular import is_popular
from .schemas import AnalyzeResponse, ChatMessage

log = logging.getLogger(__name__)

SYSTEM_PROMPT = (Path(__file__).parent / "chat_prompt.txt").read_text(encoding="utf-8").strip()
# Dòng cuối của prompt nói về nguồn gốc mô hình fine-tune, không đúng với Gemini nên thay bằng dòng khác.
GEMINI_PROMPT = SYSTEM_PROMPT.rsplit("\n", 1)[0] + (
    "\n- Khi được hỏi về nguồn gốc: bạn là trợ lý PhishGuard của một đồ án sinh viên, câu này do Gemini của Google trả lời."
    "\n- Trả lời tối đa khoảng 100 từ, viết hoa đúng chính tả, không dùng Markdown, không emoji.")

PAGE_PROMPT = (Path(__file__).parent / "page_chat_prompt.txt").read_text(encoding="utf-8").strip()
VERDICT_NAME = {"safe": "chưa phát hiện dấu hiệu lừa đảo", "suspicious": "ĐÁNG NGỜ", "phishing": "LỪA ĐẢO"}

MAX_TURNS = 8               # số tin nhắn gần nhất gửi cho mô hình
MAX_HISTORY_CHARS = 4000    # context 4096 token, còn phải chừa chỗ cho system prompt và câu trả lời
MAX_REPLY_TOKENS = 400
MAX_WAITING = 4             # GPU trả lời từng câu một; đông hơn thì báo bận thay vì bắt chờ mãi

# Các thẻ đánh dấu DỮ LIỆU trong system prompt: chỉ backend được tạo, người dùng gõ vào thì bỏ.
RESERVED_TAG = re.compile(r"<\s*/?\s*(?:scan_result|page_data|message_data)\b[^>]*>?|<\|[^|>]*\|>", re.I)

DOMAIN = re.compile(r"(?:https?://)?(?<![\w.@-])((?:[a-z0-9-]+\.)+(?:com|vn|net|org|info|xyz|top|io|me|co|app|online|site|shop))\b(?:/[^\s,;)\"']*)?",
                    re.I)

PHONE = re.compile(r"(?<![\d.,])(?:\+?84|0)(?:[\s.-]?\d){8,10}(?!\d)|(?<![\d.,])1[89]00(?:[\s.-]?\d){2,8}(?!\d)")
LAW = re.compile(r"\b(?:điều|khoản) \d+|\b(?:nghị định|thông tư|luật)(?: số)? \d+[/\w-]*", re.I)
PENALTY = re.compile(r"phạt tù|năm tù|tù chung thân|tù từ \d|phạt tiền", re.I)
SENTENCE = re.compile(r"(?<=[.!?])\s+(?=\S)")

_gpu = asyncio.Semaphore(1)
_waiting = 0

# chay_ai.bat mở tunnel với địa chỉ mới mỗi lần chạy và ghi vào MongoDB, để khỏi phải sửa biến môi trường trên Render.
# Chỉ nhận đúng dạng địa chỉ tunnel: backend gửi key kèm câu hỏi tới địa chỉ này.
TUNNEL_URL = re.compile(r"https://[a-z0-9-]+\.trycloudflare\.com/v1")
_shared_url = ""


RETRY_AFTER_DOWN = 30.0      # không kết nối được thì nghỉ chừng này giây, khỏi bắt mỗi câu hỏi chờ lỗi lại
_down_until = 0.0            # time.monotonic()


async def refresh_shared_url(db) -> None:
    """Đọc địa chỉ tunnel mới nhất. Đặt PHISHGUARD_LLM_URL là địa chỉ khác (vd LM Studio ở máy) thì dùng luôn, không đọc."""
    global _shared_url, _down_until
    if settings.llm_url and not TUNNEL_URL.fullmatch(settings.llm_url):
        _shared_url = ""
        return
    try:
        doc = await db["runtime"].find_one({"key": "llm_url"}) or {}
    except Exception as err:  # lỗi đọc địa chỉ không được làm hỏng chat: dùng địa chỉ đã biết
        log.warning("Không đọc được địa chỉ mô hình: %s", type(err).__name__)
        return
    url = str(doc.get("url") or "")
    url = url if TUNNEL_URL.fullmatch(url) else ""
    if url != _shared_url:
        _shared_url, _down_until = url, 0.0  # địa chỉ mới thì thử ngay


def model_url() -> str:
    return _shared_url or settings.llm_url


class ChatUnavailable(Exception):
    """Cả mô hình riêng lẫn Gemini đều không trả lời được."""


def clean(text: str) -> str:
    # Lặp tới khi hết: "<scan_<scan_result>result>" bỏ một lần lại ghép thành thẻ mới.
    while (out := RESERVED_TAG.sub(" ", text)) != text:
        text = out
    return text.strip()


def remove_hallucinations(text: str, context: str) -> str:
    """Chặn bằng code những thứ mô hình hay bịa và gây hại nếu sai: số điện thoại, địa chỉ trang, điều luật.
    Prompt đã cấm nhưng mô hình vẫn vi phạm. Được giữ lại nếu có trong `context` (đoạn chat + thông tin backend đưa vào)
    hoặc là trang thật đã biết."""
    known = context.lower()
    known_digits = re.sub(r"\D", "", context)

    def domain(m: re.Match) -> str:
        host = m.group(1).lower()
        return m.group(0) if host in known or is_trusted_host(host) or is_popular(host) else "trang chính thức"

    def phone(m: re.Match) -> str:
        return m.group(0) if re.sub(r"\D", "", m.group(0)) in known_digits else "số ghi trong ứng dụng hoặc trang chính thức"

    if any(m.group(0).lower() not in known for m in LAW.finditer(text)):
        kept = [x for x in SENTENCE.split(text) if not LAW.search(x) and not PENALTY.search(x)]
        text = " ".join(kept + ["Mình không chắc về điều luật cụ thể, bạn hãy hỏi cơ quan công an hoặc luật sư."])
    elif PENALTY.search(text) and not PENALTY.search(context):  # mức phạt cũng hay bị bịa, kể cả khi điều luật đúng
        text = " ".join(x for x in SENTENCE.split(text) if not PENALTY.search(x)) or \
            "Mình không chắc về mức phạt cụ thể, bạn hãy hỏi cơ quan công an hoặc luật sư."
    text = PHONE.sub(phone, DOMAIN.sub(domain, text))
    text = re.sub(r"(?:trang(?: web)? )?trang chính thức(?:(?:,| hoặc| và) trang chính thức)*", "trang chính thức", text)
    # Mô hình đôi khi viết cụt tên sản phẩm: "Phish. Guard", "máy chủ Phish.", hoặc thừa một chữ "Phish." ở cuối.
    text = re.sub(r"(?<=[.!?])\s+(?:Điều này giúp )?Phish\.$", "", text)
    return re.sub(r"\bPhish(?:\. ?Guard)?\b(?!Guard)", "PhishGuard", text)


def list_lines(text: str) -> str:
    """Mô hình viết "1. ... 2. ..." liền một dòng; mỗi bước xuống một dòng cho dễ đọc (khung chat giữ dấu xuống dòng)."""
    return re.sub(r"(?<=[.:;!?)]) +(?=[1-9]\. \D)", "\n", text) if re.search(r"\b1\. .*\b2\. ", text, re.S) else text


def scan_block(url: str, scan: AnalyzeResponse) -> str:
    """Cùng định dạng với dữ liệu train (training/chat_data/build_scan_inputs.py)."""
    # Bỏ phần sau ? và #: hay chứa mã phiên, email... mà mô hình (có lúc là Gemini) không cần để giải thích.
    data = {"url": clean(re.split(r"[?#]", url, maxsplit=1)[0])[:300], "verdict": scan.verdict, "score": round(scan.score, 2),
            "reasons": [clean(r)[:300] for r in scan.reasons[:6]]}
    return f"<scan_result>\n{json.dumps(data, ensure_ascii=False)}\n</scan_result>\n"


def build_messages(history: list[ChatMessage], url: str = "", scan: AnalyzeResponse | None = None,
                   max_chars: int = MAX_HISTORY_CHARS) -> list[dict]:
    msgs = [{"role": m.role, "content": clean(m.content)} for m in history[-MAX_TURNS:]]
    total, kept = 0, []
    for m in reversed(msgs):  # giữ các tin mới nhất trong giới hạn; tin cuối luôn được giữ
        total += len(m["content"])
        if kept and total > max_chars:
            break
        kept.append(m)
    kept.reverse()
    while kept[0]["role"] != "user":  # mô hình được train với lượt đầu là người dùng
        kept.pop(0)
    if scan is not None:
        kept[-1]["content"] = scan_block(url, scan) + kept[-1]["content"]
    return kept


async def _call_model(messages: list[dict]) -> str:
    headers = {"Authorization": f"Bearer {settings.llm_api_key}"} if settings.llm_api_key else {}
    # Ngắt nhanh khi máy chạy mô hình tắt (connect), nhưng chờ đủ lâu để sinh xong câu trả lời.
    timeout = httpx.Timeout(settings.llm_timeout_seconds, connect=5.0)
    async with httpx.AsyncClient(timeout=timeout) as client:
        res = await client.post(f"{model_url().rstrip('/')}/chat/completions", headers=headers, json={
            "model": settings.llm_model, "messages": messages, "temperature": 0, "max_tokens": MAX_REPLY_TOKENS,
            # LM Studio mặc định phạt lặp từ, làm câu trả lời lệch khỏi bản đã đánh giá.
            "repeat_penalty": 1.0,
        })
        res.raise_for_status()
        return res.json()["choices"][0]["message"]["content"]


async def _ask_own_model(messages: list[dict]) -> str | None:
    """None nếu mô hình riêng tắt, quá tải, quá giờ hoặc trả lời hỏng."""
    global _waiting, _down_until
    if not model_url() or _waiting >= MAX_WAITING or time.monotonic() < _down_until:
        return None

    async def in_turn() -> str:
        async with _gpu:
            return await _call_model(messages)

    _waiting += 1
    try:
        # Tính cả thời gian xếp hàng, để còn kịp hỏi Gemini trước khi trình duyệt bỏ cuộc.
        return clean(await asyncio.wait_for(in_turn(), settings.llm_timeout_seconds) or "") or None
    except (httpx.HTTPError, httpx.InvalidURL, TimeoutError, ValueError, KeyError, IndexError, TypeError) as err:
        if isinstance(err, (httpx.ConnectError, httpx.ConnectTimeout)):
            _down_until = time.monotonic() + RETRY_AFTER_DOWN
        log.warning("Mô hình riêng không trả lời được: %s", type(err).__name__)
        return None
    finally:
        _waiting -= 1


async def reply(history: list[ChatMessage], url: str = "", scan: AnalyzeResponse | None = None,
                page_info: str = "") -> tuple[str, str]:
    """Trả về (câu trả lời, nguồn): nguồn là "phishguard" (mô hình fine-tune) hoặc "gemini".
    `page_info`: thông tin về trang đang mở (page_facts.instruction), nối vào cuối system prompt."""
    asked = [m.content for m in history if m.role == "user"]
    messages = build_messages(history, url, scan)
    facts = page_info or facts_for(asked[-1], asked[-2] if len(asked) > 1 else "")
    context = " ".join(m["content"] for m in messages) + facts
    if text := await _ask_own_model([{"role": "system", "content": SYSTEM_PROMPT + facts}, *messages]):
        return list_lines(remove_hallucinations(text, context)), "phishguard"
    if text := clean(await gemini_client.chat(GEMINI_PROMPT + facts, messages) or "").replace("**", ""):
        return list_lines(remove_hallucinations(text, context)), "gemini"
    raise ChatUnavailable


async def reply_about_page(history: list[ChatMessage], page_text: str, scan: AnalyzeResponse,
                           known: list[str]) -> tuple[str, str]:
    """Trả lời câu hỏi về NỘI DUNG trang đang mở. Prompt riêng, ngắn: prompt chung làm mô hình chèn lời cảnh báo vào
    mọi câu và tự khẳng định trang chính thức. Kết quả quét nằm ở system prompt để trang không giả mạo được.
    `known`: thông tin code tra được về trang (page_facts)."""
    system = f"{PAGE_PROMPT}\n\nKết quả quét của PhishGuard: {VERDICT_NAME[scan.verdict]}."
    if scan.reasons:
        system += " Lý do: " + " ".join(clean(r)[:300] for r in scan.reasons[:4])
    system += "\nThông tin PhishGuard tra được, chỉ dùng khi được hỏi trang có đáng tin hay của ai:\n" + "\n".join(f"- {k}" for k in known)
    if scan.verdict != "safe":
        system += ("\n"
                   "Câu đầu tiên của câu trả lời phải cảnh báo điều này và khuyên không nhập thông tin. "
                   "Không lặp lại lời hứa, số điện thoại hay link của trang như thể là thật.")
    messages = build_messages(history, max_chars=1500)  # phần lớn context dành cho nội dung trang
    asked = " ".join(m["content"] for m in messages)
    messages[-1]["content"] = f"<page_data>\n{clean(page_text)}\n</page_data>\n{messages[-1]['content']}"
    # Trang đáng ngờ: số điện thoại, link trong trang không được coi là "đã biết", nên bị bỏ khỏi câu trả lời.
    context = asked + (" " + page_text if scan.verdict == "safe" else "")
    if text := await _ask_own_model([{"role": "system", "content": system}, *messages]):
        source = "phishguard"
    elif text := clean(await gemini_client.chat(system, messages) or ""):
        source = "gemini"
    else:
        raise ChatUnavailable
    text = text.replace("**", "")
    if scan.verdict != "safe":  # câu thay thế mặc định ("số ghi trong ứng dụng") ghép vào đây nghe như lời khuyên gọi để nhận quà
        text = PHONE.sub("(số do trang này đưa ra, không nên gọi)", text)
    return list_lines(remove_hallucinations(text, context)), source
