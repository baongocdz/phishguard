import { askAboutPage, explainPage, gamblingAds, isLanHost, type AdLink } from "./analyzer";
import { API_BASE } from "./config";
import { baseDomain, protectedGroup, type PwEntry } from "./pwguard-bg";
import { pickText, PRIVATE_APPS, readPage, type PageRead } from "./pagetext";
import { loadImage, scanImage } from "./qr";
import { describeQrText, parseVietQr, qrUrl, type VietQr } from "./qrtext";
import type { AccountCheck, AnalysisResult, ChatTurn, EmailResult, ExtMessage, HistoryItem } from "./types";

const LABEL = { safe: "An toàn", suspicious: "Đáng ngờ", phishing: "Lừa đảo" } as const;
/** Có cộng điểm mà chưa tới ngưỡng thì không khẳng định "An toàn". */
const labelOf = (r: { verdict: keyof typeof LABEL; score: number }) =>
  r.verdict === "safe" && r.score > 0 ? "Chưa thấy dấu hiệu lừa đảo" : LABEL[r.verdict];
const SOURCE: Record<string, string> = {
  blacklist: "danh sách đen", whitelist: "danh sách tin cậy", cache: "kết quả đã lưu", safebrowsing: "Google Safe Browsing",
  heuristic: "bộ luật + học máy", gemini: "bộ luật + AI Gemini", email: "bộ luật email",
  local: "bộ luật trên máy (không kết nối được máy chủ)",
};
const $ = (id: string) => document.getElementById(id)!;

function renderReasons(list: HTMLElement, reasons: string[]): void {
  list.replaceChildren(
    ...reasons.map((reason) => {
      const li = document.createElement("li");
      li.textContent = reason;
      return li;
    }),
  );
}

const LAYER: Record<string, string> = {
  list: "Danh sách", intel: "Google", rule: "Luật", ml: "Học máy", ai: "Gemini", link: "Link rút gọn",
  age: "Tuổi tên miền", community: "Cộng đồng",
};

/** "Điểm đến từ đâu": mỗi lớp góp bao nhiêu điểm (Explainable AI). */
function renderBreakdown(result: AnalysisResult): void {
  const box = $("breakdown");
  const signals = result.breakdown ?? [];
  if (!signals.length) return;
  box.replaceChildren(
    ...signals.map((s) => {
      const row = document.createElement("div");
      row.className = "bd-row";
      const tag = document.createElement("span");
      tag.className = `bd-tag ${s.layer}`;
      tag.textContent = LAYER[s.layer] ?? s.layer;
      const pts = document.createElement("b");
      pts.textContent = s.points > 0 ? `+${s.points}` : String(s.points);
      row.append(tag, pts);
      row.title = s.label;
      return row;
    }),
  );
  box.classList.remove("hidden");
}

/** Email: những gì đã kiểm tra, kể cả mục không có vấn đề. */
function renderChecks(result: AnalysisResult): void {
  if (!result.checks?.length) return;
  $("checks").querySelector("ul")!.replaceChildren(...result.checks.map((c) => {
    const li = document.createElement("li");
    li.className = c.status;
    li.textContent = c.text;
    return li;
  }));
  $("checks").classList.remove("hidden");
}

function showVerdict(result: AnalysisResult): void {
  $("verdict").className = `chip ${result.verdict}`;
  $("verdict").textContent = `${labelOf(result)} · điểm ${vnNum(result.score)}`;
  const meter = $("meter");
  meter.classList.remove("hidden");
  meter.setAttribute("aria-label", `Mức nguy hiểm ${vnNum(result.score)} trên 1`);
  (meter.firstElementChild as HTMLElement).style.left = `${Math.min(98, Math.max(2, result.score * 100))}%`;
  renderReasons($("reasons"), result.reasons);
  renderBreakdown(result);
  renderChecks(result);
  $("source").textContent = `Nguồn kết quả: ${SOURCE[result.source] ?? result.source}`;
}

// ---------- Trang đến từ quảng cáo trả tiền (chỉ thông báo, không chặn) ----------
// Quảng cáo hợp pháp (Google, Facebook, video trước phim…) gắn tham số vào link để nhà quảng cáo đo hiệu quả.
// Không có nghĩa trang nguy hiểm, nhưng cho người dùng biết vì sao trang này xuất hiện.
const PAID_MEDIUM = /(^|[_-])(cpm|cpc|cpa|cpv|ppc|paid|display|banner|video|preroll|instream|native|ads?|advertising|sponsored|popunder|popup)([_-]|$)/i;
const AD_CLICK_IDS = ["gclid", "gad_source", "dclid", "wbraid", "gbraid", "msclkid", "ttclid", "twclid", "li_fat_id"];

export function adLandingInfo(raw: string): string | null {
  let q: URLSearchParams;
  try {
    q = new URL(raw).searchParams;
  } catch {
    return null;
  }
  const medium = q.get("utm_medium") ?? "";
  const clickId = AD_CLICK_IDS.find((k) => q.has(k));
  if (!PAID_MEDIUM.test(medium) && !clickId) return null;
  const parts = [medium, q.get("utm_source"), q.get("utm_campaign")].filter((x): x is string => !!x).map((x) => x.slice(0, 40));
  if (clickId) parts.push(clickId === "gclid" || clickId === "gad_source" ? "Google Ads" : clickId);
  return `📢 Bạn đến trang này qua một quảng cáo (${parts.join(" · ")}). Không có nghĩa là trang nguy hiểm, `
    + "nhưng nếu bạn không hề bấm vào quảng cáo thì có thể trang trước đã tự đẩy bạn sang.";
}

