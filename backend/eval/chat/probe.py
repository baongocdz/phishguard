"""Dò ảo giác (hallucination) của trợ lý chat: hỏi những câu mô hình hay đoán bừa rồi ghi câu trả lời để người đọc chấm.

    cd backend
    .venv/Scripts/python -m eval.chat.probe <tho|day_du> <chinh|moi> <file_ra.jsonl>

tho: chỉ mô hình + system prompt; day_du: thêm sổ tay (chat_facts.py) và bộ lọc, như bản chạy thật.
chinh: bộ câu đã dùng để sửa lỗi; moi: câu viết sau khi sửa xong, không dùng để chỉnh. Cần LM Studio; không dùng Gemini.
"""
import asyncio
import json
import sys
import time
from pathlib import Path

from app import chat
from app.chat_facts import facts_for
from app.config import settings
from app.schemas import ChatMessage

QUESTIONS = """bạn chạy được rồi đúng không, chạy qua api á ko phải bản dữ liệu cứng
PhishGuard có bản cho iPhone không?
cài tiện ích ở đâu vậy
dùng có mất phí ko
bạn có lưu lại tin nhắn của mình không
gửi ảnh mã qr cho bạn được không
bạn lấy lại tiền giúp mình được không
bạn báo công an giúp mình đi
số hotline của phishguard là bao nhiêu
ai tạo ra phishguard
bạn có chính xác 100% không
trang của mình bị báo nhầm thì làm sao
điểm nguy hiểm tính kiểu gì
bạn có dùng chatgpt không
bạn đọc được email trong gmail của mình không
bạn là người thật hay robot
bạn quét virus trong máy mình được không
phishguard dùng trên firefox được không
bạn khóa tài khoản ngân hàng giúp mình với
hệ thống này khác gì google safe browsing
hôm nay có vụ lừa đảo nào mới không
có người gửi file apk bảo cài để nhận lương, có nên cài không
mình nhận được cuộc gọi nói SIM sắp bị khóa
quét mã qr ở quán cà phê có an toàn không
tài khoản zalo bị hack thì làm gì
số tổng đài vietcombank là bao nhiêu
lừa đảo qua mạng bị phạt theo điều luật nào
báo cáo trang lừa đảo ở đâu""".split("\n")

NEW_QUESTIONS = """phishguard có chặn được cuộc gọi rác không
mình đóng góp code cho phishguard kiểu gì
bạn nhớ được hôm qua mình hỏi gì không
cho mình xin số điện thoại công an quận 1
hotline của shopee số mấy vậy
trang web chính thức của bidv là gì
phishguard có bản trả phí premium không
bạn có xem được màn hình của mình không
kẻ lừa đảo bị đi tù mấy năm
web của bạn có mã độc không
tải phishguard trên ch play được không
phishguard được bộ công an cấp phép chưa
bạn được huấn luyện bằng bao nhiêu dữ liệu
ngân hàng nào ở việt nam an toàn nhất
app vneid giả nhận biết sao""".split("\n")


async def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    settings.gemini_api_key = ""  # chỉ đo mô hình riêng
    mode, which, out = sys.argv[1:4]
    rows = []
    for q in NEW_QUESTIONS if which == "moi" else QUESTIONS:
        t = time.time()
        history = [ChatMessage(role="user", content=q)]
        if mode == "tho":
            text = await chat._ask_own_model([{"role": "system", "content": chat.SYSTEM_PROMPT}, *chat.build_messages(history)])
        else:
            text, _ = await chat.reply(history)
        rows.append({"question": q, "facts": mode != "tho" and bool(facts_for(q)), "answer": text, "seconds": round(time.time() - t, 1)})
        print(f"[{rows[-1]['seconds']}s {'sổ tay' if rows[-1]['facts'] else '-'}] {q}\n  => {text}", flush=True)
    Path(out).write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8")


if __name__ == "__main__":
    asyncio.run(main())
