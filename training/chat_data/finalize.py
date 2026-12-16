"""Lọc reviewed.jsonl (tải từ review.html) thành bộ dữ liệu cuối → data/final.jsonl. File gốc giữ nguyên.

    python finalize.py          # rồi: python check.py data/final.jsonl --split

- Mẫu người đã duyệt: giữ, trừ mẫu bị sửa chữ (bản sửa do ChatGPT viết: điều khoản OpenAI hạn chế dùng để phát triển model).
- Mẫu chưa đọc: điểm model chấm ≥ 4 thì nhận (auto_accepted), ≤ 3 thì bỏ.
- Bỏ mẫu mà trợ lý tự đưa ra tên miền không phân giải DNS được (model hay bịa trang "cơ quan nhà nước").
"""
import collections
import re
import socket
import time

from common import CATEGORIES, DATA, URL, load_jsonl, save_jsonl

# Tên miền giả dùng làm ví dụ để dạy (common.FACTS) và đuôi nói chung: không phải link bịa.
TEACHING = re.compile(r"(?:^|\.)xac-minh\.top$|^shopee-hoantien\.vn$|^(?:gov|edu|com)\.vn$")


def new_hosts(rec: dict) -> set[str]:
    """Tên miền trợ lý tự đưa ra (không có trong lời người dùng trước đó)."""
    seen, out = "", set()
    for m in rec["messages"]:
        if m["role"] == "user":
            seen += m["content"].lower()
            continue
        for u in URL.findall(m["content"]):
            host = re.sub(r"^https?://", "", u.lower()).split("/")[0].strip(".,;:'\"*`")
            if host and host.removeprefix("www.") not in seen and not TEACHING.search(host):
                out.add(host.removeprefix("www."))
    return out


def resolves(host: str) -> bool:
    for name in (host, "www." + host):  # nhiều trang thật chỉ có bản ghi cho www
        for _ in range(2):
            try:
                socket.getaddrinfo(name, 443)
                return True
            except (OSError, UnicodeError):
                time.sleep(0.2)
    return False


def main() -> None:
    if not resolves("google.com"):
        raise SystemExit("Không có mạng: không kiểm tra được tên miền.")
    records = load_jsonl(DATA / "reviewed.jsonl")
    original = {r["id"]: r["messages"] for r in load_jsonl(DATA / "judged.jsonl")}
    dead = {h for h in set().union(*map(new_hosts, records)) if not resolves(h)}
    kept, why = [], collections.Counter()
    for r in records:
        human = r.get("reviewed") and not r.get("auto_accepted")
        if human and r["messages"] != original[r["id"]]:
            why["người duyệt sửa (bản sửa của ChatGPT)"] += 1
        elif not human and r["judge"]["score"] <= 3:
            why["điểm ≤ 3"] += 1
        elif new_hosts(r) & dead:
            why["tên miền không truy ra được" + (" (mẫu người đã duyệt)" if human else "")] += 1
        else:
            kept.append(r if human else {**r, "reviewed": True, "auto_accepted": True})
    save_jsonl(DATA / "final.jsonl", kept)
    print(f"{len(records)} → {len(kept)} mẫu. Bỏ: {dict(why)}")
    print("Tên miền không truy ra được:", ", ".join(sorted(dead)))
    print({c: sum(r["category"] == c for r in kept) for c in CATEGORIES})


if __name__ == "__main__":
    main()