// ---------- Gmail: kết quả của email đang mở (gmail.ts gửi, background lưu theo tab) ----------
async function showEmailResult(tab: chrome.tabs.Tab): Promise<void> {
  const stored: EmailResult | null = tab.id
    ? await chrome.runtime.sendMessage({ type: "GET_EMAIL_RESULT", tabId: tab.id } satisfies ExtMessage)
    : null;
  // Gmail: #inbox/<mã thư>, #search/abc/<mã thư>... So theo mã thư.
  const threadId = (u = "") => (u.split("#")[1] ?? "").split("/").pop() ?? "";
  const same = !!stored && threadId(stored.url) !== "" && threadId(stored.url) === threadId(tab.url);
  // Mã thư của Gmail dài 16 ký tự trở lên; #inbox, #search/abc thì không phải đang mở thư.
  const open = /[/][A-Za-z0-9]{16,}$/.test(tab.url?.split("#")[1] ?? "");
  // Đang mở thư khác: không hiện "An toàn" của thư trước, dễ bị hiểu là của thư này.
  if (!stored || (open && !same)) {
    $("url").textContent = "Gmail";
    $("verdict").className = "chip none";
    $("verdict").textContent = open ? "Chưa có kết quả cho email này" : "Mở một email để PhishGuard kiểm tra";
    if (open) $("source").textContent = "Đang kiểm tra hoặc máy chủ chưa trả lời. Xem thanh PhishGuard dưới tiêu đề thư, rồi mở lại cửa sổ này.";
    return;
  }
  $("url").textContent = `${same ? "" : "Email vừa kiểm tra gần nhất: "}✉ ${stored.subject || "(không tiêu đề)"} — ${stored.sender}`;
  if (stored.result.partial && stored.result.verdict === "safe") {
    $("verdict").className = "chip none";
    $("verdict").textContent = "Chưa đọc được nội dung thư";
    $("source").textContent = "Gmail hiển thị thư này trong khung riêng. Mới kiểm tra địa chỉ người gửi và tiêu đề, chưa thấy gì lạ. Chưa kiểm tra link.";
    return;
  }
  showVerdict(stored.result);
}

// ---------- Phân tích độ an toàn: điểm, thông tin về trang, lời khuyên của AI ----------
const vnNum = (n: number) => String(Math.round(n * 100) / 100).replace(".", ",");

/** Giải thích điểm từ chính kết quả đang hiện trên popup, không hỏi AI. */
export function scoreLines(r: AnalysisResult): string[] {
  const head = `${vnNum(r.score)} trên 1 (càng cao càng nguy hiểm) → ${labelOf(r)}.`;
  const scale = "Thang điểm: dưới 0,3 là chưa đủ dấu hiệu, từ 0,3 là đáng ngờ, từ 0,6 là lừa đảo.";
  if (r.source === "whitelist") return [head, "Tên miền có trong danh sách tin cậy nên kết luận ngay, không cần cộng điểm."];
  if (r.source === "blacklist") return [head, "Tên miền có trong danh sách đen nên kết luận ngay, không cần cộng điểm."];
  const parts = (r.breakdown ?? []).filter((s) => s.points > 0)
    .map((s) => `+${vnNum(s.points)} ${LAYER[s.layer] ?? s.layer}: ${s.label}`);
  if (parts.length) return [head, ...parts, scale];
  return [head, r.score > 0 ? "Xem các lý do ở trên." : "Không lớp kiểm tra nào thấy dấu hiệu lừa đảo nên không bị cộng điểm.", scale];
}

/** Đếm ngay lúc bấm, vì nhiều trang chỉ hiện ô mật khẩu sau khi tải xong. */
async function readPageSignals(tabId: number): Promise<{ hasPasswordField: boolean | null; formCount: number }> {
  try {
    const [frame] = await chrome.scripting.executeScript({
      target: { tabId },
      func: () => ({
        hasPasswordField: document.querySelector("input[type='password']") !== null, formCount: document.forms.length,
      }),
    });
    if (frame?.result) return frame.result;
  } catch { /* trang không cho đọc: bỏ qua thông tin này */ }
  return { hasPasswordField: null, formCount: 0 };
}

/** Trang không lừa đảo nhưng treo banner nhà cái: nhắc đừng bấm. Đọc ngay trong trình duyệt, không gửi đi đâu. */
async function showGamblingAds(tabId: number): Promise<void> {
  try {
    const [frame] = await chrome.scripting.executeScript({
      target: { tabId },
      func: (): AdLink[] => Array.from(document.querySelectorAll<HTMLAnchorElement>("a[href]"))
        .filter((a) => /^https?:$/.test(a.protocol) && a.hostname !== location.hostname && a.querySelector("img, video, picture"))
        .slice(0, 300)
        .map((a) => ({
          host: a.hostname,
          text: [a.title, ...Array.from(a.querySelectorAll("img")).map((i) =>
            `${i.alt} ${i.title} ${(i.currentSrc || i.src).startsWith("data:") ? "" : (i.currentSrc || i.src).split(/[?#]/)[0].split("/").pop()}`,
          )].join(" ").slice(0, 500),
        })),
    });
    const names = gamblingAds(frame?.result ?? []);
    if (!names.length) return;
    $("gamble-info").textContent = `⚠ Trang có quảng cáo cờ bạc (${names.slice(0, 4).join(", ")}${names.length > 4 ? "…" : ""}). `
      + "Đừng bấm vào banner: kết quả ở trên chỉ chấm trang này, không chấm trang được quảng cáo.";
    $("gamble-info").classList.remove("hidden");
  } catch { /* trang không cho đọc: bỏ qua */ }
}

