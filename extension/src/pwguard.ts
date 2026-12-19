// Cảnh báo dùng lại mật khẩu (phần chạy trong trang). Xem pwguard-bg.ts.
// - Trang được bảo vệ (chính chủ / người dùng tự thêm): lúc bấm đăng nhập, gửi mật khẩu cho background để nhớ MÃ BĂM.
// - Trang khác: gõ mật khẩu có độ dài trùng một mật khẩu đã nhớ → hỏi background (so mã băm) → trùng thì
//   xóa ô mật khẩu, chặn gửi form, phủ cảnh báo đỏ.
// Mật khẩu chỉ đi từ trang tới background của extension (trong trình duyệt), không gửi lên máy chủ.
import { protectedGroup } from "./pwguard-bg";
import type { ExtMessage } from "./types";

const OVERLAY_ID = "phishguard-pw-alert";
let on = true;
let lens = new Set<number>();
let sites: string[] = [];
let blocked = false; // đã cảnh báo: chặn gửi form cho tới khi người dùng bảo "đây là trang của tôi"

async function refresh(): Promise<void> {
  const d = await chrome.storage.local.get(["pwGuard", "pwLens", "pwSites"]);
  on = d.pwGuard !== false;
  lens = new Set(Array.isArray(d.pwLens) ? d.pwLens : []);
  sites = Array.isArray(d.pwSites) ? d.pwSites : [];
}
void refresh();
chrome.storage.onChanged.addListener((c, area) => {
  if (area === "local" && ("pwGuard" in c || "pwLens" in c || "pwSites" in c)) void refresh();
});

/** Gửi tin cho background. Sau khi tải lại tiện ích, mã cũ còn sót trong tab mất `chrome.runtime`: im lặng bỏ qua. */
async function send<T>(msg: ExtMessage): Promise<T | null> {
  if (!chrome.runtime?.id) return null;
  try {
    return (await chrome.runtime.sendMessage(msg)) as T;
  } catch {
    return null;
  }
}

// Bấm "Hiện mật khẩu" (con mắt) thì trang đổi ô từ type=password sang type=text: vẫn phải coi là ô mật khẩu.
const wasPassword = new WeakSet<HTMLInputElement>();
new MutationObserver((records) => {
  for (const r of records) {
    if (r.oldValue === "password" && r.target instanceof HTMLInputElement) wasPassword.add(r.target);
  }
}).observe(document, { subtree: true, attributes: true, attributeFilter: ["type"], attributeOldValue: true });
// Trang dựng lại ô mới khi bấm con mắt, hoặc ô hiện sẵn từ đầu: nhận theo tên ô.
const PW_NAME = /pass|pwd|mat_?khau|matkhau|mật khẩu/i;

/** Ô mật khẩu. Trang lừa đảo hay dùng ô chữ thường + CSS che chữ để trình quản lý mật khẩu không nhận ra. */
function isSecretField(el: unknown): el is HTMLInputElement {
  if (!(el instanceof HTMLInputElement)) return false;
  if (el.type === "password") return true;
  if (el.type !== "text") return false;
  if (wasPassword.has(el)) return true;
  if (PW_NAME.test([el.name, el.id, el.autocomplete, el.getAttribute("aria-label"), el.placeholder].join(" "))) return true;
  const mask = getComputedStyle(el).getPropertyValue("-webkit-text-security");
  return !!mask && mask !== "none";
}

// ---------- Trang được bảo vệ: nhớ mật khẩu lúc đăng nhập ----------
let lastSaved = "";
function captureLogin(root: ParentNode): void {
  if (!on || !protectedGroup(location.hostname, sites)) return;
  for (const el of Array.from(root.querySelectorAll("input"))) {
    if (!isSecretField(el) || el.value.length < 6 || el.value === lastSaved) continue;
    lastSaved = el.value;
    void send({ type: "PW_SAVE", password: el.value });
  }
}

document.addEventListener("submit", (e) => {
  if (blocked) {
    e.preventDefault();
    e.stopImmediatePropagation();
    return;
  }
  captureLogin(e.target instanceof HTMLFormElement ? e.target : document);
}, true);
document.addEventListener("keydown", (e) => {
  if (e.key !== "Enter" || !isSecretField(e.target)) return;
  if (blocked) {
    e.preventDefault();
    e.stopImmediatePropagation();
    return;
  }
  captureLogin(document);
}, true);
// Nhiều trang đăng nhập (Google, ngân hàng) không dùng <form>: bấm nút "Tiếp theo" / "Đăng nhập".
// Nút đăng nhập ghi đủ kiểu ("Vào học ngay", "Bắt đầu", chỉ một mũi tên...) nên mọi nút đều tính, TRỪ nút
// "Hiện/Ẩn mật khẩu", "Quên mật khẩu": bấm chúng lúc đang gõ dở thì không được nhớ mật khẩu gõ dở.
const NOT_LOGIN = /hiện|ẩn|show|hide|quên|forgot/i;
function isLoginClick(btn: Element): boolean {
  const text = [btn.textContent, btn.getAttribute("aria-label"), btn.getAttribute("title"),
    btn instanceof HTMLInputElement ? btn.value : ""].join(" ").trim();
  if (NOT_LOGIN.test(text)) return false;
  // Nút chỉ có biểu tượng (con mắt) nằm cùng khung với ô mật khẩu: nút hiện/ẩn mật khẩu.
  if (!text && Array.from(btn.parentElement?.querySelectorAll("input") ?? []).some(isSecretField)) return false;
  return true;
}
document.addEventListener("click", (e) => {
  const btn = (e.target as Element | null)?.closest?.("button, input[type=submit], input[type=button], [role=button], a");
  if (btn && isLoginClick(btn)) captureLogin(document);
}, true);

