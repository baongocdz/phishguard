// Cảnh báo dùng lại mật khẩu (phần chạy ở background), ý tưởng giống Password Alert của Google:
// đăng nhập ở trang chính chủ → nhớ MÃ BĂM của mật khẩu (PBKDF2 + muối riêng của máy) trên máy;
// gõ đúng mật khẩu đó ở trang khác → cảnh báo. Không lưu mật khẩu, không gửi đi đâu.
// Bắt được cả trang lừa đảo mới tinh mà bộ luật / học máy / danh sách chưa biết.
import { hostInGroup, officialGroup } from "./analyzer";

export interface PwEntry {
  label: string; // tên hiển thị, vd "google.com"
  group: string[]; // gõ mật khẩu ở các tên miền này thì bình thường
  hash: string;
  len: number;
  at: number;
}

const MIN_LEN = 6;
const MAX_ENTRIES = 20;
const PER_SITE = 2; // nhớ 2 mật khẩu gần nhất mỗi trang: lỡ đăng nhập sai một lần thì không mất mật khẩu đúng

// Nền tảng cho ai cũng tạo web: mỗi tên con là một trang của một người khác nhau, không được gộp cả nền tảng làm một.
const PLATFORMS = new Set([
  "pages.dev", "workers.dev", "herokuapp.com", "github.io", "gitlab.io", "netlify.app", "vercel.app", "web.app", "firebaseapp.com",
  "onrender.com", "blogspot.com", "wordpress.com", "weebly.com", "wixsite.com", "glitch.me", "surge.sh", "azurewebsites.net",
  "cloudfront.net", "ngrok-free.app", "trycloudflare.com", "replit.app", "fly.dev", "000webhostapp.com", "godaddysites.com",
]);
const ITERATIONS = 100_000;

/** Tên miền gốc: login.vietcombank.com.vn → vietcombank.com.vn; a.pages.dev giữ nguyên; địa chỉ IP / localhost giữ nguyên. */
export function baseDomain(host: string): string {
  if (/^[\d.]+$/.test(host) || host.includes(":") || !host.includes(".")) return host;
  const parts = host.split(".");
  const n = /^(com|net|org|gov|edu|co|ac|info|biz|name|pro|int|health|or|ne|go)\.[a-z]{2}$/.test(parts.slice(-2).join("."))
    || /^((id|io|ai)\.vn|(my|web)\.id)$/.test(parts.slice(-2).join(".")) // a.id.vn và b.id.vn là của hai người khác nhau
    || PLATFORMS.has(parts.slice(-2).join(".")) ? 3 : 2;
  return parts.slice(-n).join(".");
}

const b64 = (buf: ArrayBuffer | Uint8Array) => btoa(String.fromCharCode(...new Uint8Array(buf)));

async function salt(): Promise<Uint8Array<ArrayBuffer>> {
  const { pwSalt } = await chrome.storage.local.get("pwSalt");
  if (typeof pwSalt === "string") return Uint8Array.from(atob(pwSalt), (c) => c.charCodeAt(0));
  const fresh = crypto.getRandomValues(new Uint8Array(16));
  await chrome.storage.local.set({ pwSalt: b64(fresh) });
  return fresh;
}

async function hashPassword(password: string): Promise<string> {
  const key = await crypto.subtle.importKey("raw", new TextEncoder().encode(password), "PBKDF2", false, ["deriveBits"]);
  const bits = await crypto.subtle.deriveBits({ name: "PBKDF2", hash: "SHA-256", salt: await salt(), iterations: ITERATIONS }, key, 256);
  return b64(bits);
}

async function load(): Promise<{ on: boolean; entries: PwEntry[]; sites: string[]; allow: string[] }> {
  const d = await chrome.storage.local.get(["pwGuard", "pwEntries", "pwSites", "pwAllow"]);
  return {
    on: d.pwGuard !== false,
    entries: Array.isArray(d.pwEntries) ? d.pwEntries : [],
    sites: Array.isArray(d.pwSites) ? d.pwSites : [],
    allow: Array.isArray(d.pwAllow) ? d.pwAllow : [],
  };
}

/** Các độ dài mật khẩu đang được bảo vệ: content script chỉ hỏi background khi độ dài khớp (đỡ tính băm mỗi phím). */
async function saveEntries(entries: PwEntry[]): Promise<void> {
  await chrome.storage.local.set({ pwEntries: entries, pwLens: [...new Set(entries.map((e) => e.len))] });
}

/** Trang này có được bảo vệ mật khẩu không: trang chính chủ của thương hiệu, hoặc trang người dùng tự thêm. */
export function protectedGroup(host: string, sites: string[]): { label: string; group: string[] } | null {
  const official = officialGroup(host);
  if (official.length) return { label: baseDomain(host), group: official };
  const site = sites.find((s) => !PLATFORMS.has(s) && hostInGroup(host, [s])); // bản cũ từng lưu cả "pages.dev"
  return site ? { label: site, group: [site] } : null;
}

/** Vừa đăng nhập ở `host`: nếu là trang được bảo vệ thì nhớ mã băm mật khẩu. */
export async function savePassword(host: string, password: string): Promise<boolean> {
  const { on, entries, sites } = await load();
  if (!on || password.length < MIN_LEN) return false;
  const target = protectedGroup(host, sites);
  if (!target) return false;
  const hash = await hashPassword(password);
  const older = entries.filter((e) => e.label === target.label && e.hash !== hash).slice(0, PER_SITE - 1);
  const rest = entries.filter((e) => e.label !== target.label);
  await saveEntries([{ ...target, hash, len: password.length, at: Date.now() }, ...older, ...rest].slice(0, MAX_ENTRIES));
  return true;
}

/** Gõ mật khẩu ở `host`: trùng mật khẩu của trang được bảo vệ nào khác không? Trả về tên trang đó. */
export async function checkPassword(host: string, password: string): Promise<string | null> {
  const { on, entries, sites, allow } = await load();
  if (!on || password.length < MIN_LEN || allow.includes(baseDomain(host))) return null;
  // Trang chính chủ khác (dùng chung mật khẩu cho Facebook và Google) không phải trang giả: không báo động.
  if (protectedGroup(host, sites)) return null;
  const candidates = entries.filter((e) => e.len === password.length && !hostInGroup(host, e.group));
  if (!candidates.length) return null;
  const hash = await hashPassword(password);
  return candidates.find((e) => e.hash === hash)?.label ?? null;
}

/** Người dùng bảo "đây là trang của tôi": không cảnh báo ở tên miền này nữa. */
export async function allowHost(host: string): Promise<void> {
  const { allow } = await load();
  const base = baseDomain(host);
  if (!allow.includes(base)) await chrome.storage.local.set({ pwAllow: [...allow, base] });
}