function setupExplain(tab: chrome.tabs.Tab, url: URL, shown: AnalysisResult): void {
  if (isLanHost(url.hostname)) return; // địa chỉ mạng nội bộ không gửi lên máy chủ
  const btn = $("explain") as HTMLButtonElement;
  const box = $("explain-answer");
  // Chỉ dùng textContent, không bao giờ chèn HTML: tiêu đề do trang đặt, câu trả lời do AI viết.
  const add = (tag: "b" | "p" | "small", text: string, cls = "") => {
    const el = document.createElement(tag);
    el.textContent = text;
    el.className = cls;
    box.append(el);
    return el;
  };
  const addList = (items: string[]) => {
    const ul = document.createElement("ul");
    renderReasons(ul, items);
    box.append(ul);
  };
  $("explain-box").classList.remove("hidden");
  btn.addEventListener("click", async () => {
    btn.disabled = true;
    box.className = "card explain";
    box.replaceChildren();
    add("b", "Vì sao có điểm này");
    addList(scoreLines(shown));
    const wait = add("p", "Đang tra thông tin trang và soạn lời khuyên… (thường 10–20 giây)", "wait");
    const answer = await explainPage(url.href, await readPageSignals(tab.id!));
    wait.remove();
    if (answer === null || answer === "busy") {
      add("p", answer === "busy"
        ? "Bạn hỏi hơi nhanh, đợi một phút rồi bấm lại nhé."
        : "Trợ lý AI đang tạm nghỉ, thử lại sau nhé. Kết quả quét và các lý do ở trên vẫn dùng được.");
      btn.disabled = false;
      return;
    }
    if (answer.verdict && answer.verdict !== shown.verdict) {
      add("small", `⚠ Máy chủ vừa chấm lại trang này là "${LABEL[answer.verdict]}", khác kết quả ở trên. Hãy theo kết quả nguy hiểm hơn.`, "differs");
    }
    if (answer.facts?.length) {
      add("b", "Về trang này");
      // Tiêu đề chỉ hiện tại chỗ, không gửi đi. Trang giả cũng tự đặt được tiêu đề nên ghi là "tự ghi".
      const title = (tab.title ?? "").trim().slice(0, 120);
      addList([...(title ? [`Trang tự ghi tiêu đề: "${title}" (trang giả cũng đặt được)`] : []), ...answer.facts]);
    }
    if (answer.source === "none") {
      add("p", "Trợ lý AI đang tạm nghỉ nên chưa có lời khuyên, thử lại sau nhé.");
      btn.disabled = false;
      return;
    }
    add("b", "Nên làm gì");
    add("p", answer.reply);
    add("small", `${answer.source === "gemini" ? "Lời khuyên do Gemini viết (AI của PhishGuard đang bận hoặc tắt). " : "Lời khuyên do AI viết. "}AI có thể trả lời sai.`);
    btn.classList.add("hidden");
  });
}

// ---------- Hỏi AI về nội dung trang ----------
async function setupAsk(tab: chrome.tabs.Tab, url: URL, shown: AnalysisResult): Promise<void> {
  if (isLanHost(url.hostname) || PRIVATE_APPS.has(url.hostname)) return; // trang riêng tư: không gửi nội dung đi
  const log = $("ask-log");
  const input = $("ask-input") as HTMLInputElement;
  const buttons = [$("ask-send"), ...Array.from($("ask-chips").children)] as HTMLButtonElement[];
  // Bấm ra ngoài là popup đóng: giữ đoạn chat trong bộ nhớ của Chrome (storage.session, tắt trình duyệt là hết).
  const key = `ask:${tab.id}`;
  const page = url.href.split("#")[0];
  const saved = (await chrome.storage.session.get(key))[key] as { page: string; turns: ChatTurn[] } | undefined;
  let turns: ChatTurn[] = saved?.page === page ? saved.turns : [];

  const bubble = (role: ChatTurn["role"], text: string, note = "") => {
    const el = document.createElement("div");
    el.className = `msg ${role}`;
    el.textContent = text; // chỉ chữ, không bao giờ chèn HTML
    if (note) {
      const small = document.createElement("small");
      small.textContent = note;
      el.append(small);
    }
    log.classList.remove("hidden");
    log.append(el);
    // Câu trả lời dài thì hiện từ đầu câu, không nhảy xuống cuối.
    log.scrollTop = role === "user" ? log.scrollHeight : el.offsetTop - log.offsetTop;
    return el;
  };
  // Cảnh báo do code ghi, không trông vào AI nhớ nhắc.
  const warnIfRisky = () => {
    if (shown.verdict === "safe") return;
    const warn = document.createElement("small");
    warn.className = "differs";
    warn.textContent = `⚠ Trang này bị đánh giá là "${LABEL[shown.verdict]}". Nội dung trên trang do họ tự viết, đừng tin theo.`;
    log.append(warn);
  };
  $("ask-box").classList.remove("hidden");
  if (turns.length) warnIfRisky();
  turns.forEach((t) => bubble(t.role, t.content));

  const ask = async (question: string) => {
    buttons.forEach((b) => { b.disabled = true; });
    const mine = bubble("user", question);
    const wait = bubble("assistant", "Đang đọc trang và soạn câu trả lời…");
    wait.classList.add("wait");
    const fail = (text: string) => {
      wait.remove();
      mine.remove();
      bubble("assistant", text);
      input.value = question; // khỏi phải gõ lại
    };
    try {
      const read = await chrome.scripting.executeScript({ target: { tabId: tab.id! }, func: readPage })
        .then(([f]) => f?.result as PageRead | undefined)
        .catch(() => undefined);
      if (!read) return fail("Mình không đọc được nội dung trang này. Thử tải lại trang rồi hỏi lại nhé.");
      const history: ChatTurn[] = [...turns, { role: "user", content: question }];
      const answer = await askAboutPage(url.href, history.slice(-5), {
        hasPasswordField: read.hasPasswordField, formCount: read.formCount, text: pickText(read, question),
      });
      if (answer === "busy") return fail("Bạn hỏi hơi nhanh, đợi một phút rồi gửi lại nhé.");
      if (!answer) return fail("Trợ lý AI đang tạm nghỉ, thử lại sau nhé.");
      if (!answer.read_page) return fail("Máy chủ PhishGuard chưa cập nhật tính năng này nên chưa đọc được trang.");
      wait.remove();
      warnIfRisky();
      bubble("assistant", answer.reply, answer.source === "gemini" ? "Gemini trả lời thay. AI có thể sai." : "AI có thể sai.");
      turns = [...history, { role: "assistant" as const, content: answer.reply }].slice(-10);
      await chrome.storage.session.set({ [key]: { page, turns } }).catch(() => {});
    } finally {
      buttons.forEach((b) => { b.disabled = false; });
    }
  };
  $("ask-form").addEventListener("submit", (e) => {
    e.preventDefault();
    const q = input.value.trim();
    if (!q || buttons[0].disabled) return;
    input.value = "";
    void ask(q);
  });
  buttons.slice(1).forEach((b) => b.addEventListener("click", () => void ask(b.textContent!.trim())));
}

