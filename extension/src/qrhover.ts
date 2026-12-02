// Rê chuột lên một mã QR trên trang → hiện ngay mã đó dẫn tới đâu và có an toàn không.
// Ảnh được đọc ở background (tải lại ảnh bằng quyền của extension nên đọc được cả ảnh khác tên miền);
// ảnh không phải mã QR thì nhớ lại để lần sau không đọc nữa.
import { describeQrText, parseVietQr, qrUrl } from "./qrtext";
import type { AccountCheck, AnalysisResult, ExtMessage } from "./types";

const TIP_ID = "phishguard-qr-tip";
const MIN_SIZE = 40; // mã QR nhỏ hơn thế này thì điện thoại cũng khó quét
const HOVER_DELAY_MS = 350;
const LABEL = { safe: "An toàn", suspicious: "Đáng ngờ", phishing: "Lừa đảo" } as const;

interface QrInfo {
  text: string;
  url: string | null;
  result: Promise<AnalysisResult | null> | null;
  account: Promise<AccountCheck | null> | null; // mã VietQR: số tài khoản có bị tố cáo không
}

let enabled = true;
void chrome.storage.local.get("qrHover").then(({ qrHover }) => { enabled = qrHover !== false; });
chrome.storage.onChanged.addListener((changes, area) => {
  if (area === "local" && "qrHover" in changes) {
    enabled = changes.qrHover.newValue !== false;
    if (!enabled) hideTip();
  }
});

// ---------- Tìm ảnh đang nằm dưới con trỏ ----------
function bgUrl(el: Element): string | null {
  const m = /url\(["']?([^"')]+)["']?\)/.exec(getComputedStyle(el).backgroundImage);
  return m ? m[1] : null;
}

function bigEnough(el: Element): boolean {
  const r = el.getBoundingClientRect();
  return r.width >= MIN_SIZE && r.height >= MIN_SIZE;
}

/** Ảnh (img / canvas / svg / ảnh nền CSS) dưới con trỏ, kể cả khi bị một lớp trong suốt phủ lên. */
function imageAt(x: number, y: number): Element | null {
  for (const el of document.elementsFromPoint(x, y).slice(0, 8)) {
    if (el.id === TIP_ID) continue;
    const svg = el.closest("svg");
    const target = svg ?? el;
    if (target instanceof HTMLImageElement || target instanceof HTMLCanvasElement || target instanceof SVGSVGElement) {
      return bigEnough(target) ? target : null;
    }
    if (bgUrl(el) && bigEnough(el)) return el;
  }
  return null;
}

// ---------- Lấy điểm ảnh để gửi đi đọc ----------
const MAX_PIXELS = 4_000_000;

function canvasToDataUrl(c: HTMLCanvasElement): string | null {
  try {
    return c.toDataURL("image/png"); // lỗi nếu canvas có vẽ ảnh khác tên miền
  } catch {
    return null;
  }
}

function drawToDataUrl(img: HTMLImageElement): string | null {
  const w = img.naturalWidth, h = img.naturalHeight;
  if (!w || !h || w * h > MAX_PIXELS) return null;
  const c = document.createElement("canvas");
  c.width = w;
  c.height = h;
  c.getContext("2d")!.drawImage(img, 0, 0);
  return canvasToDataUrl(c);
}

/** SVG (vd mã QR do thư viện vẽ bằng SVG): service worker không vẽ được SVG nên đổi sang PNG ngay tại trang. */
async function svgToDataUrl(svg: SVGSVGElement): Promise<string | null> {
  const r = svg.getBoundingClientRect();
  const clone = svg.cloneNode(true) as SVGSVGElement;
  clone.setAttribute("xmlns", "http://www.w3.org/2000/svg");
  clone.setAttribute("width", String(Math.round(r.width)));
  clone.setAttribute("height", String(Math.round(r.height)));
  const img = new Image();
  img.src = `data:image/svg+xml;charset=utf-8,${encodeURIComponent(new XMLSerializer().serializeToString(clone))}`;
  try {
    await img.decode();
  } catch {
    return null;
  }
  const scale = Math.max(1, Math.ceil(480 / Math.max(r.width, r.height)));
  const c = document.createElement("canvas");
  c.width = Math.round(r.width * scale);
  c.height = Math.round(r.height * scale);
  const ctx = c.getContext("2d")!;
  ctx.fillStyle = "#fff";
  ctx.fillRect(0, 0, c.width, c.height);
  ctx.drawImage(img, 0, 0, c.width, c.height);
  return canvasToDataUrl(c);
}

type Source = { src?: string; dataUrl?: string };

