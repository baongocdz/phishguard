import asyncio
import hashlib
import logging
import re
from datetime import datetime, timedelta, timezone

from . import gemini_client
from .config import settings
from .domains import cache_key, candidate_domains, is_lan_host, registrable_domain, urlsplit
from .gemini_client import GeminiOutput
from .email_rules import (DOMAIN_IN_TEXT, OLD_DOMAIN_DAYS, RESTRICTED_SUFFIX, _domain_of, can_be_established, domains_to_look_up, email_checks,
                          established_domains, is_official_and_clean, normalize_email, run_email_rules, soften_wording_only)
from . import domain_age, ml, safebrowsing, shortlinks, text_ml, url_model
from .heuristics import BRANDS, GAMBLING_REASON, USER_CONTENT, is_trusted_host, run_heuristics, verdict_of
from .popular import is_popular
from .schemas import (AnalyzeRequest, AnalyzeResponse, EmailRequest, PredictUrlResponse, ReportRequest,
                      Signal)

log = logging.getLogger("phishguard.service")

SEVERITY = {"safe": 0, "suspicious": 1, "phishing": 2}
# Tăng khi đổi cách chấm hoặc định dạng kết quả để bỏ qua kết quả cũ trong cache
# (v2: có breakdown, tên miền na ná, Safe Browsing, mạng nội bộ).
CACHE_VERSION = "v20"


OWN_HOSTS = {"phishguard-backend-g3w0.onrender.com"}  # chính trang PhishGuard


def ml_skipped(host: str) -> bool:
    """Tên miền mà học máy KHÔNG chấm (luật vẫn chạy). Dùng chung với eval/train_url_xgb.py.
    - Chính chủ của thương hiệu: chính vì hay bị giả mạo nên mô hình dễ chấm nhầm (vd shopee.vn).
    - .gov/.edu: mô hình học từ tên miền quốc tế nên dễ chấm nhầm (tdmu.edu.vn).
    - Trang phổ biến (mail.yahoo.com, coinbase.com — xem scripts/build_popular.py).
    - Đúng tên máy của nơi người dùng tự đăng nội dung (docs.google.com, gist.github.com): trang thật và
      trang lừa đảo dùng CÙNG tên máy nên chấm tên máy không phân biệt được; việc đó để luật đọc nội dung,
      Gemini, Safe Browsing. Còn ten-tu-dat.github.io thì vẫn chấm (phần tên do người tạo trang đặt).
    - Tên máy không có dấu chấm (localhost, máy nội bộ): không phải tên miền, mô hình chấm vô nghĩa
      (localhost từng bị chấm 97% lừa đảo)."""
    host = host.lower().rstrip(".")
    return bool("." not in host or is_trusted_host(host) or RESTRICTED_SUFFIX.search(host) or is_popular(host)
                or host in USER_CONTENT or host in OWN_HOSTS)


def url_prediction(host: str) -> tuple[float | None, float, float]:
    """(xác suất lừa đảo, ngưỡng cộng 0.3, ngưỡng cộng 0.15). Dùng XGBoost (app/url_model.py);
    chưa có file mô hình thì quay về Logistic Regression cũ (app/ml.py)."""
    if url_model.loaded():
        return url_model.predict(host), *url_model.thresholds()
    return ml.predict(host), 0.9, 0.7


def url_reasons(host: str) -> list[str]:
    """Đặc trưng đẩy điểm về phía lừa đảo nhiều nhất (chỉ có với XGBoost)."""
    return [name for name, _ in url_model.explain(host)] if url_model.loaded() else []


def predict_url(url: str) -> PredictUrlResponse:
    raw = url.strip()
    host = (urlsplit(raw if "://" in raw else "http://" + raw).hostname or "").lower()
    prob, high, low = url_prediction(host)
    label = "safe" if prob is None or prob < low else "suspicious" if prob < high else "phishing"
    return PredictUrlResponse(label=label, probability=None if prob is None else round(prob, 4),
                              reasons=url_reasons(host),
                              model="xgboost" if url_model.loaded() else "logistic-regression",
                              used_in_analyze=not ml_skipped(host))