// ---------- Hai tab của popup (nhớ bằng #, vì bỏ một trang khỏi danh sách mật khẩu thì popup tải lại) ----------
function setupTabs(): void {
  const names = ["page", "settings"];
  const open = (name: string) => names.forEach((n) => {
    $(`view-${n}`).hidden = n !== name;
    $(`tab-${n}`).setAttribute("aria-selected", String(n === name));
  });
  names.forEach((n) => $(`tab-${n}`).addEventListener("click", () => {
    window.history.replaceState(null, "", `#${n}`);
    open(n);
  }));
  open(location.hash === "#settings" ? "settings" : "page");
}

/** Đường dẫn tiếng Việt cho dễ đọc (T%E1%BA%A5n → Tấn). Tên miền giữ nguyên để không che tên miền giả. */
function readableUrl(raw: string): string {
  try {
    const u = new URL(raw);
    return /^https?:$/.test(u.protocol) ? u.origin + decodeURI(u.pathname) + u.search : raw;
  } catch {
    return raw;
  }
}

// ---------- Kết quả của tab hiện tại + nút báo sai ----------
async function showTabResult(tab: chrome.tabs.Tab | undefined): Promise<void> {
  const verdictEl = $("verdict");
  if (tab?.url?.startsWith("https://mail.google.com/")) return showEmailResult(tab);
  $("url").textContent = readableUrl(tab?.url ?? "");
  $("url").title = tab?.url ?? "";
  const ad = adLandingInfo(tab?.url ?? "");
  if (ad) {
    $("ad-info").textContent = ad;
    $("ad-info").classList.remove("hidden");
  }

  const result: AnalysisResult | null = tab?.id
    ? await chrome.runtime.sendMessage({ type: "GET_RESULT", tabId: tab.id } satisfies ExtMessage)
    : null;

  // Kết quả cũ của trang trước (vd đã chuyển sang trang chrome://) thì bỏ qua.
  const sameUrl = (a?: string, b?: string) => !!a && !!b && a.split("#")[0] === b.split("#")[0];
  if (!result || !sameUrl(result.url, tab?.url)) {
    verdictEl.className = "chip none";
    verdictEl.textContent = "Chưa có dữ liệu (thử tải lại trang)";
    return;
  }

  showVerdict(result);

  let url: URL;
  try {
    url = new URL(tab!.url!);
  } catch {
    return;
  }
  if (!/^https?:$/.test(url.protocol)) return;
  if (result.verdict === "safe" && !PRIVATE_APPS.has(url.hostname)) void showGamblingAds(tab!.id!);
  setupExplain(tab!, url, result);
  await setupAsk(tab!, url, result);
  const kind = result.verdict === "safe" ? "phishing" : "false_positive";
  const btn = $("report") as HTMLButtonElement;
  btn.textContent = kind === "phishing" ? "Báo trang này là lừa đảo" : "Báo chặn nhầm (trang an toàn)";
  btn.classList.remove("hidden");
  btn.addEventListener("click", async () => {
    btn.disabled = true;
    const ok: boolean = await chrome.runtime.sendMessage({
      type: "REPORT",
      payload: { url: url.href, hostname: url.hostname, kind, note: "extension" },
    } satisfies ExtMessage);
    $("report-msg").textContent = ok ? "Đã gửi, cảm ơn bạn!" : "Gửi thất bại, thử lại sau.";
  });
}

// ---------- Quét mã QR trên trang (quishing) ----------
// Hai nguồn, gộp lại theo nội dung mã:
//  1) Ảnh / canvas / SVG / ảnh nền trong trang (mọi khung, cả phần chưa cuộn tới): đọc ảnh gốc, nét hơn ảnh chụp.
//  2) Ảnh chụp phần đang thấy: bắt được mã mà (1) không đọc được (video, canvas khác tên miền...).
interface Rect { left: number; top: number; width: number; height: number }
interface Candidate { id: string; src?: string; dataUrl?: string }
interface FrameScan { vw: number; list: Candidate[] }
interface FoundQr { text: string; order: number; frameId?: number; ref?: string; rect?: Rect }