async function imageSource(el: Element): Promise<Source | null> {
  if (el instanceof HTMLImageElement) {
    const src = el.currentSrc || el.src;
    if (!src) return null;
    // Ảnh cùng tên miền / blob: đọc thẳng; ảnh khác tên miền thì background tải lại theo link.
    const dataUrl = src.startsWith("data:") ? src : drawToDataUrl(el);
    if (dataUrl) return { dataUrl };
    return /^https?:/i.test(src) ? { src } : null;
  }
  if (el instanceof HTMLCanvasElement) {
    const dataUrl = canvasToDataUrl(el);
    return dataUrl ? { dataUrl } : null;
  }
  if (el instanceof SVGSVGElement) {
    const dataUrl = await svgToDataUrl(el);
    return dataUrl ? { dataUrl } : null;
  }
  const bg = bgUrl(el);
  if (!bg) return null;
  const src = new URL(bg, location.href).href;
  if (src.startsWith("data:")) return { dataUrl: src };
  return /^https?:/i.test(src) ? { src } : null;
}

// ---------- Đọc + chấm (có nhớ) ----------
// Ảnh nhớ theo link; canvas / SVG (không có link) nhớ theo chính phần tử đó.
const cache = new Map<string, Promise<QrInfo[]>>();
const elCache = new WeakMap<Element, Promise<QrInfo[]>>();

function cacheKey(el: Element): string | null {
  if (el instanceof HTMLImageElement) return (el.currentSrc || el.src).slice(0, 2000) || null;
  if (el instanceof HTMLCanvasElement || el instanceof SVGSVGElement) return null;
  return bgUrl(el)?.slice(0, 2000) ?? null;
}

function readQr(el: Element): Promise<QrInfo[]> {
  const key = cacheKey(el);
  const cached = key ? cache.get(key) : elCache.get(el);
  if (cached) return cached;
  const job = decodeAndCheck(el);
  if (key) {
    if (cache.size > 300) cache.clear();
    cache.set(key, job);
  } else {
    elCache.set(el, job);
  }
  return job;
}

async function decodeAndCheck(el: Element): Promise<QrInfo[]> {
  const source = await imageSource(el);
  if (!source) return [];
  const texts: string[] = await chrome.runtime
    .sendMessage({ type: "QR_DECODE", src: source.src, dataUrl: source.dataUrl } satisfies ExtMessage)
    .catch(() => []);
  return (texts ?? []).map((text) => {
    const url = qrUrl(text);
    const result = url
      ? (chrome.runtime.sendMessage({ type: "ANALYZE_URL", url, kind: "qr" } satisfies ExtMessage) as Promise<AnalysisResult | null>)
        .catch(() => null)
      : null;
    const vq = url ? null : parseVietQr(text);
    const account = vq?.bank && vq.account
      ? (chrome.runtime.sendMessage({ type: "CHECK_ACCOUNT", bank: vq.bank, account: vq.account } satisfies ExtMessage) as Promise<AccountCheck | null>)
        .catch(() => null)
      : null;
    return { text, url, result, account };
  });
}

// ---------- Tooltip ----------
let current: Element | null = null;
let timer: number | undefined;

function hideTip(): void {
  document.getElementById(TIP_ID)?.remove();
}

const STYLE = `
  .tip { position: fixed; z-index: 2147483647; width: 320px; box-sizing: border-box; padding: 10px 12px;
         background: #fff; color: #1b2333; border: 1px solid #d5dbe7; border-left: 6px solid #757575; border-radius: 10px;
         font: 13px/1.45 system-ui, sans-serif; box-shadow: 0 6px 22px rgba(0,0,0,.22); pointer-events: none; }
  .tip.safe { border-left-color: #2e7d32; } .tip.suspicious { border-left-color: #ef6c00; } .tip.phishing { border-left-color: #c62828; }
  .head { font-weight: 700; margin-bottom: 4px; }
  .item + .item { border-top: 1px solid #eef1f6; margin-top: 6px; padding-top: 6px; }
  .chip { display: inline-block; padding: 0 8px; border-radius: 10px; color: #fff; background: #757575; font-size: 12px; font-weight: 600; }
  .chip.safe { background: #2e7d32; } .chip.suspicious { background: #ef6c00; } .chip.phishing { background: #c62828; }
  .host { font-family: ui-monospace, Consolas, monospace; word-break: break-all; font-weight: 600; }
  .full { color: #5b6478; font-size: 12px; word-break: break-all; }
  ul { margin: 4px 0 0 16px; padding: 0; }
  .warn { margin-top: 6px; font-weight: 700; color: #c62828; }
`;

const RANK = { phishing: 3, suspicious: 2, safe: 0 } as const;

function place(tip: HTMLElement, el: Element): void {
  const r = el.getBoundingClientRect();
  const w = 320, h = tip.offsetHeight || 120;
  let left = r.right + 10;
  let top = r.top;
  if (left + w > innerWidth - 8) left = r.left - w - 10; // không đủ chỗ bên phải → sang trái
  if (left < 8) { // không đủ chỗ hai bên → đặt dưới hoặc trên ảnh
    left = Math.max(8, Math.min(r.left, innerWidth - w - 8));
    top = r.bottom + 8 + h < innerHeight ? r.bottom + 8 : r.top - h - 8;
  }
  tip.style.left = `${left}px`;
  tip.style.top = `${Math.max(8, Math.min(top, innerHeight - h - 8))}px`;
}

