"""Trợ lý chat: gọi mô hình đã fine-tune (Qwen3-4B) chạy trong LM Studio qua API kiểu OpenAI.

Mô hình chạy ở máy cá nhân nên có thể tắt bất cứ lúc nào: mọi lỗi đều thành ChatUnavailable (503),
trang web khi đó dùng câu trả lời soạn sẵn. Nội dung chat KHÔNG lưu vào database và không ghi log."""
import asyncio
import json
import logging
import re
from pathlib import Path

import httpx

from .config import settings
from .schemas import AnalyzeResponse, ChatMessage

log = logging.getLogger(__name__)

SYSTEM_PROMPT = (Path(__file__).parent / "chat_prompt.txt").read_text(encoding="utf-8").strip()

MAX_TURNS = 8               # số tin nhắn gần nhất gửi cho mô hình
MAX_HISTORY_CHARS = 5000    # context 4096 token, còn phải chừa chỗ cho system prompt và câu trả lời
MAX_REPLY_TOKENS = 400
MAX_WAITING = 4             # GPU trả lời từng câu một; đông hơn thì báo bận thay vì bắt chờ mãi

# Các thẻ đánh dấu DỮ LIỆU trong system prompt: chỉ backend được tạo, người dùng gõ vào thì bỏ.
RESERVED_TAG = re.compile(r"<\s*/?\s*(?:scan_result|page_data|message_data)\b[^>]*>?|<\|[^|>]*\|>", re.I)

_gpu = asyncio.Semaphore(1)
_waiting = 0


class ChatUnavailable(Exception):
    """Mô hình tắt, quá tải hoặc trả lời hỏng."""


def clean(text: str) -> str:
    # Lặp tới khi hết: "<scan_<scan_result>result>" bỏ một lần lại ghép thành thẻ mới.
    while (out := RESERVED_TAG.sub(" ", text)) != text:
        text = out
    return text.strip()


def scan_block(url: str, scan: AnalyzeResponse) -> str:
    """Cùng định dạng với dữ liệu train (training/chat_data/build_scan_inputs.py)."""
    data = {"url": clean(url)[:300], "verdict": scan.verdict, "score": round(scan.score, 2),
            "reasons": [clean(r)[:300] for r in scan.reasons[:6]]}
    return f"<scan_result>\n{json.dumps(data, ensure_ascii=False)}\n</scan_result>\n"


def build_messages(history: list[ChatMessage], url: str = "", scan: AnalyzeResponse | None = None) -> list[dict]:
    msgs = [{"role": m.role, "content": clean(m.content)} for m in history[-MAX_TURNS:]]
    total, kept = 0, []
    for m in reversed(msgs):  # giữ các tin mới nhất trong giới hạn; tin cuối luôn được giữ
        total += len(m["content"])
        if kept and total > MAX_HISTORY_CHARS:
            break
        kept.append(m)
    kept.reverse()
    while kept[0]["role"] != "user":  # mô hình được train với lượt đầu là người dùng
        kept.pop(0)
    if scan is not None:
        kept[-1]["content"] = scan_block(url, scan) + kept[-1]["content"]
    return [{"role": "system", "content": SYSTEM_PROMPT}, *kept]


async def _call_model(messages: list[dict]) -> str:
    headers = {"Authorization": f"Bearer {settings.llm_api_key}"} if settings.llm_api_key else {}
    # Ngắt nhanh khi máy chạy mô hình tắt (connect), nhưng chờ đủ lâu để sinh xong câu trả lời.
    timeout = httpx.Timeout(settings.llm_timeout_seconds, connect=5.0)
    async with httpx.AsyncClient(timeout=timeout) as client:
        res = await client.post(f"{settings.llm_url.rstrip('/')}/chat/completions", headers=headers, json={
            "model": settings.llm_model, "messages": messages, "temperature": 0, "max_tokens": MAX_REPLY_TOKENS,
            # LM Studio mặc định phạt lặp từ, làm câu trả lời lệch khỏi bản đã đánh giá.
            "repeat_penalty": 1.0,
        })
        res.raise_for_status()
        return res.json()["choices"][0]["message"]["content"]


async def reply(history: list[ChatMessage], url: str = "", scan: AnalyzeResponse | None = None) -> str:
    global _waiting
    if not settings.llm_url or _waiting >= MAX_WAITING:
        raise ChatUnavailable
    _waiting += 1
    try:
        async with _gpu:
            text = await _call_model(build_messages(history, url, scan))
    except (httpx.HTTPError, httpx.InvalidURL, ValueError, KeyError, IndexError, TypeError) as err:
        log.warning("Trợ lý chat không trả lời được: %s", type(err).__name__)
        raise ChatUnavailable from err
    finally:
        _waiting -= 1
    text = clean(text or "")
    if not text:
        raise ChatUnavailable
    return text