/** Chạy TRONG trang (mọi khung): liệt kê ảnh có thể là mã QR, gắn mã số để sau này chỉ lại trên trang. */
function collectQrCandidates(): FrameScan {
  const MIN = 32, MAX_CANDIDATES = 120;
  const out: (Candidate & { score: number })[] = [];
  const seen = new Set<string>();
  let n = 0;
  const mark = (el: Element) => {
    let id = el.getAttribute("data-phishguard-qr");
    if (!id) {
      id = `${Date.now().toString(36)}-${n++}`;
      el.setAttribute("data-phishguard-qr", id);
    }
    return id;
  };
  const sizeScore = (w: number, h: number) => (w < MIN || h < MIN ? -1 : Math.abs(Math.log(w / h)));
  const push = (el: Element, w: number, h: number, c: { src?: string; dataUrl?: string }) => {
    const key = c.src ?? c.dataUrl ?? "";
    const score = sizeScore(w, h);
    if (!key || score < 0 || seen.has(key)) return;
    seen.add(key);
    out.push({ id: mark(el), ...c, score });
  };
  const abs = (u: string) => { try { return new URL(u, location.href).href; } catch { return ""; } };
  const pageCanvas = (draw: (ctx: CanvasRenderingContext2D) => void, w: number, h: number) => {
    try {
      const c = document.createElement("canvas");
      c.width = w;
      c.height = h;
      draw(c.getContext("2d")!);
      return c.toDataURL("image/png");
    } catch {
      return ""; // canvas bị "bẩn" do ảnh khác tên miền
    }
  };

  for (const img of Array.from(document.images)) {
    const r = img.getBoundingClientRect();
    // Ảnh tải lười (lazy): link thật nằm ở data-src... khi chưa cuộn tới.
    const lazy = img.getAttribute("data-src") ?? img.getAttribute("data-lazy-src") ?? img.getAttribute("data-original");
    let src = img.currentSrc || img.src;
    if (lazy && (!src || /^data:image\/(gif|svg)|blank|placeholder/i.test(src) || !img.naturalWidth)) src = abs(lazy);
    if (!src) continue;
    const w = r.width || img.naturalWidth, h = r.height || img.naturalHeight;
    if (src.startsWith("blob:")) { // link blob chỉ trang này mở được
      const dataUrl = img.naturalWidth ? pageCanvas((ctx) => ctx.drawImage(img, 0, 0), img.naturalWidth, img.naturalHeight) : "";
      if (dataUrl) push(img, w, h, { dataUrl });
    } else if (/^(https?|data):/i.test(src)) {
      push(img, w, h, src.startsWith("data:") ? { dataUrl: src } : { src });
    }
  }
  for (const c of Array.from(document.querySelectorAll("canvas"))) {
    const r = c.getBoundingClientRect();
    if (r.width < MIN || r.height < MIN) continue;
    const dataUrl = pageCanvas((ctx) => ctx.drawImage(c, 0, 0), c.width, c.height);
    if (dataUrl) push(c, r.width, r.height, { dataUrl });
  }
  for (const svg of Array.from(document.querySelectorAll("svg"))) {
    const r = svg.getBoundingClientRect();
    if (r.width < MIN || r.height < MIN || svg.parentElement?.closest("svg")) continue;
    const clone = svg.cloneNode(true) as SVGSVGElement;
    clone.setAttribute("xmlns", "http://www.w3.org/2000/svg");
    clone.setAttribute("width", String(Math.round(r.width)));
    clone.setAttribute("height", String(Math.round(r.height)));
    const xml = new XMLSerializer().serializeToString(clone);
    if (xml.length > 2_000_000) continue;
    push(svg, r.width, r.height, { dataUrl: `data:image/svg+xml;charset=utf-8,${encodeURIComponent(xml)}` });
  }
  const all = document.body?.querySelectorAll("*") ?? [];
  for (let i = 0; i < Math.min(all.length, 8000); i++) {
    const el = all[i];
    const bg = getComputedStyle(el).backgroundImage;
    if (!bg || bg === "none") continue;
    const m = /url\(["']?([^"')]+)["']?\)/.exec(bg);
    if (!m) continue;
    const src = abs(m[1]);
    const r = el.getBoundingClientRect();
    if (/^(https?|data):/i.test(src)) push(el, r.width, r.height, src.startsWith("data:") ? { dataUrl: src } : { src });
  }
  // Gần vuông trước (mã QR luôn vuông), rồi tới các ảnh khác (áp phích có mã QR in bên trong).
  out.sort((a, b) => a.score - b.score);
  return { vw: innerWidth, list: out.slice(0, MAX_CANDIDATES).map(({ score: _s, ...c }) => c) };
}

/** Chạy TRONG trang: cuộn tới mã QR và nháy khung quanh nó. */
function flashQr(id: string | null, rect: Rect | null): void {
  const el = id ? document.querySelector(`[data-phishguard-qr="${CSS.escape(id)}"]`) : null;
  let r: Rect | null = rect;
  if (el) {
    el.scrollIntoView({ block: "center", inline: "center" });
    r = el.getBoundingClientRect();
  }
  if (!r) return;
  const box = document.createElement("div");
  box.style.cssText = `position:fixed;left:${r.left - 6}px;top:${r.top - 6}px;width:${r.width + 12}px;height:${r.height + 12}px;`
    + "border:4px solid #2453d6;border-radius:10px;box-shadow:0 0 0 9999px rgba(0,0,0,.3);z-index:2147483647;"
    + "pointer-events:none;transition:opacity .4s";
  document.documentElement.append(box);
  setTimeout(() => {
    box.style.opacity = "0";
    setTimeout(() => box.remove(), 450);
  }, 1800);
}

async function pool<T>(items: T[], size: number, fn: (item: T, i: number) => Promise<void>): Promise<void> {
  let next = 0;
  await Promise.all(Array.from({ length: Math.min(size, items.length) }, async () => {
    while (next < items.length) {
      const i = next++;
      await fn(items[i], i);
    }
  }));
}

