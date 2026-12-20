import brandData from "./brands.json";
import { API_BASE, API_TIMEOUT_MS, CHAT_TIMEOUT_MS, EMAIL_TIMEOUT_MS } from "./config";
import type { AccountCheck, AnalysisResult, ChatAnswer, ChatTurn, EmailInfo, PageInfo, ReportInfo } from "./types";

const IPV4 = /^\d{1,3}(\.\d{1,3}){3}$/;

/** Thiết bị trong mạng nội bộ (modem 192.168.1.1, NAS...). Giữ giống is_lan_host ở backend:
 *  127.0.0.1 không tính để trang demo chạy ở máy vẫn được chấm. */
export function isLanHost(hostname: string): boolean {
  const host = hostname.toLowerCase().replace(/\.$/, "");
  if ([".local", ".lan", ".home", ".home.arpa", ".internal"].some((s) => host.endsWith(s))) return true;
  if (!IPV4.test(host)) return false;
  const [a, b] = host.split(".").map(Number);
  return a === 10 || (a === 172 && b >= 16 && b <= 31) || (a === 192 && b === 168) || (a === 169 && b === 254);
}

// Danh sách thương hiệu sinh từ backend/app/heuristics.py (python -m scripts.export_brands): một nguồn duy nhất.
// SUSPICIOUS_TLDS / LURE_WORDS bên dưới vẫn giữ đồng bộ tay với heuristics.py.
const BRANDS: Record<string, string[]> = brandData.brands;
const USER_CONTENT: string[] = brandData.userContent;
const BRAND_SUFFIXES: string[] = brandData.brandSuffixes;

const SUSPICIOUS_TLDS = new Set([
  "top", "xyz", "click", "icu", "buzz", "cyou", "rest", "monster", "sbs", "cfd",
  "quest", "tk", "ml", "ga", "cf", "gq", "zip", "mov",
]);

const LURE_WORDS = [
  "login", "signin", "verify", "secure", "security", "account", "update",
  "confirm", "recover", "unlock", "xacminh", "xacthuc", "dangnhap", "baomat",
  "khoataikhoan", "nhanqua", "trungthuong", "hoantien",
];

const LEET: Record<string, string> = { "0": "o", "1": "l", "3": "e", "4": "a", "5": "s", "7": "t" };

/** Tách tên miền theo '.' và '-', đổi chữ số giả chữ cái về chữ (faceb00k -> facebook). */
function tokens(host: string): string[] {
  return host
    .split(/[.-]/)
    .filter(Boolean)
    .map((t) => t.replace(/^www(?=.)/, "")) // wwwroblox.com.pl: "www" dính liền tên thương hiệu
    .map((t) => t.replace(/[013457]/g, (c) => LEET[c]));
}

/** Tên miền chính chủ ĐÁNG TIN: thuộc một thương hiệu và không phải nơi người dùng tự đăng nội dung
 * (sites.google.com, github.io, *.amazonaws.com... kẻ gian dựng trang lừa đảo ở đó được). */
export function isTrustedHost(host: string): boolean {
  return Object.values(BRANDS).some((domains) => isOfficial(host, domains)) && !isOfficial(host, USER_CONTENT);
}

/** Mọi tên miền chính chủ của (các) thương hiệu sở hữu `host` (vd accounts.google.com → google.com, youtube.com, gmail.com...). */
export function officialGroup(host: string): string[] {
  if (!isTrustedHost(host)) return [];
  const group = new Set<string>();
  for (const domains of Object.values(BRANDS)) {
    if (isOfficial(host, domains)) domains.forEach((d) => group.add(d));
  }
  return [...group];
}

export function hostInGroup(host: string, group: string[]): boolean {
  return isOfficial(host, group);
}

/** Cụm tên miền "chứa" thương hiệu: 'paypalhelp', 'appleid', 'zalopay' có; 'pineapple', 'zalora', 'applebees' không. */
function brandInToken(token: string, brand: string): boolean {
  if (!token.startsWith(brand)) return false;
  const rest = token.slice(brand.length);
  return brand.length >= brandData.shortBrand || !rest || /^\d+$/.test(rest) || BRAND_SUFFIXES.some((x) => rest.startsWith(x));
}

/** Từ khóa cờ bạc có trong đoạn chữ (so sau khi bỏ dấu). Chạy tại máy, không gửi đoạn chữ đi đâu. */
export function gamblingWords(text: string): string[] {
  const plain = text.toLowerCase().replace(/đ/g, "d").normalize("NFD").replace(/[\u0300-\u036f]/g, "").replace(/\s+/g, " ");
  return brandData.gamblingWords.filter((w) => new RegExp(`\\b${w}\\b`).test(plain));
}