def apply_ml(req: AnalyzeRequest, result: AnalyzeResponse) -> AnalyzeResponse:
    """Cộng điểm từ mô hình ML (xem eval/results/URL_MODEL_REPORT.md)."""
    host = req.hostname.lower()
    if ml_skipped(host):
        return result
    prob, high, low = url_prediction(host)
    score = ml.combine(result.score, prob, high, low)
    if score == result.score:
        return result
    why = url_reasons(host)
    reason = f"Mô hình học máy đánh giá tên miền giống trang lừa đảo ({prob:.0%})" + (
        f": {', '.join(why)}." if why else ".")
    signal = Signal(layer="ml", label=reason, points=round(score - result.score, 2))
    return AnalyzeResponse(verdict=verdict_of(score), score=score, reasons=result.reasons + [reason],
                           source=result.source, breakdown=result.breakdown + [signal])


# accounts.krafton.com, online.acb.com.vn; KHÔNG khớp belep-telekom-hu.vh23952.vh.net.pl (khách thuê hosting tự đặt).
SIMPLE_SUBDOMAIN = re.compile(r"^(?:[a-z]{1,20}\.){0,2}$")


def soften_ml_reason(req: AnalyzeRequest, result: AnalyzeResponse) -> AnalyzeResponse:
    """Kết luận vẫn là an toàn thì không ghi "giống trang lừa đảo (78%)": người đọc tưởng tự mâu thuẫn. Điểm giữ nguyên."""
    old = {s.label for s in result.breakdown if s.layer == "ml"}
    if result.verdict != "safe" or not old:
        return result
    why = url_reasons(req.hostname.lower())
    note = "Tên miền hơi lạ theo mô hình học máy, nhưng chưa đủ để coi là đáng ngờ" + (f" ({', '.join(why)})." if why else ".")
    return result.model_copy(update={
        "reasons": [note if r in old else r for r in result.reasons],
        "breakdown": [s.model_copy(update={"label": note}) if s.layer == "ml" else s for s in result.breakdown]})


async def drop_ml_if_established(req: AnalyzeRequest, result: AnalyzeResponse) -> AnalyzeResponse:
    """Học máy chỉ nhìn TÊN máy nên hay chấm nhầm tên miền phụ của trang thật (accounts.krafton.com, my.azdigi.com).
    Tên miền gốc đăng ký từ 1 năm và tên không nhái thương hiệu thì bỏ điểm học máy. Đã đo trên link OpenPhish thật trước khi
    thêm luật này (docs/GHI_CHU_DU_AN.md, 20/12/2026)."""
    ml_points = sum(s.points for s in result.breakdown if s.layer == "ml")
    base = registrable_domain(req.hostname)
    if not ml_points or result.verdict == "safe" or req.protocol != "https:" or not can_be_established(base) \
            or not SIMPLE_SUBDOMAIN.match(req.hostname.lower().rstrip(".").removesuffix(base)) \
            or any("thương hiệu" in s.label or "nhà nước" in s.label for s in result.breakdown if s.layer == "rule"):
        return result
    age = await _age(req.hostname)
    if age is None or age < OLD_DOMAIN_DAYS:
        return result
    score = round(sum(s.points for s in result.breakdown if s.layer != "ml"), 2)
    score = min(1.0, score)
    dropped = {s.label for s in result.breakdown if s.layer == "ml"}
    note = f"Tên miền {base} đã đăng ký {age // 365} năm nên không tính điểm học máy theo tên miền."
    return result.model_copy(update={
        "score": score, "verdict": verdict_of(score), "reasons": [r for r in result.reasons if r not in dropped],
        "breakdown": [s for s in result.breakdown if s.layer != "ml"] + [Signal(layer="age", label=note, points=0.0)]})