// ---------- Trang khác: gõ đúng mật khẩu đã nhớ → cảnh báo ----------
const timers = new WeakMap<HTMLInputElement, number>();
document.addEventListener("input", (e) => {
  const el = e.target;
  if (!on || !lens.size || !isSecretField(el) || !lens.has(el.value.length)) return;
  clearTimeout(timers.get(el));
  timers.set(el, window.setTimeout(async () => {
    const value = el.value;
    if (!lens.has(value.length)) return;
    const label = await send<string>({ type: "PW_CHECK", password: value });
    if (!label) return;
    blocked = true;
    el.value = "";
    el.dispatchEvent(new Event("input", { bubbles: true }));
    el.blur();
    showAlert(label);
  }, 150));
}, true);

function showAlert(label: string): void {
  document.getElementById(OVERLAY_ID)?.remove();
  const host = document.createElement("div");
  host.id = OVERLAY_ID;
  const root = host.attachShadow({ mode: "open" });
  const style = document.createElement("style");
  style.textContent = `
    .bg { position: fixed; inset: 0; z-index: 2147483647; background: rgba(120,0,0,.88); display: grid; place-items: center;
          font: 15px/1.5 system-ui, sans-serif; color: #1b2333; }
    .card { background: #fff; max-width: 520px; margin: 16px; padding: 22px 24px; border-radius: 14px; border-top: 8px solid #c62828;
            box-shadow: 0 10px 40px rgba(0,0,0,.4); }
    h2 { margin: 0 0 10px; color: #c62828; font-size: 20px; }
    .host { font-family: ui-monospace, Consolas, monospace; font-weight: 700; word-break: break-all; }
    ol { margin: 8px 0 14px 20px; padding: 0; }
    .btns { display: flex; flex-wrap: wrap; gap: 8px; }
    button { font: inherit; padding: 8px 14px; border-radius: 8px; cursor: pointer; border: 1px solid #cfd6e4; background: #fff; }
    button.main { background: #c62828; border-color: #c62828; color: #fff; font-weight: 700; }
    button.link { border: none; background: none; color: #5b6478; text-decoration: underline; padding: 8px 4px; }
  `;
  const bg = document.createElement("div");
  bg.className = "bg";
  const card = document.createElement("div");
  card.className = "card";
  const title = document.createElement("h2");
  title.textContent = "⚠ Bạn vừa gõ mật khẩu ở trang lạ!";
  const p1 = document.createElement("p");
  const here = document.createElement("span");
  here.className = "host";
  here.textContent = location.hostname;
  const owner = document.createElement("span");
  owner.className = "host";
  owner.textContent = label;
  p1.append("Mật khẩu bạn vừa gõ là mật khẩu tài khoản ", owner, ", nhưng trang này là ", here,
    " — không phải trang của ", label, ". Trang giả mạo thường làm giống hệt trang thật để lấy mật khẩu.");
  const steps = document.createElement("ol");
  for (const s of [
    "PhishGuard đã xóa ô mật khẩu và chặn gửi form, nhưng trang có thể đã đọc được những gì bạn gõ.",
    `Hãy đổi mật khẩu ${label} ngay (vào thẳng trang thật, đừng bấm link trong trang này).`,
    "Nếu bạn dùng mật khẩu này ở nơi khác, đổi luôn ở đó và bật xác thực 2 bước.",
  ]) {
    const li = document.createElement("li");
    li.textContent = s;
    steps.append(li);
  }
  const btns = document.createElement("div");
  btns.className = "btns";
  const leave = document.createElement("button");
  leave.className = "main";
  leave.textContent = "Rời khỏi trang này";
  leave.addEventListener("click", () => void send({ type: "PW_LEAVE" }));
  const report = document.createElement("button");
  report.textContent = "🚩 Báo trang lừa đảo";
  report.addEventListener("click", async () => {
    report.disabled = true;
    const ok = await send({
      type: "REPORT",
      payload: { url: location.href, hostname: location.hostname, kind: "phishing", note: `password-alert:${label}` },
    });
    report.textContent = ok ? "Đã gửi, cảm ơn bạn!" : "Gửi thất bại";
  });
  const mine = document.createElement("button");
  mine.className = "link";
  mine.textContent = "Đây là trang của tôi, đừng cảnh báo ở trang này nữa";
  mine.addEventListener("click", () => {
    blocked = false;
    void send({ type: "PW_ALLOW" });
    host.remove();
  });
  btns.append(leave, report, mine);
  card.append(title, p1, steps, btns);
  bg.append(card);
  root.append(style, bg);
  document.documentElement.append(host);
  leave.focus();
}