async function scanPageImages(tabId: number): Promise<{ found: FoundQr[]; vw: number; checked: number }> {
  let frames: chrome.scripting.InjectionResult<FrameScan>[] = [];
  try {
    frames = await chrome.scripting.executeScript({ target: { tabId, allFrames: true }, func: collectQrCandidates });
  } catch (e) {
    console.warn("PhishGuard: không đọc được ảnh trong trang", e);
  }
  const jobs = frames.flatMap((f) => (f.result?.list ?? []).map((c) => ({ ...c, frameId: f.frameId })));
  const found: FoundQr[] = [];
  await pool(jobs, 4, async (c, i) => {
    const img = await loadImage(c.dataUrl ?? c.src!, "include");
    if (!img) return;
    try {
      for (const h of scanImage(img.source, img.width, img.height, 20, 2000)) {
        found.push({ text: h.text, order: i, frameId: c.frameId, ref: c.id });
      }
    } finally {
      img.close();
    }
  });
  const vw = frames.find((f) => f.frameId === 0)?.result?.vw ?? 0;
  return { found, vw, checked: jobs.length };
}

function scanScreenshot(img: ImageBitmap, vw: number): FoundQr[] {
  const ratio = vw ? img.width / vw : devicePixelRatio || 1;
  return scanImage(img, img.width, img.height, 20).map((h, i) => ({
    text: h.text,
    order: 10_000 + i,
    rect: { left: h.box.left / ratio, top: h.box.top / ratio, width: h.box.width / ratio, height: h.box.height / ratio },
  }));
}

const QR_RANK: Record<string, number> = { phishing: 0, suspicious: 1, error: 2, other: 3, pending: 4, safe: 5 };

/** Mã VietQR: tra số tài khoản trong danh sách bị tố cáo + nút báo STK lừa đảo. */
async function checkVietQr(vq: VietQr, box: HTMLElement, chip: HTMLElement): Promise<string> {
  const r: AccountCheck | null = await chrome.runtime
    .sendMessage({ type: "CHECK_ACCOUNT", bank: vq.bank, account: vq.account } satisfies ExtMessage)
    .catch(() => null);
  if (!r) {
    chip.className = "chip none";
    chip.textContent = "Mã chuyển khoản · không tra được STK";
  } else {
    chip.className = `chip ${r.verdict === "unknown" ? "none" : r.verdict}`;
    chip.textContent = r.verdict === "unknown" ? `Chuyển khoản · STK chưa bị báo` : `${LABEL[r.verdict]} · STK bị tố cáo`;
    if (r.verdict !== "unknown") box.className = `qr-box ${r.verdict}`;
    const list = document.createElement("ul");
    renderReasons(list, [`Ngân hàng: ${r.bank_name}.`, ...r.reasons]);
    box.append(list);
  }
  // Báo STK lừa đảo: bấm 2 lần để tránh bấm nhầm (báo sai làm hại người bán thật).
  const report = document.createElement("a");
  report.href = "#";
  report.className = "qr-locate";
  report.textContent = "🚩 Báo STK này lừa đảo";
  let armed = false;
  report.addEventListener("click", async (e) => {
    e.preventDefault();
    if (!armed) {
      armed = true;
      report.textContent = "Bấm lần nữa nếu bạn chắc chắn (đã bị lừa / thấy bằng chứng)";
      return;
    }
    report.style.pointerEvents = "none";
    const ok: boolean = await chrome.runtime
      .sendMessage({ type: "REPORT_ACCOUNT", bank: vq.bank, account: vq.account, note: "extension" } satisfies ExtMessage)
      .catch(() => false);
    report.textContent = ok ? "Đã gửi, cảm ơn bạn!" : "Gửi thất bại, thử lại sau.";
  });
  box.append(report);
  return r?.verdict === "phishing" || r?.verdict === "suspicious" ? r.verdict : "other";
}

function renderQrItem(f: FoundQr, tabId: number): { el: HTMLElement; done: Promise<string> } {
  const box = document.createElement("div");
  box.className = "qr-box";
  const head = document.createElement("div");
  head.className = "qr-head";
  const chip = document.createElement("span");
  chip.className = "chip none";
  const locate = document.createElement("a");
  locate.href = "#";
  locate.className = "qr-locate";
  locate.textContent = "📍 Chỉ trên trang";
  locate.addEventListener("click", (e) => {
    e.preventDefault();
    void chrome.scripting.executeScript({
      target: f.frameId !== undefined ? { tabId, frameIds: [f.frameId] } : { tabId },
      func: flashQr,
      args: [f.ref ?? null, f.rect ?? null],
    }).catch(() => {});
  });
  head.append(chip, locate);
  const content = document.createElement("div");
  content.className = "url";
  box.append(head, content);

  const url = qrUrl(f.text);
  if (!url) {
    chip.textContent = "Không phải link web";
    content.textContent = f.text.length > 160 ? `${f.text.slice(0, 160)}…` : f.text;
    const note = document.createElement("div");
    note.className = "qr-note";
    note.textContent = describeQrText(f.text);
    box.append(note);
    const vq = parseVietQr(f.text);
    if (!vq?.bank || !vq.account) return { el: box, done: Promise.resolve("other") };
    chip.textContent = "Đang tra số tài khoản…";
    return { el: box, done: checkVietQr(vq, box, chip) };
  }
  content.textContent = url;
  chip.textContent = "Đang kiểm tra…";
  const done = (chrome.runtime.sendMessage({ type: "ANALYZE_URL", url, kind: "qr" } satisfies ExtMessage) as Promise<AnalysisResult | null>)
    .catch(() => null)
    .then((r) => {
      if (!r) {
        chip.textContent = "Không kiểm tra được";
        return "error";
      }
      box.className = `qr-box ${r.verdict}`;
      chip.className = `chip ${r.verdict}`;
      chip.textContent = `${labelOf(r)} · điểm ${vnNum(r.score)}`;
      if (r.verdict !== "safe") {
        const list = document.createElement("ul");
        renderReasons(list, r.reasons);
        box.append(list);
      }
      return r.verdict;
    });
  return { el: box, done };
}