async def apply_domain_age(req: AnalyzeRequest, result: AnalyzeResponse) -> AnalyzeResponse:
    """Tên miền mới đăng ký thì cộng điểm (xem app/domain_age.py). Bỏ qua khi đã chắc là
    lừa đảo (đỡ một lượt tra cứu) hoặc là tên miền chính chủ của thương hiệu."""
    if result.score >= 0.6 or is_trusted_host(req.hostname):
        return result
    # Chỉ tra khi đáng tra: người dùng chủ động kiểm tra (dán link, quét QR), trang có
    # form/mật khẩu, hoặc đã có dấu hiệu nghi ngờ. Trang đọc báo bình thường thì bỏ qua.
    worth = req.kind != "page" or req.has_password_field or req.form_count > 0 or result.score >= 0.2
    if not worth:
        return result
    age = await domain_age.age_days(req.hostname)
    points = domain_age.points_for(age)
    if not points:
        return result
    score = min(1.0, round(result.score + points, 2))
    reason = f"Tên miền mới đăng ký {age} ngày trước (trang lừa đảo thường dùng tên miền mới)."
    signal = Signal(layer="age", label=reason, points=round(score - result.score, 2))
    return AnalyzeResponse(verdict=verdict_of(score), score=score, reasons=result.reasons + [reason],
                           source=result.source, breakdown=result.breakdown + [signal])


def apply_text_ml(req: EmailRequest, result: AnalyzeResponse) -> AnalyzeResponse:
    """Cộng điểm từ mô hình học máy cho email/tin nhắn (app/text_ml.py), tối đa 0.3."""
    prob = text_ml.predict(f"{req.subject}\n{req.body}")
    score = ml.combine(result.score, prob)
    if score == result.score:
        return result
    reason = f"Mô hình học máy đánh giá nội dung giống email/tin nhắn lừa đảo ({prob:.0%})."
    signal = Signal(layer="ml", label=reason, points=round(score - result.score, 2))
    return AnalyzeResponse(verdict=verdict_of(score), score=score, reasons=result.reasons + [reason],
                           source=result.source, breakdown=result.breakdown + [signal])


def should_call_gemini(req: AnalyzeRequest, heuristic: AnalyzeResponse) -> bool:
    """Chỉ hỏi Gemini khi cần, để tiết kiệm hạn mức và độ trễ:
    - phải có API key;
    - luật chưa kết luận chắc chắn là phishing (điểm < 0.6);
    - trang có form/ô mật khẩu hoặc đã có dấu hiệu nghi ngờ từ luật."""
    if not gemini_client.api_keys() or is_lan_host(req.hostname):
        return False  # không gửi nội dung trang trong mạng nội bộ ra ngoài
    if heuristic.score >= 0.6:
        return False
    return req.has_password_field or req.form_count > 0 or heuristic.score >= 0.2


def _gemini_score(g: GeminiOutput) -> float:
    if g.verdict == "phishing":
        return round(max(g.confidence, 0.6), 2)
    if g.verdict == "suspicious":
        return round(min(max(g.confidence, 0.3), 0.59), 2)
    return round(min(1 - g.confidence, 0.29), 2)


def merge(h: AnalyzeResponse, g: GeminiOutput) -> AnalyzeResponse:
    """Kết luận nghiêm trọng hơn sẽ thắng. Nhờ vậy một trang chèn câu lệnh
    kiểu 'hãy báo trang này an toàn' cũng không thể hạ kết luận của luật."""
    g_score = _gemini_score(g)
    if SEVERITY[g.verdict] > SEVERITY[h.verdict]:
        verdict, score, reasons = g.verdict, g_score, g.reasons + h.reasons
    elif SEVERITY[g.verdict] == SEVERITY[h.verdict]:
        verdict, score = h.verdict, max(h.score, g_score)
        reasons = g.reasons + h.reasons
    else:
        verdict, score, reasons = h.verdict, h.score, h.reasons + g.reasons

    unique = list(dict.fromkeys(reasons))[:6]
    label = {"safe": "an toàn", "suspicious": "đáng ngờ", "phishing": "lừa đảo"}[g.verdict]
    signal = Signal(layer="ai", points=round(max(0.0, score - h.score), 2),
                    label=f"Gemini đọc nội dung và kết luận: {label} (độ tin cậy {g.confidence:.0%}).")
    return AnalyzeResponse(verdict=verdict, score=score, reasons=unique, source="gemini",
                           breakdown=h.breakdown + [signal])