/** dichvucong.gov-vn.cc, bocongan-gov.com (giống fake_gov trong heuristics.py). */
function fakeGov(host: string): boolean {
  if (/(^|\.)gov(\.[a-z]{2})?$/.test(host) || isOfficial(host, brandData.govOfficial)) return false;
  const parts = host.split(/[.-]/);
  return parts.includes("gov") || parts.some((p) => brandData.govNames.some((n) => p.startsWith(n)));
}

const GAMBLING_HOST = new RegExp(brandData.gamblingHost);
function gamblingHost(host: string): string | undefined {
  if (isOfficial(host, brandData.notGambling)) return undefined;
  return host.split(".").slice(0, -1).join(".").split(/[.-]/).find((t) => GAMBLING_HOST.test(t));
}

/** Một link ra ngoài có gắn ảnh/banner: tên máy của link, và chữ của ảnh (alt, title, tên file). */
export interface AdLink { host: string; text: string }

/** Tên nhà cái mà banner trên trang quảng cáo (uk88, yo88...). Không cộng điểm: chỉ để nhắc người dùng đừng bấm. */
export function gamblingAds(links: AdLink[]): string[] {
  const found = new Set<string>();
  for (const { host, text } of links) {
    const byHost = gamblingHost(host);
    if (byHost) found.add(byHost);
    // Link đi vòng (bit.ly...) thì nhìn chữ của ảnh. Tên phải có số hoặc đủ dài: "stake", "debet" cũng là từ thường.
    const byText = text.toLowerCase().split(/[^a-z0-9]+/)
      .find((t) => t.length >= 4 && t.length <= 20 && (/\d/.test(t) || t.length >= 6) && GAMBLING_HOST.test(t));
    if (byText) found.add(byText);
  }
  return [...found];
}

function isOfficial(host: string, domains: string[]): boolean {
  return domains.some((d) => host === d || host.endsWith("." + d));
}

// Giữ đồng bộ với lookalike_brand trong backend/app/heuristics.py.
const HOMOGLYPHS: [string, string][] = [["rn", "m"], ["vv", "w"]];

// Từ thông dụng / thương hiệu thật chỉ cách tên thương hiệu 1 ký tự (cloud ~ icloud, finance ~ binance,
// vpbank ~ tpbank). Giữ giống LOOKALIKE_WORDS trong backend/app/heuristics.py.
const LOOKALIKE_WORDS = new Set(["cloud", "finance", "vpbank", "otpbank", "arena", "tpbank"]);

function editDistance(a: string, b: string, limit: number): number {
  if (Math.abs(a.length - b.length) > limit) return limit + 1;
  let prev = Array.from({ length: b.length + 1 }, (_, j) => j);
  for (let i = 1; i <= a.length; i++) {
    const cur = [i];
    for (let j = 1; j <= b.length; j++) {
      cur.push(Math.min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (a[i - 1] === b[j - 1] ? 0 : 1)));
    }
    if (Math.min(...cur) > limit) return limit + 1;
    prev = cur;
  }
  return prev[b.length];
}

/** Thương hiệu mà tên miền "na ná" (vietcornbank, netfllx...). */
function lookalikeBrand(host: string, parts: string[]): string | undefined {
  for (const [b, official] of Object.entries(BRANDS)) {
    if (b.length < 6 || isOfficial(host, official)) continue;
    const limit = b.length >= 9 ? 2 : 1;
    for (const t of parts) {
      const fixed = HOMOGLYPHS.reduce((s, [fake, real]) => s.split(fake).join(real), t);
      if (fixed !== t && fixed.startsWith(b)) return b;
      // Tên ngân hàng ngắn chỉ khác phần đầu là ngân hàng khác (LPBank, ABBANK), không phải nhái TPBank.
      if (b.length <= 6 && b.endsWith("bank") && t.endsWith("bank")) continue;
      if (t !== b && !LOOKALIKE_WORDS.has(t) && editDistance(t, b, limit) <= limit) return b;
    }
  }
  return undefined;
}

/**
 * Bộ luật heuristic chạy cục bộ tại Extension, dùng khi backend lỗi hoặc offline.
 */