async function scanQr(): Promise<void> {
  const btn = $("scan-qr") as HTMLButtonElement;
  const out = $("qr-result");
  btn.disabled = true;
  out.textContent = "Đang tìm mã QR trên trang…";
  try {
    // ?win=<id>: chỉ dùng trong test tự động (popup mở ở cửa sổ riêng, quét tab của cửa sổ đó).
    const win = Number(new URLSearchParams(location.search).get("win"));
    const [tab] = await chrome.tabs.query(win ? { active: true, windowId: win } : { active: true, currentWindow: true });
    if (!tab?.id) throw new Error("không có tab");
    // Chụp trước (trang có thể đổi khi đang đọc ảnh), đọc sau.
    const shot = await (win ? chrome.tabs.captureVisibleTab(win, { format: "png" }) : chrome.tabs.captureVisibleTab({ format: "png" }))
      .then(async (dataUrl) => createImageBitmap(await (await fetch(dataUrl)).blob()))
      .catch((e) => {
        console.warn("PhishGuard: không chụp được màn hình", e);
        return null;
      });
    const dom = await scanPageImages(tab.id);
    if (!shot && !dom.checked) {
      out.textContent = "Không đọc được tab này (trang hệ thống của Chrome / cửa hàng tiện ích không cho phép).";
      return;
    }
    out.textContent = "Đang đọc ảnh chụp màn hình…";
    const fromShot = shot ? scanScreenshot(shot, dom.vw) : [];
    shot?.close();

    // Gộp theo nội dung: cùng một mã thì ưu tiên bản tìm thấy trong trang (chỉ lại được kể cả khi đã cuộn đi).
    const byText = new Map<string, FoundQr>();
    for (const f of [...dom.found.sort((a, b) => a.order - b.order), ...fromShot]) {
      const prev = byText.get(f.text);
      if (!prev) byText.set(f.text, f);
      else if (!prev.rect && f.rect) prev.rect = f.rect;
    }
    const found = [...byText.values()];
    if (!found.length) {
      out.textContent = `Không thấy mã QR nào (đã xem ${dom.checked} ảnh trong trang và phần đang hiện trên màn hình). `
        + "Nếu mã quá nhỏ, bị mờ hoặc nằm trong video, hãy phóng to trang (Ctrl +) hoặc dừng video ở khung có mã rồi thử lại.";
      return;
    }

    const summary = document.createElement("p");
    summary.className = "qr-summary";
    const list = document.createElement("div");
    list.className = "qr-list";
    out.replaceChildren(summary, list);
    const items = found.map((f) => ({ ...renderQrItem(f, tab.id!), verdict: "pending" }));
    list.append(...items.map((i) => i.el));
    const updateSummary = () => {
      const count = (v: string) => items.filter((i) => i.verdict === v).length;
      const parts = [
        count("phishing") && `${count("phishing")} lừa đảo`,
        count("suspicious") && `${count("suspicious")} đáng ngờ`,
        count("safe") && `${count("safe")} an toàn`,
        count("other") && `${count("other")} không phải link`,
        count("pending") && `${count("pending")} đang kiểm tra`,
      ].filter(Boolean);
      summary.textContent = `Tìm thấy ${found.length} mã QR: ${parts.join(", ")}.`;
      // Mã nguy hiểm lên đầu.
      const sorted = [...items].sort((a, b) => QR_RANK[a.verdict] - QR_RANK[b.verdict]);
      list.append(...sorted.map((i) => i.el));
    };
    updateSummary();
    await Promise.all(items.map((i) => i.done.then((v) => {
      i.verdict = v;
      updateSummary();
    })));
  } catch (e) {
    console.warn("PhishGuard: quét QR lỗi", e);
    out.textContent = "Không quét được tab này (trang hệ thống của Chrome không cho phép).";
  } finally {
    btn.disabled = false;
  }
}

// ---------- Bật/tắt xem mã QR khi rê chuột ----------
async function setupQrHoverToggle(): Promise<void> {
  const box = $("qr-hover") as HTMLInputElement;
  const { qrHover } = await chrome.storage.local.get("qrHover");
  box.checked = qrHover !== false;
  box.addEventListener("change", () => void chrome.storage.local.set({ qrHover: box.checked }));
}

// ---------- Bật/tắt phân tích Gmail ----------
async function setupGmailToggle(): Promise<void> {
  const box = $("gmail-scan") as HTMLInputElement;
  const { gmailScan } = await chrome.storage.local.get("gmailScan");
  box.checked = gmailScan !== false;
  box.addEventListener("change", () => void chrome.storage.local.set({ gmailScan: box.checked }));
}

// ---------- Bật/tắt chặn chuyển hướng quảng cáo ----------
async function setupAdToggle(): Promise<void> {
  const box = $("ad-block") as HTMLInputElement;
  const { adBlock, adBlockedCount, adAllow } = await chrome.storage.local.get(["adBlock", "adBlockedCount", "adAllow"]);
  box.checked = adBlock !== false;
  $("ad-count").textContent = `Đã chặn ${Number(adBlockedCount) || 0} lần chuyển hướng quảng cáo.`;
  const allowed: string[] = Array.isArray(adAllow) ? adAllow : [];
  if (allowed.length) {
    $("ad-allow").classList.remove("hidden");
    $("ad-allow-text").textContent = `Luôn cho phép: ${allowed.join(", ")}.`;
    $("ad-allow-clear").addEventListener("click", (e) => {
      e.preventDefault();
      void chrome.storage.local.set({ adAllow: [] });
      $("ad-allow").classList.add("hidden");
    });
  }
  box.addEventListener("change", () => void chrome.storage.local.set({ adBlock: box.checked }));
}