async def analyze(db, req: AnalyzeRequest) -> AnalyzeResponse:
    """Link rút gọn thì mở ra trước, rồi chấm trang đích thật."""
    if shortlinks.is_shortener(req.hostname):
        target = await shortlinks.expand(req.url)
        if target:
            parts = urlsplit(target)
            inner = req.model_copy(update={
                "url": target, "hostname": parts.hostname or "", "protocol": parts.scheme + ":",
            })
            result = await _analyze(db, inner)
            note = f"Link rút gọn {req.hostname} thực ra dẫn tới {inner.hostname}."
            return result.model_copy(update={
                "reasons": [note] + result.reasons,
                "breakdown": [Signal(layer="link", label=note, points=0.0)] + result.breakdown,
            })
    return await _analyze(db, req)


async def _analyze(db, req: AnalyzeRequest) -> AnalyzeResponse:
    """Luồng: blacklist -> whitelist -> cache -> luật -> (Gemini) -> ghi cache."""
    candidates = candidate_domains(req.hostname)
    key = f"{CACHE_VERSION}:{cache_key(req.url)}"

    # Hỏi 3 bảng cùng lúc thay vì lần lượt: mỗi lượt tới Atlas mất vài trăm ms.
    black, white, cached, reporters = await asyncio.gather(
        db["blacklist"].find_one({"domain": {"$in": candidates}}),
        db["whitelist"].find_one({"domain": {"$in": candidates}}),
        db["cache"].find_one({"key": key}),
        count_reporters(db, req.hostname),
    )

    # Blacklist thắng nếu một tên miền nằm ở cả hai danh sách (an toàn hơn).
    if black:
        return AnalyzeResponse(
            verdict="phishing", score=1.0,
            reasons=["Tên miền nằm trong danh sách đen."], source="blacklist",
            breakdown=[Signal(layer="list", points=1.0, label=f"Danh sách đen: {black['domain']}"
                              + (" (nguồn OpenPhish)" if black.get("source") == "openphish" else ""))],
        )

    if white:
        return AnalyzeResponse(
            verdict="safe", score=0.0,
            reasons=["Tên miền nằm trong danh sách tin cậy."], source="whitelist",
            breakdown=[Signal(layer="list", label=f"Danh sách tin cậy: {white['domain']}", points=0.0)],
        )

    # Dán link thì chỉ thấy tên miền; mở trang mới thấy chữ cờ bạc → kết quả cũ chưa có dấu hiệu này thì chấm lại.
    def gambling(result: AnalyzeResponse) -> bool:
        return any(r.startswith(GAMBLING_REASON) for r in result.reasons)
    if cached:
        result = AnalyzeResponse(**cached["result"])
        if gambling(result) or not gambling(run_heuristics(req)):
            result.source = "cache"
            return result

    # Danh sách trang độc hại của Google (chỉ hỏi khi chưa có trong cache).
    threat = await safebrowsing.check(req.url)
    if threat:
        label = safebrowsing.THREAT_LABEL.get(threat, threat)
        reason = f"Google Safe Browsing đánh dấu đây là {label}."
        result = AnalyzeResponse(verdict="phishing", score=1.0, reasons=[reason], source="safebrowsing",
                                 breakdown=[Signal(layer="intel", label=reason, points=1.0)])
        await _save_cache(db, key, req.hostname, result)
        return result

    result = await drop_ml_if_established(req, apply_ml(req, run_heuristics(req)))
    result = apply_community(req, result, reporters)
    result = await apply_domain_age(req, result)
    gemini_failed = False

    if should_call_gemini(req, result):
        g = await gemini_client.classify_with_gemini(req)
        if g is None:
            gemini_failed = True  # dùng kết quả của luật, nhưng KHÔNG ghi cache
        else:
            result = merge(result, g)

    result = soften_ml_reason(req, result)
    if not gemini_failed:
        await _save_cache(db, key, req.hostname, result)
    return result


async def _save_cache(db, key: str, hostname: str, result: AnalyzeResponse) -> None:
    await db["cache"].update_one(
        {"key": key},
        {"$set": {"key": key, "hostname": hostname, "result": result.model_dump(),
                  "created_at": datetime.now(timezone.utc)}},
        upsert=True,
    )