export async function analyzeLocal(info: Pick<PageInfo, "url" | "hostname" | "protocol" | "hasPasswordField">): Promise<AnalysisResult> {
  const reasons: string[] = [];
  let score = 0;
  if (isLanHost(info.hostname)) {
    return { verdict: "safe", score: 0, reasons: ["Thiết bị trong mạng nội bộ — không xét lừa đảo."], source: "local" };
  }

  if (info.protocol !== "https:") {
    score += 0.2;
    reasons.push("Trang không dùng HTTPS.");
  }
  if (IPV4.test(info.hostname)) {
    score += 0.4;
    reasons.push("Địa chỉ trang là IP thay vì tên miền.");
  }
  // Chỉ tính '@' TRƯỚC tên miền (vietcombank.com.vn@evil.top); tiktok.com/@ten, ?email=a@b là bình thường.
  if (info.url.replace(/^[a-z]+:[/][/]/i, "").split(/[/?#\\]/)[0].includes("@")) {
    score += 0.3;
    reasons.push("Địa chỉ có ký tự '@' trước tên miền (che giấu tên miền thật).");
  }
  if (info.hostname.length > 40 || (info.hostname.match(/-/g) ?? []).length >= 3) {
    score += 0.2;
    reasons.push("Tên miền quá dài hoặc có nhiều dấu gạch ngang.");
  }
  if (info.hostname.includes("xn--")) {
    score += 0.3;
    reasons.push("Tên miền dùng punycode (có thể giả mạo ký tự).");
  }
  if (info.hasPasswordField && info.protocol !== "https:") {
    score += 0.4;
    reasons.push("Có ô nhập mật khẩu trên kết nối không an toàn.");
  }

  const host = info.hostname.toLowerCase().replace(/\.$/, "");
  if (!IPV4.test(host)) {
    const parts = tokens(host);
    // Chỉ khớp khi thương hiệu đứng đầu một cụm: "pineapple" không bị coi là "apple".
    const brand = Object.keys(BRANDS).find(
      (b) => parts.some((t) => brandInToken(t, b)) && !isOfficial(host, BRANDS[b]),
    );
    const lookalike = brand ? undefined : lookalikeBrand(host, parts);
    if (brand) {
      score += 0.4;
      reasons.push(`Tên miền chứa tên thương hiệu '${brand}' nhưng không phải tên miền chính thức.`);
    } else if (lookalike) {
      score += 0.4;
      reasons.push(`Tên miền na ná thương hiệu '${lookalike}' (dùng ký tự gần giống để đánh lừa).`);
    }
    if (fakeGov(host)) {
      score += 0.4;
      reasons.push("Tên miền giả dạng cơ quan nhà nước (trang thật có đuôi .gov.vn).");
    }
    if (SUSPICIOUS_TLDS.has(host.split(".").pop() ?? "")) {
      score += 0.2;
      reasons.push("Đuôi tên miền thường bị dùng cho trang lừa đảo.");
    }
    if (!isTrustedHost(host) && parts.some((t) => LURE_WORDS.some((w) => t.includes(w)))) {
      score += 0.2;
      reasons.push("Tên miền chứa từ ngữ dụ đăng nhập/xác minh.");
    }
    const bookie = gamblingHost(host);
    if (bookie) {
      score += 0.35;
      reasons.push(`${brandData.gamblingReason}: tên miền '${bookie}'.`);
    }
  }

  score = Math.min(1, Number(score.toFixed(2)));
  const verdict = score >= 0.6 ? "phishing" : score >= 0.3 ? "suspicious" : "safe";
  return { verdict, score, reasons, source: "local" };
}

/**
 * Hàm phân tích chính: Gọi Backend FastAPI để kiểm tra Whitelist/Blacklist/Cache/Heuristic.
 * Nếu Backend lỗi hoặc quá API_TIMEOUT_MS, tự động lùi về analyzeLocal.
 */
export async function analyze(info: PageInfo): Promise<AnalysisResult> {
  // Địa chỉ mạng nội bộ: chấm tại chỗ, không gửi lên máy chủ.
  if (isLanHost(info.hostname)) return analyzeLocal(info);
  try {
    const res = await fetch(`${API_BASE}/analyze`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(info),
      signal: AbortSignal.timeout(API_TIMEOUT_MS),
    });

    if (!res.ok) {
      throw new Error(String(res.status));
    }

    return (await res.json()) as AnalysisResult;
  } catch {
    return analyzeLocal(info);
  }
}
async function postJson<T>(path: string, body: unknown, timeoutMs = API_TIMEOUT_MS): Promise<T> {
  const res = await fetch(`${API_BASE}${path}`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
    signal: AbortSignal.timeout(timeoutMs),
  });
  if (!res.ok) throw new Error(String(res.status));
  return (await res.json()) as T;
}