async function showTip(el: Element): Promise<void> {
  const codes = await readQr(el);
  if (current !== el || !codes.length) return;

  hideTip();
  const host = document.createElement("div");
  host.id = TIP_ID;
  const root = host.attachShadow({ mode: "open" });
  const style = document.createElement("style");
  style.textContent = STYLE;
  const tip = document.createElement("div");
  tip.className = "tip";
  const head = document.createElement("div");
  head.className = "head";
  head.textContent = codes.length > 1 ? `🛡️ PhishGuard · ${codes.length} mã QR trong ảnh này` : "🛡️ PhishGuard · Mã QR";
  tip.append(head);
  root.append(style, tip);
  document.documentElement.append(host);

  let worst = -1;
  const settle = () => place(tip, el);
  await Promise.all(codes.map(async (c) => {
    const item = document.createElement("div");
    item.className = "item";
    tip.append(item);
    if (!c.url) {
      const chip = document.createElement("span");
      chip.className = "chip";
      chip.textContent = "Không phải link web";
      const note = document.createElement("div");
      note.textContent = describeQrText(c.text);
      const full = document.createElement("div");
      full.className = "full";
      full.textContent = c.text.length > 120 ? `${c.text.slice(0, 120)}…` : c.text;
      item.append(chip, note, full);
      settle();
      if (!c.account) return;
      chip.textContent = "Đang tra số tài khoản…";
      const a = await c.account;
      if (!a || a.verdict === "unknown") {
        chip.textContent = a ? "Chuyển khoản · STK chưa bị báo" : "Chuyển khoản";
        settle();
        return;
      }
      chip.className = `chip ${a.verdict}`;
      chip.textContent = `${LABEL[a.verdict]} · STK bị tố cáo`;
      const list = document.createElement("ul");
      for (const reason of a.reasons) {
        const li = document.createElement("li");
        li.textContent = reason;
        list.append(li);
      }
      const warn = document.createElement("div");
      warn.className = "warn";
      warn.textContent = "⚠ Đừng chuyển tiền vào tài khoản này.";
      item.append(list, warn);
      if (RANK[a.verdict] > worst) {
        worst = RANK[a.verdict];
        tip.className = `tip ${a.verdict}`;
      }
      settle();
      return;
    }
    const chip = document.createElement("span");
    chip.className = "chip";
    chip.textContent = "Đang kiểm tra…";
    const hostEl = document.createElement("div");
    hostEl.className = "host";
    let hostname = c.url;
    try { hostname = new URL(c.url).hostname; } catch { /* giữ nguyên */ }
    hostEl.textContent = hostname;
    const full = document.createElement("div");
    full.className = "full";
    full.textContent = c.url.length > 140 ? `${c.url.slice(0, 140)}…` : c.url;
    item.append(chip, hostEl, full);
    settle();

    const r = await c.result;
    if (!r) {
      chip.textContent = "Không kiểm tra được";
      settle();
      return;
    }
    chip.className = `chip ${r.verdict}`;
    chip.textContent = `${LABEL[r.verdict]} · điểm ${r.score}`;
    if (r.verdict !== "safe") {
      const list = document.createElement("ul");
      for (const reason of r.reasons.slice(0, 3)) {
        const li = document.createElement("li");
        li.textContent = reason;
        list.append(li);
      }
      item.append(list);
      if (r.verdict === "phishing") {
        const warn = document.createElement("div");
        warn.className = "warn";
        warn.textContent = "⚠ Đừng quét mã này bằng điện thoại.";
        item.append(warn);
      }
    }
    if (RANK[r.verdict] > worst) {
      worst = RANK[r.verdict];
      tip.className = `tip ${r.verdict}`;
    }
    settle();
  }));
}

// mousemove (không phải mouseover): con trỏ đi qua nhiều ảnh nằm dưới cùng một lớp phủ trong suốt
// thì mouseover không báo, nên tự hỏi "dưới con trỏ là gì" (giới hạn ~8 lần/giây).
// Luôn xét vị trí cuối cùng (con trỏ dừng lại ngay sau một cú di nhanh vẫn được tính).
let lastCheck = 0;
let pending: number | undefined;
let lastX = 0, lastY = 0;
document.addEventListener("mousemove", (e) => {
  if (!enabled) return;
  lastX = e.clientX;
  lastY = e.clientY;
  if (pending !== undefined) return;
  const wait = Math.max(0, 120 - (Date.now() - lastCheck));
  pending = window.setTimeout(() => {
    pending = undefined;
    lastCheck = Date.now();
    checkPointer(lastX, lastY);
  }, wait);
}, { passive: true });

function checkPointer(x: number, y: number): void {
  const el = imageAt(x, y);
  if (el === current) return;
  current = el;
  clearTimeout(timer);
  hideTip();
  if (el) timer = window.setTimeout(() => void showTip(el), HOVER_DELAY_MS);
}
document.addEventListener("mouseleave", () => {
  current = null;
  clearTimeout(timer);
  hideTip();
});
document.addEventListener("scroll", () => {
  current = null;
  hideTip();
}, { passive: true, capture: true });