// ---------- Cảnh báo gõ mật khẩu vào trang lạ ----------
async function setupPwGuard(tab: chrome.tabs.Tab | undefined): Promise<void> {
  const box = $("pw-guard") as HTMLInputElement;
  const d = await chrome.storage.local.get(["pwGuard", "pwEntries", "pwSites", "pwAllow"]);
  box.checked = d.pwGuard !== false;
  box.addEventListener("change", () => void chrome.storage.local.set({ pwGuard: box.checked }));
  const entries: PwEntry[] = Array.isArray(d.pwEntries) ? d.pwEntries : [];
  const sites: string[] = Array.isArray(d.pwSites) ? d.pwSites : [];
  const allow: string[] = Array.isArray(d.pwAllow) ? d.pwAllow : [];

  // Danh sách gọn: mỗi trang một dòng, có nút bỏ riêng.
  const set = (keys: Record<string, unknown>) => void chrome.storage.local.set(keys).then(() => location.reload());
  const forget = (label: string) => {
    const left = entries.filter((e) => e.label !== label);
    set({ pwEntries: left, pwLens: [...new Set(left.map((e) => e.len))], pwSites: sites.filter((s) => s !== label) });
  };
  const row = (icon: string, name: string, note: string, remove: () => void) => {
    const li = document.createElement("li");
    const text = document.createElement("span");
    text.textContent = `${icon} ${name}`;
    const small = document.createElement("small");
    small.textContent = note;
    const x = document.createElement("button");
    x.textContent = "✕";
    x.title = `Bỏ ${name}`;
    x.setAttribute("aria-label", `Bỏ ${name}`);
    x.addEventListener("click", remove);
    li.append(text, small, x);
    return li;
  };
  const saved = [...new Set(entries.map((e) => e.label))];
  const waiting = sites.filter((s) => !saved.includes(s));
  $("pw-list").replaceChildren(
    ...saved.map((l) => row("🔒", l, "đã nhớ", () => forget(l))),
    ...waiting.map((l) => row("⏳", l, "chờ đăng nhập", () => forget(l))),
    ...allow.map((l) => row("🔕", l, "không cảnh báo", () => set({ pwAllow: allow.filter((x) => x !== l) }))),
  );
  $("pw-count").textContent = saved.length ? `Đang bảo vệ ${saved.length} trang` : "Chưa nhớ mật khẩu nào";

  // Trạng thái của trang đang mở.
  let host = "";
  try {
    const u = new URL(tab?.url ?? "");
    if (/^https?:$/.test(u.protocol)) host = u.hostname;
  } catch { /* trang hệ thống */ }
  if (!host) return;
  const hint = $("pw-hint");
  const base = baseDomain(host);
  const mine = protectedGroup(host, sites);
  if (mine) {
    hint.textContent = saved.includes(mine.label)
      ? `🔒 ${mine.label}: đã nhớ. Gõ mật khẩu này ở trang lạ sẽ bị cảnh báo.`
      : `⏳ ${mine.label}: đăng nhập một lần để PhishGuard ghi nhớ.`;
    return;
  }
  if (allow.includes(base)) {
    hint.textContent = `🔕 ${base}: bạn đã tắt cảnh báo ở trang này.`;
    return;
  }
  // Trang chưa được bảo vệ (vd ví điện tử, trang trường) → cho tự thêm.
  const btn = $("pw-add") as HTMLButtonElement;
  btn.textContent = `Bảo vệ mật khẩu của ${base}`;
  btn.classList.remove("hidden");
  btn.addEventListener("click", async () => {
    await chrome.storage.local.set({ pwSites: [...sites, base] });
    btn.classList.add("hidden");
    hint.textContent = `⏳ Đã thêm ${base}. Đăng nhập lại trang này một lần để PhishGuard ghi nhớ.`;
  });
}

// ---------- Lịch sử cảnh báo (chỉ trên máy) ----------
async function setupHistory(): Promise<void> {
  const { history } = await chrome.storage.local.get("history");
  const list: HistoryItem[] = Array.isArray(history) ? history : [];
  $("history-count").textContent = String(list.length);
  const ul = $("history");
  ul.replaceChildren(...list.map((h) => {
    const li = document.createElement("li");
    const chip = document.createElement("span");
    chip.className = `dot ${h.verdict}`;
    let host = h.url;
    try { host = new URL(h.url).hostname; } catch { /* giữ nguyên */ }
    const text = document.createElement("span");
    text.textContent = `${h.kind === "qr" ? "▦ " : h.kind === "email" ? "✉ " : h.kind === "password" ? "🔑 " : ""}${host}`;
    text.title = h.url;
    const time = document.createElement("small");
    time.textContent = new Date(h.at).toLocaleString("vi-VN", { hour: "2-digit", minute: "2-digit", day: "2-digit", month: "2-digit" });
    li.append(chip, text, time);
    return li;
  }));
  if (!list.length) ul.textContent = "Chưa có cảnh báo nào.";
  $("history-clear").addEventListener("click", (e) => {
    e.preventDefault();
    void chrome.storage.local.set({ history: [] }).then(setupHistory);
  });
}

async function main(): Promise<void> {
  setupTabs();
  ($("open-web") as HTMLAnchorElement).href = `${API_BASE}/`;
  ($("open-dash") as HTMLAnchorElement).href = `${API_BASE}/dashboard`;
  $("scan-qr").addEventListener("click", () => void scanQr());
  const [tab] = await chrome.tabs.query({ active: true, currentWindow: true });
  await Promise.all([showTabResult(tab), setupGmailToggle(), setupQrHoverToggle(), setupAdToggle(), setupHistory(), setupPwGuard(tab)]);
}

if (document.readyState === "loading") {
  document.addEventListener("DOMContentLoaded", () => void main());
} else {
  void main();
}