/** Không gọi được máy chủ: chấm các link trong thư bằng bộ luật trên máy, lấy link xấu nhất. Không link nào đáng
 *  ngờ thì trả null (thử lại sau) chứ không báo an toàn, vì chưa đọc được nội dung thư. */
export async function analyzeEmailLocal(email: EmailInfo): Promise<AnalysisResult | null> {
  let worst: { host: string; r: AnalysisResult } | null = null;
  for (const { href } of email.links) {
    let u: URL;
    try { u = new URL(href); } catch { continue; }
    if (isTrustedHost(u.hostname)) continue; // accounts.google.com/...?Email=a@b: luật trang web sẽ báo nhầm
    const r = await analyzeLocal({ url: u.href, hostname: u.hostname, protocol: u.protocol, hasPasswordField: false });
    if (r.verdict !== "safe" && (!worst || r.score > worst.r.score)) worst = { host: u.hostname, r };
  }
  if (!worst) return null;
  return {
    ...worst.r,
    reasons: [`Thư chứa link đáng ngờ: ${worst.host}.`, ...worst.r.reasons],
    checks: [{ status: "info", text: "Không kết nối được máy chủ: mới kiểm tra link, chưa đọc nội dung thư." }],
  };
}

/** Phân tích email/tin nhắn. Máy chủ lỗi thì chấm link tại máy; null: chưa kết luận được. */
export async function analyzeEmail(email: EmailInfo): Promise<AnalysisResult | null> {
  try {
    const { partial, ...body } = email;
    const r = await postJson<AnalysisResult>("/analyze-email", body, EMAIL_TIMEOUT_MS);
    // Bỏ "checks": máy chủ không biết là thiếu nội dung nên sẽ ghi "Không có link nào trong thư".
    return partial ? { ...r, partial, checks: undefined } : r;
  } catch {
    return analyzeEmailLocal(email);
  }
}

/** Phân tích một URL rời (vd lấy từ mã QR), không có thông tin trang. */
export async function analyzeUrl(raw: string, kind: "qr" | "manual"): Promise<AnalysisResult | null> {
  let u: URL;
  try {
    u = new URL(raw);
  } catch {
    return null;
  }
  return analyze({
    url: u.href, hostname: u.hostname, protocol: u.protocol, title: "",
    formCount: 0, hasPasswordField: false, linkCount: 0, externalLinkCount: 0,
    textSnippet: "", kind, collectedAt: Date.now(),
  });
}

/** Phân tích độ an toàn của trang. Chỉ gửi địa chỉ trang, số biểu mẫu và có ô mật khẩu hay không: máy chủ tự lấy kết quả của nó, không nhận kết quả
 *  do máy khách khai. Popup gọi thẳng hàm này, KHÔNG qua background: Chrome tắt service worker khi một fetch chờ quá 30 s. */
export async function explainPage(
  url: string, page: { hasPasswordField: boolean | null; formCount: number },
): Promise<ChatAnswer | "busy" | null> {
  try {
    return await postJson<ChatAnswer>("/chat", {
      messages: [{ role: "user", content: "Mình nên làm gì với trang này?" }],
      url, page,
    }, CHAT_TIMEOUT_MS);
  } catch (err) {
    return err instanceof Error && err.message === "429" ? "busy" : null;
  }
}

/** Hỏi AI về nội dung trang đang mở. `page.text` do pagetext.ts chọn sẵn phần liên quan tới câu hỏi. */
export async function askAboutPage(
  url: string, messages: ChatTurn[], page: { hasPasswordField: boolean; formCount: number; text: string },
): Promise<ChatAnswer | "busy" | null> {
  try {
    return await postJson<ChatAnswer>("/chat", { messages, url, page }, CHAT_TIMEOUT_MS);
  } catch (err) {
    return err instanceof Error && err.message === "429" ? "busy" : null;
  }
}

/** Tra số tài khoản (từ VietQR) trong danh sách bị tố cáo. Lỗi mạng thì null. */
export async function checkAccount(bank: string, account: string): Promise<AccountCheck | null> {
  try {
    return await postJson<AccountCheck>("/check-account", { bank, account });
  } catch {
    return null;
  }
}

export async function reportAccount(bank: string, account: string, note: string): Promise<boolean> {
  try {
    await postJson("/report-account", { bank, account, note });
    return true;
  } catch {
    return false;
  }
}

export async function sendReport(report: ReportInfo): Promise<boolean> {
  try {
    await postJson("/report", report);
    return true;
  } catch {
    return false;
  }
}
