"""Chạy lại phép đo ngày 20/12/2026 (docs/BAO_CAO_CAI_TIEN_PHAT_HIEN.md):  python -m eval.audit.run

Tắt Gemini, Google Safe Browsing, danh sách đen/trắng, cache: chỉ đo luật + học máy + tuổi tên miền. Không mở trang nào,
chỉ đọc địa chỉ. Cần mạng để tra tuổi tên miền (RDAP) nên kết quả có thể lệch một vài mẫu giữa các lần chạy.
"""
import asyncio
import collections
import json
import logging
from pathlib import Path

from app import service
from app.config import settings
from app.domains import urlsplit
from app.schemas import AnalyzeRequest, EmailRequest
from tests.test_api import FakeDB

HERE = Path(__file__).parent
LINKS = [("Trang thật 181 (dùng để chỉnh)", "trang_that_181.txt"), ("Trang thật 261 (không dùng để chỉnh)", "../legit_hosts.txt"),
         ("Tranco ngẫu nhiên 300", "tranco_300.txt"), ("Tên miền .vn ngẫu nhiên 200", "tranco_vn_200.txt"),
         ("LỪA ĐẢO OpenPhish 277", "openphish_277.txt")]


def read(name: str) -> list[str]:
    lines = [x.strip() for x in (HERE / name).read_text(encoding="utf-8").splitlines()]
    return [x.replace("hxxp", "http", 1) if "://" in x else f"https://{x}/" for x in lines if x and not x.startswith("#")]


async def link(gate, url, password):
    p = urlsplit(url)
    async with gate:
        return await service.analyze(FakeDB(), AnalyzeRequest(
            url=url, hostname=p.hostname or "", protocol=p.scheme + ":", title="", form_count=int(password),
            has_password_field=password, link_count=0, external_link_count=0, collected_at=0))


async def main() -> None:
    logging.disable(logging.CRITICAL)
    settings.gemini_api_key = settings.safe_browsing_key = settings.llm_url = ""
    gate = asyncio.Semaphore(8)
    for name, file in LINKS:
        for password in (False, True):
            results = await asyncio.gather(*(link(gate, u, password) for u in read(file)))
            print(f"{name:40} {'có ô mật khẩu' if password else 'chỉ địa chỉ  '}", dict(collections.Counter(r.verdict for r in results)))
    for name, mails in json.loads((HERE / "email_tin_nhan.json").read_text(encoding="utf-8")).items():
        count = collections.Counter()
        for m in mails:
            r = await service.analyze_email(FakeDB(), EmailRequest(**{k: v for k, v in m.items() if k != "nhan"}))
            count[f"{m['nhan']}: {'an toàn' if r.verdict == 'safe' else 'cảnh báo'}"] += 1
        print(f"Email, tin nhắn: {name}", dict(count))


if __name__ == "__main__":
    asyncio.run(main())