async def _age(domain: str) -> int | None:
    """RDAP lần đầu hay quá 3 s: thử lại một lần (không tra được thì thư thật dễ bị báo nhầm)."""
    age = await domain_age.age_days(domain)
    return age if age is not None else await domain_age.age_days(domain)


async def analyze_email(db, req: EmailRequest) -> AnalyzeResponse:
    """Luồng email: cache -> luật email -> (Gemini) -> ghi cache."""
    # Link phải nằm trong khóa: cùng nội dung nhưng link thật bị thay bằng link lừa đảo là hai email khác nhau.
    links = "\n".join(link.href for link in req.links)
    key = f"email:{CACHE_VERSION}:" + hashlib.sha256(
        f"{req.sender}\n{req.subject}\n{req.body}\n{links}".encode()
    ).hexdigest()
    cached = await db["cache"].find_one({"key": key})
    if cached:
        result = AnalyzeResponse(**cached["result"])
        result.source = "cache"
        return result

    # Mở tối đa 3 link rút gọn, và tối đa 3 link theo dõi của dịch vụ gửi thư mà chữ hiển thị là một tên miền
    # (chỉ khi đó mới cần đích thật để so "hiển thị khác thật"; link theo dõi thì không gửi yêu cầu tới trang đích).
    def host_of(link):
        return urlsplit(link.href).hostname or ""
    short = [i for i, l in enumerate(req.links) if shortlinks.is_shortener(host_of(l))][:3]
    tracked = [i for i, l in enumerate(req.links)
               if shortlinks.is_tracker(host_of(l)) and DOMAIN_IN_TEXT.search(l.text.lower())][:3]
    if short or tracked:
        targets = await asyncio.gather(*(shortlinks.expand(req.links[i].href) for i in short),
                                       *(shortlinks.expand(req.links[i].href, stop_at_destination=True) for i in tracked))
        short = short + tracked
        links = list(req.links)
        for i, target in zip(short, targets):
            if target:
                links[i] = links[i].model_copy(update={"href": target})
        req = req.model_copy(update={"links": links})

    rules = run_email_rules(req)
    raw, req = req, normalize_email(req)  # học máy, Gemini đọc bản đã gỡ ký tự ẩn; luật cần bản gốc để thấy chữ giả
    # Thư từ tên miền chính chủ, link sạch (thông báo bảo mật của Google, ngân hàng): tin luôn. Gemini đọc
    # "phát hiện đăng nhập lạ…" dễ đoán là đáng ngờ; giả mạo đúng tên miền thì chính Gmail chặn (DMARC).
    official = is_official_and_clean(rules)
    result = rules if official else apply_text_ml(req, rules)
    ages: dict[str, int | None] = {}
    trusted: frozenset[str] = frozenset()
    if not official:
        sender_base = registrable_domain(_domain_of(req.sender))
        # Thư bị nghi ngờ mới tra tuổi mọi link; thư bình thường chỉ tra người gửi (để hiện ở mục "Đã kiểm tra").
        wanted = [d for d in domains_to_look_up(req) if result.verdict != "safe" or d == sender_base]
        ages = dict(zip(wanted, await asyncio.gather(*(_age(d) for d in wanted))))
        trusted = established_domains(req, ages)
        rules = run_email_rules(raw, trusted)  # chấm lại khi đã biết tên miền nào có gốc gác
        result = soften_wording_only(req, rules, apply_text_ml(req, rules), trusted)
    gemini_failed = False
    # Email do người dùng chủ động mở/dán nên hỏi Gemini khi luật chưa chắc chắn.
    if gemini_client.api_keys() and result.score < 0.6 and not official:
        g = await gemini_client.classify_email(req, sorted(trusted))
        if g is None:
            gemini_failed = True
        else:
            result = merge(result, g)
    result = result.model_copy(update={"checks": email_checks(req, ages.get(registrable_domain(_domain_of(req.sender))), trusted)})

    if not gemini_failed:
        await db["cache"].update_one(
            {"key": key},
            {"$set": {"key": key, "hostname": "", "result": result.model_dump(),
                      "created_at": datetime.now(timezone.utc)}},
            upsert=True,
        )
    return result


async def record_event(db, kind: str, hostname: str, result: AnalyzeResponse) -> None:
    """Lưu lịch sử để dashboard thống kê. Chỉ lưu tên miền, không lưu URL đầy đủ
    hay nội dung email (có thể chứa thông tin cá nhân). Lỗi ghi log không được
    làm hỏng phản hồi cho người dùng."""
    if kind == "page" and result.verdict == "safe":
        hostname = ""  # trang an toàn người dùng tự mở: chỉ đếm, không lưu là trang nào
    try:
        await db["events"].insert_one({
            "kind": kind,
            "hostname": hostname,
            "verdict": result.verdict,
            "source": result.source,
            "score": result.score,
            "at": datetime.now(timezone.utc),
        })
    except Exception as e:
        log.warning("Không ghi được event: %s", e)


def sender_domain(req: EmailRequest) -> str:
    return _domain_of(req.sender)


REPORT_WINDOW_DAYS = 30


def reporter_id(ip: str) -> str:
    """Băm IP người báo (không lưu IP thật) để đếm số NGƯỜI khác nhau, không phải số lần bấm."""
    return hashlib.sha256(f"phishguard-report:{ip}".encode()).hexdigest()[:16]


async def count_reporters(db, hostname: str) -> int:
    since = datetime.now(timezone.utc) - timedelta(days=REPORT_WINDOW_DAYS)
    ids = await db["reports"].distinct(
        "reporter", {"hostname": hostname.lower(), "kind": "phishing", "at": {"$gte": since}})
    return len([i for i in ids if i])


async def save_report(db, req: ReportRequest, ip: str = "") -> None:
    host = req.hostname.lower()
    await db["reports"].insert_one({
        "url": req.url[:2048],
        "hostname": host,
        "kind": req.kind,
        "note": req.note,
        "reporter": reporter_id(ip),
        "at": datetime.now(timezone.utc),
    })
    # Đủ người báo thì xóa kết quả cũ trong cache để lần kiểm tra sau tính điểm cộng đồng ngay.
    if req.kind == "phishing" and await count_reporters(db, host) >= settings.report_threshold:
        await db["cache"].delete_many({"hostname": host})


def apply_community(req: AnalyzeRequest, result: AnalyzeResponse, reporters: int) -> AnalyzeResponse:
    """Nhiều người khác nhau báo lừa đảo thì cộng +0.3 (một mình không đủ kết luận lừa đảo)."""
    if reporters < settings.report_threshold or is_trusted_host(req.hostname):
        return result
    score = min(1.0, round(result.score + 0.3, 2))
    reason = f"{reporters} người dùng khác nhau đã báo trang này là lừa đảo."
    signal = Signal(layer="community", label=reason, points=round(score - result.score, 2))
    return AnalyzeResponse(verdict=verdict_of(score), score=score, reasons=result.reasons + [reason],
                           source=result.source, breakdown=result.breakdown + [signal])


async def public_stats(db, metrics_csv) -> dict:
    import csv

    events = db["events"]
    total, phishing, suspicious, qr, email, black, white = await asyncio.gather(
        events.count_documents({}),
        events.count_documents({"verdict": "phishing"}),
        events.count_documents({"verdict": "suspicious"}),
        events.count_documents({"kind": "qr"}),
        events.count_documents({"kind": "email"}),
        db["blacklist"].count_documents({}),
        db["whitelist"].count_documents({}),
    )
    metrics = []
    try:
        with open(metrics_csv, encoding="utf-8-sig") as f:
            metrics = [{k: (v if k == "Phương pháp" else round(float(v), 3)) for k, v in row.items()}
                       for row in csv.DictReader(f)]
    except OSError:
        pass
    return {"total": total, "phishing": phishing, "suspicious": suspicious, "qr": qr, "email": email,
            "blacklist": black, "whitelist": white, "brands": len(BRANDS), "metrics": metrics}
