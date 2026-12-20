// Test tự động extension trong Chrome thật (Chrome for Testing, qua Puppeteer).
// Chạy: npm run build && npm run e2e      (thêm HEADFUL=1 để xem trình duyệt chạy)
//
// Gmail được test bằng trang giả lập cấu trúc DOM Gmail tại mail.google.com (chặn request, trả HTML giả).
// Nút quét QR: chụp màn hình cần quyền activeTab (có khi người dùng bấm icon, Puppeteer không bấm được) → test chạy
// trên BẢN SAO dist-e2e/ có thêm quyền <all_urls>; bản phát hành (dist/) giữ nguyên quyền.
import http from "node:http";
import { cpSync, readdirSync, readFileSync, rmSync, writeFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import puppeteer from "puppeteer";

const ROOT = dirname(dirname(fileURLToPath(import.meta.url)));
const DIST = join(ROOT, "dist-e2e");
rmSync(DIST, { recursive: true, force: true });
cpSync(join(ROOT, "dist"), DIST, { recursive: true });
const testManifest = JSON.parse(readFileSync(join(DIST, "manifest.json"), "utf8"));
testManifest.host_permissions.push("<all_urls>");
writeFileSync(join(DIST, "manifest.json"), JSON.stringify(testManifest, null, 2));
// E2E_API=http://localhost:8000: bản test gọi backend ở máy thay vì Render (chạy backend đó với Gemini tắt để
// không tốn hạn mức Gemini — gói Free có model chỉ 20 lượt/ngày; test cũng nhanh và ổn định hơn).
if (process.env.E2E_API) {
  for (const f of readdirSync(DIST).filter((n) => n.endsWith(".js"))) {
    const file = join(DIST, f);
    writeFileSync(file, readFileSync(file, "utf8").replaceAll("https://phishguard-backend-g3w0.onrender.com", process.env.E2E_API));
  }
  console.log(`(backend: ${process.env.E2E_API})`);
}
const PORT = 5517;
const BASE = `http://127.0.0.1:${PORT}`; // địa chỉ IP: trang đăng nhập giả bị chấm nghi ngờ
const SAFE = `http://localhost:${PORT}`; // tên máy thường: trang sạch không bị chấm

// Trang thử được phục vụ từ thư mục test/ + vài trang sinh tại chỗ.
const PAGES = {
  "/hover.html": `<!doctype html><meta charset="utf-8"><body style="padding:40px">
    <a id="bad" href="https://secure-vietcombank-xacminh.top/login">Đăng nhập ngân hàng</a><br><br>
    <a id="good" href="https://vnexpress.net/">Đọc báo</a></body>`,
  "/gambling.html": `<!doctype html><meta charset="utf-8"><title>Trang chủ</title><body><div id="app"></div><script>
    setTimeout(() => { app.textContent = "Nhà cái uy tín: Nổ hũ, Bắn cá, Tài xỉu, Đá gà, Nạp rút 24/7"; }, 1500);</script></body>`,
  "/gambling-news.html": `<!doctype html><meta charset="utf-8"><meta property="og:type" content="article"><title>Tin pháp luật</title>
    <body><p>Công an triệt phá nhà cái tổ chức nổ hũ, bắn cá, tài xỉu, đá gà qua mạng.</p></body>`,
  "/ask.html": `<!doctype html><meta charset="utf-8"><title>Trường thử</title><body><h1>Trường thử nghiệm</h1>
    ${Array.from({ length: 300 }, (_, i) => `<p>Đoạn giới thiệu số ${i} về hoạt động phong trào của nhà trường trong năm.</p>`).join("")}
    <h2>Học phí</h2><p>Mỗi kỳ 15 triệu đồng</p><p>Thẻ 9704 3612 3456 7890</p>
    <form><label>Họ và tên <input name="n" value="NGUYEN BI MAT"></label><input type="password" value="matkhau-bi-mat"></form></body>`,
  "/gamble-ads.html": `<!doctype html><meta charset="utf-8"><title>Xem phim</title><body><p>Tập 12</p>
    <a href="https://uk88.example/"><img src="/a.gif"></a><a href="https://short.example/x"><img src="/b.gif" alt="YO88 khai xuân"></a>
    <a href="https://film.example/"><img src="/stake.jpg" alt="At Stake"></a></body>`,
  "/clean.html": `<!doctype html><meta charset="utf-8"><title>Trang thường</title><body><p>Xin chào</p></body>`,
  // Kiểu web phim lậu, nhưng mạng quảng cáo KHÔNG có trong danh sách (trang mở ở localhost, trang đích ở "web" khác: 127.0.0.1;
  // không đặt trang nguồn ở 127.0.0.1 vì banner "đáng ngờ" (địa chỉ IP) sẽ che nút).
  "/popunder.html": `<!doctype html><meta charset="utf-8"><body style="padding:20px">
    <button id="play">▶ Xem phim</button>
    <button id="blank">▶ Tập 2</button>
    <button id="login">Đăng nhập (cửa sổ nhỏ)</button>
    <button id="popwin">▶ Tập 3 (quảng cáo cửa sổ nhỏ)</button>
    <button id="tabunder">▶ Tập 4 (phim mở tab mới, tab này thành quảng cáo)</button>
    <a id="real" href="${BASE}/clean.html?link" target="_blank">Link thật sang web khác</a>
    <a id="real-same" href="${BASE}/clean.html?samelink">Link thật, mở ngay tab này</a>
    <form id="f" action="${BASE}/clean.html" method="get"><input name="q" value="x"><button id="send">Gửi</button></form>
    <script>
      const AD = "${BASE}/clean.html?utm_source=lạ";
      play.onclick = () => window.open(AD, "_blank");
      blank.onclick = () => { const w = window.open("", "_blank"); w.location = AD + "&blank"; };
      login.onclick = () => window.open("${BASE}/oauth/authorize?client_id=abc", "_blank", "width=480,height=600");
      popwin.onclick = () => window.open(AD + "&win", "", "width=400,height=300");
      tabunder.onclick = () => { window.open(location.href + "#xem-phim", "_blank"); location.href = AD + "&tabunder"; };
    </script></body>`,
  "/overlay.html": `<!doctype html><meta charset="utf-8"><body><p>Nội dung phim…</p>
    <a id="ov" href="${BASE}/clean.html?overlay" target="_blank"
       style="position:fixed;inset:0;opacity:0;z-index:9999"></a></body>`,
};
const IMAGES = {}; // "/img/x.png" → Buffer, test QR điền vào
const server = http.createServer((req, res) => {
  const path = req.url.split("?")[0];
  if (IMAGES[path]) {
    res.writeHead(200, { "Content-Type": "image/png" }); // không có CORS: trang không đọc được điểm ảnh
    res.end(IMAGES[path]);
    return;
  }
  try {
    const body = PAGES[path] ?? readFileSync(join(ROOT, "test", path.replace(/^\/+/, "")));
    res.writeHead(200, { "Content-Type": "text/html; charset=utf-8" });
    res.end(body);
  } catch {
    res.writeHead(404);
    res.end("not found");
  }
});
await new Promise((r) => server.listen(PORT, "127.0.0.1", r));

const browser = await puppeteer.launch({
  headless: !process.env.HEADFUL,
  args: [`--disable-extensions-except=${DIST}`, `--load-extension=${DIST}`, "--no-first-run"],
});

const results = [];
async function test(name, fn) {
  if (process.env.ONLY && !name.includes(process.env.ONLY)) return; // ONLY="Mật khẩu" → chỉ chạy các test có chữ này
  const t = Date.now();
  try {
    const info = await fn();
    results.push(true);
    console.log(`✅ ${name.padEnd(52)} ${String(Date.now() - t).padStart(5)} ms  ${info ?? ""}`);
  } catch (e) {
    results.push(false);
    console.log(`❌ ${name.padEnd(52)} ${String(Date.now() - t).padStart(5)} ms  ${e.message.split("\n")[0]}`);
  }
}
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
async function waitFor(fn, timeout = 15000, step = 200) {
  const end = Date.now() + timeout;
  while (Date.now() < end) {
    const v = await fn();
    if (v) return v;
    await sleep(step);
  }
  throw new Error(`hết ${timeout} ms mà chưa thấy kết quả`);
}

// ---------- Tìm extension và chờ luật chặn quảng cáo được cài ----------
const isSw = (t) => t.type() === "service_worker" && t.url().endsWith("background.js");
const worker = await (await browser.waitForTarget(isSw)).worker();
const extId = new URL(worker.url()).host;
// Service worker vừa khởi động có thể chưa có API chrome.* → coi như 0 rồi thử lại.
const rulesInstalled = () => worker.evaluate(async () => (await chrome.declarativeNetRequest?.getDynamicRules())?.length ?? 0)
  .catch(() => 0);

await test("Extension nạp được, luật chặn quảng cáo đã cài", async () => {
  const n = await waitFor(rulesInstalled);
  return `id ${extId}, ${n} luật`;
});

const page = await browser.newPage();

await test("Trang đăng nhập giả → banner cảnh báo", async () => {
  await page.goto(`${BASE}/fake-login.html`);
  const text = await waitFor(() => page.evaluate(() =>
    document.getElementById("phishguard-banner-host")?.shadowRoot?.querySelector(".bar")?.textContent), 30000);
  if (!/phishing|lừa đảo|đáng ngờ/i.test(text)) throw new Error("banner không có nội dung cảnh báo");
  return text.slice(0, 60).replace(/\s+/g, " ");
});

await test("Kết quả được lưu kèm URL (popup so với tab hiện tại)", async () => {
  // Extension không có quyền "tabs" nên không đọc được URL tab ở đây (popup thật thì có,
  // nhờ activeTab khi người dùng bấm icon) → tìm trong bộ nhớ phiên theo URL.
  const all = await worker.evaluate(() => chrome.storage.session.get(null));
  const stored = Object.values(all).find((r) => r?.url === `${BASE}/fake-login.html`);
  if (!stored) throw new Error(`không thấy kết quả lưu kèm URL: ${JSON.stringify(all).slice(0, 200)}`);
  return `${stored.verdict} ${stored.score} (${stored.source}), ${stored.breakdown?.length ?? 0} tín hiệu`;
});

await test("Trang bình thường → không có banner", async () => {
  await page.goto(`${SAFE}/clean.html`);
  await sleep(4000);
  const has = await page.evaluate(() => !!document.getElementById("phishguard-banner-host"));
  if (has) throw new Error("trang thường mà vẫn hiện banner");
  return "không có banner";
});

await test("Trang nhà cái dựng nội dung trễ, không có form → cảnh báo cờ bạc", async () => {
  await page.goto(`${SAFE}/gambling.html`);
  const text = await waitFor(() => page.evaluate(() =>
    document.getElementById("phishguard-banner-host")?.shadowRoot?.textContent), 20000);
  if (!text.includes("cờ bạc")) throw new Error(text);
  return text.slice(-80);
});

await test("Bài báo về triệt phá cờ bạc → không cảnh báo", async () => {
  await page.goto(`${SAFE}/gambling-news.html`);
  await sleep(7000);
  if (await page.evaluate(() => !!document.getElementById("phishguard-banner-host"))) throw new Error("báo nhầm bài báo");
});

await test("Popup: trang có banner nhà cái → nhắc đừng bấm; trang thường → không nhắc", async () => {
  const note = async (path) => {
    const p = await browser.newPage();
    await p.goto(SAFE + path);
    await p.bringToFront();
    const tab = await waitFor(() => worker.evaluate(async (url) => {
      const t = (await chrome.tabs.query({})).find((x) => x.url === url);
      const saved = Object.values(await chrome.storage.session.get(null)).some((v) => v?.url === url);
      return t && saved ? { id: t.id, url: t.url } : null;
    }, SAFE + path), 30000);
    const pop = await browser.newPage();
    await pop.evaluateOnNewDocument((t) => { chrome.tabs.query = async () => [t]; }, tab);
    await pop.goto(`chrome-extension://${extId}/popup.html`);
    try {
      await waitFor(() => pop.$eval("#verdict", (e) => /điểm/.test(e.textContent)), 10000);
      await sleep(800);
      return await pop.$eval("#gamble-info", (e) => (e.classList.contains("hidden") ? "" : e.textContent));
    } finally {
      await pop.close().catch(() => {});
      await p.close();
    }
  };
  const ads = await note("/gamble-ads.html");
  if (!/uk88, yo88\)/.test(ads)) throw new Error(`sai: ${ads}`);
  const clean = await note("/clean.html");
  if (clean) throw new Error(`nhắc nhầm: ${clean}`);
  return ads.slice(0, 60);
});

await test("Rê chuột vào link giả → tooltip cảnh báo", async () => {
  await page.goto(`${SAFE}/hover.html`);
  await page.hover("#bad");
  const text = await waitFor(() => page.evaluate(() =>
    document.getElementById("phishguard-link-tip")?.shadowRoot?.querySelector(".tip")?.textContent), 5000);
  return text.slice(0, 70);
});

await test("Rê chuột vào link thật → không có tooltip", async () => {
  await page.mouse.move(0, 0);
  await sleep(300);
  await page.hover("#good");
  await sleep(1200);
  const has = await page.evaluate(() => !!document.getElementById("phishguard-link-tip"));
  if (has) throw new Error("link thật mà vẫn hiện tooltip");
  return "không có tooltip";
});

await test("Chuyển hướng tới mạng quảng cáo → trang cảnh báo", async () => {
  await page.goto("https://popads.net/").catch(() => {});
  await waitFor(() => page.url().includes("blocked.html"), 10000);
  const title = await page.$eval("#title", (e) => e.textContent);
  return `${new URL(page.url()).hash.slice(0, 30)}…  "${title.trim().slice(0, 40)}"`;
});

await test("Trang cảnh báo hiện đúng URL bị chặn", async () => {
  const shown = await page.$eval("#url", (e) => e.textContent);
  if (!shown.startsWith("https://popads.net")) throw new Error(`hiện sai: ${shown}`);
  return shown;
});

await test("Bấm 'Mở lần này' → được đi tiếp", async () => {
  await page.click("#go");
  await waitFor(() => /^https:\/\/(www\.)?popads\.net/.test(page.url()), 15000);
  return page.url();
});

await test("Popunder mở link affiliate Shopee → cảnh báo affiliate", async () => {
  await page.goto(`${BASE}/ad-redirect.html`);
  const popup = new Promise((r) => browser.once("targetcreated", r));
  await page.click("#affiliate");
  const target = await popup;
  await waitFor(() => target.url().includes("blocked.html"), 10000);
  const p = await target.page();
  // Chờ blocked.js chạy xong (đã điền URL) rồi mới đọc tiêu đề, vì HTML gốc mặc định là "quảng cáo".
  await waitFor(() => p.$eval("#url", (e) => e.textContent.startsWith("http")).catch(() => false));
  const title = await p.$eval("#title", (e) => e.textContent);
  await p.close();
  if (!/affiliate|tiếp thị/i.test(title)) throw new Error(`tiêu đề sai: ${title}`);
  return title.trim();
});

// ---------- Popunder của mạng quảng cáo lạ (không có trong danh sách) ----------
// Tab mới xuất hiện SAU cú bấm (không dùng sự kiện targetcreated: dễ bắt nhầm tab khác).
async function clickOpensTab(p, click) {
  const before = new Set(browser.targets());
  await click();
  return browser.waitForTarget((t) => t.type() === "page" && !before.has(t), { timeout: 8000 });
}
// Đóng mọi tab trừ tab chính. (Không dùng target.page(): Puppeteer treo với tab mở bằng window.open("").)
async function closeOtherTabs() {
  for (const p of await browser.pages()) if (p !== page) await p.close().catch(() => {});
  await page.bringToFront(); // tab nền không được vẽ lại → page.click() chờ mãi
}
async function expectBlocked(target) {
  try {
    await waitFor(() => target.url().includes("blocked.html#pop"), 8000);
    return decodeURIComponent(target.url().split("#pop|")[1] ?? "");
  } finally {
    await closeOtherTabs();
  }
}
async function expectNotBlocked(target) {
  await sleep(2500);
  const url = target.url();
  await closeOtherTabs();
  if (url.includes("blocked.html")) throw new Error(`bị chặn nhầm: ${url}`);
  return url;
}

await test("Bấm nút Play, trang tự mở tab sang web lạ → chặn", async () => {
  await page.goto(`${SAFE}/popunder.html`);
  const target = await clickOpensTab(page, () => page.click("#play"));
  await waitFor(() => target.url().includes("blocked.html#pop"), 8000);
  const p = await target.page();
  await waitFor(() => p.$eval("#title", (e) => /tự bật/.test(e.textContent)).catch(() => false), 5000);
  const title = await p.$eval("#title", (e) => e.textContent.trim());
  return `${title} — ${await expectBlocked(target)}`;
});

await test("Tab mở trống rồi mới gán địa chỉ quảng cáo → chặn", async () => {
  return expectBlocked(await clickOpensTab(page, () => page.click("#blank")));
});

await test("Bấm trúng link trong suốt phủ kín trang → chặn", async () => {
  await page.goto(`${SAFE}/overlay.html`);
  return expectBlocked(await clickOpensTab(page, () => page.mouse.click(300, 200)));
});

await test("Bấm link thật mở tab sang web khác → không chặn", async () => {
  await page.goto(`${SAFE}/popunder.html`);
  return expectNotBlocked(await clickOpensTab(page, () => page.click("#real")));
});

await test("Cửa sổ đăng nhập (window.open có kích thước) → không chặn", async () => {
  return expectNotBlocked(await clickOpensTab(page, () => page.click("#login")));
});

await test("Quảng cáo mở bằng cửa sổ nhỏ (popunder cổ điển) → chặn", async () => {
  await page.goto(`${SAFE}/popunder.html`);
  return expectBlocked(await clickOpensTab(page, () => page.click("#popwin")));
});

await test("Tab-under: bấm Play, chính tab này bị đổi sang web lạ → cảnh báo", async () => {
  await page.goto(`${SAFE}/popunder.html`);
  await page.click("#tabunder");
  await waitFor(() => page.url().includes("blocked.html#tu"), 8000);
  await closeOtherTabs();
  return decodeURIComponent(page.url().split("#tu|")[1] ?? "");
});

await test("Bấm link thật mở ngay tab này sang web khác → không chặn", async () => {
  await page.goto(`${SAFE}/popunder.html`);
  await Promise.all([page.waitForNavigation({ waitUntil: "domcontentloaded" }).catch(() => {}), page.click("#real-same")]);
  await sleep(800);
  if (page.url().includes("blocked.html")) throw new Error(`bị chặn nhầm: ${page.url()}`);
  return page.url();
});

await test("Bấm link xong bấm Back ngay → không bị coi là quảng cáo", async () => {
  await page.goBack({ waitUntil: "domcontentloaded" }).catch(() => {});
  await sleep(800);
  if (page.url().includes("blocked.html")) throw new Error(`bị chặn nhầm: ${page.url()}`);
  return page.url();
});

await test("Gửi form sang web khác → không chặn", async () => {
  await page.goto(`${SAFE}/popunder.html`);
  await Promise.all([page.waitForNavigation({ waitUntil: "domcontentloaded" }).catch(() => {}), page.click("#send")]);
  await sleep(800);
  if (page.url().includes("blocked.html")) throw new Error(`bị chặn nhầm: ${page.url()}`);
  return page.url();
});

await test("URL tự khai utm_medium=popunder (như yo88) → chặn", async () => {
  await page.goto(`${SAFE}/clean.html?a=1&utm_source=nanaproorg&utm_medium=popunder&utm_campaign=cpd`).catch(() => {});
  await waitFor(() => page.url().includes("blocked.html#mk"), 8000);
  return decodeURIComponent(new URL(page.url()).hash).slice(0, 60);
});

await test("Bấm banner quảng cáo utm_medium=banner_popup_400x400 (như net88) → cảnh báo", async () => {
  await page.goto(`${SAFE}/clean.html?a=0a4d&utm_campaign=cpd&utm_source=phim_x&utm_medium=banner_popup_400x400`).catch(() => {});
  await waitFor(() => page.url().includes("blocked.html#mk"), 8000);
  await waitFor(() => page.$eval("#title", (e) => /quảng cáo bật lên/.test(e.textContent)).catch(() => false), 5000);
  return page.$eval("#title", (e) => e.textContent.trim());
});

await test("utm_medium bình thường (popular, email) → không chặn", async () => {
  await page.goto(`${SAFE}/clean.html?utm_medium=popular&utm_source=newsletter`).catch(() => {});
  await sleep(800);
  if (page.url().includes("blocked.html")) throw new Error("bị chặn nhầm");
  return new URL(page.url()).search;
});

await test("Link thường (vnexpress) không bị chặn", async () => {
  await page.goto("https://vnexpress.net/", { waitUntil: "domcontentloaded" }).catch(() => {});
  await sleep(500);
  if (page.url().includes("blocked.html")) throw new Error("bị chặn nhầm");
  return new URL(page.url()).host;
});

await test("Tắt công tắc chặn quảng cáo → không chặn nữa", async () => {
  await worker.evaluate(() => chrome.storage.local.set({ adBlock: false }));
  await waitFor(async () => (await rulesInstalled()) === 0, 5000);
  await page.goto("https://popads.net/", { waitUntil: "domcontentloaded" }).catch(() => {});
  await sleep(500);
  const blocked = page.url().includes("blocked.html");
  await worker.evaluate(() => chrome.storage.local.set({ adBlock: true }));
  await waitFor(rulesInstalled, 5000);
  if (blocked) throw new Error("vẫn bị chặn khi đã tắt");
  return "không chặn khi tắt, bật lại thì luật được cài lại";
});

// ---------- Gmail giả lập: trả HTML có cấu trúc giống Gmail ngay tại mail.google.com để gmail.js chạy ----------
function thread(subject, senderName, senderEmail, body, linkText, href) {
  return `<div class="ha"><h2 class="hP">${subject}</h2></div>
    <div class="gs"><span class="gD" email="${senderEmail}" name="${senderName}">${senderName}</span>
      <div class="a3s">${body} <a href="${href}">${linkText}</a></div></div>`;
}
function fakeGmail(...args) {
  return `<!doctype html><meta charset="utf-8"><body><div style="height:40px">Gmail</div>${thread(...args)}</body>`;
}
const SPOOF_VCB = ["[KHẨN] Tài khoản sẽ bị tạm khóa trong 24 giờ", "Vietcombank", "thongbao@vcb-canhbao.com",
  "Kính gửi quý khách, vui lòng nhập mật khẩu và mã OTP để xác minh.",
  "https://www.vietcombank.com.vn/xac-minh", "https://vcb-xacminh-taikhoan.top/login"];
const REAL_GOOGLE = ["Cảnh báo bảo mật", "Google", "no-reply@accounts.google.com",
  "Chúng tôi phát hiện thấy có một yêu cầu đăng nhập mới vào Tài khoản Google của bạn trên một thiết bị Windows. "
    + "Nếu đây không phải là yêu cầu của bạn, thì chúng tôi sẽ giúp bạn bảo mật tài khoản.",
  "Kiểm tra hoạt động", "https://accounts.google.com/AccountChooser?Email=a.b@gmail.com&continue=x"];
// Giống Gmail thật: ứng dụng một trang đổi DOM liên tục (đồng hồ), mở thư bằng #inbox/<id>, thư đã xem chỉ bị ẩn.
const GMAIL_SPA = `<!doctype html><meta charset="utf-8"><body><div id="clock"></div>
  <div id="list">Hộp thư đến</div>
  <div id="T1" class="thread">${thread(...SPOOF_VCB)}</div>
  <div id="T2" class="thread">${thread(...REAL_GOOGLE)}</div>
  <script>
    setInterval(() => { clock.textContent = Date.now(); }, 100);
    function route() {
      const id = location.hash.split("/")[1];
      document.querySelectorAll(".thread").forEach((t) => { t.style.display = t.id === id ? "" : "none"; });
      list.style.display = id ? "none" : "";
    }
    addEventListener("hashchange", route); route();
  </script></body>`;
async function openFakeGmail(threadId, html) {
  const p = await browser.newPage();
  await p.setRequestInterception(true);
  p.on("request", (r) => (r.url().startsWith("https://mail.google.com/")
    ? r.respond({ status: 200, contentType: "text/html; charset=utf-8", body: html })
    : r.continue()));
  await p.goto(`https://mail.google.com/mail/u/0/#inbox/${threadId}`);
  const box = await waitFor(() => p.evaluate(() => {
    const b = document.querySelector(".phishguard-email-banner")?.shadowRoot?.querySelector(".box");
    return b && !b.classList.contains("loading") ? { cls: b.className, text: b.textContent } : null;
  }), 40000);
  const underSubject = await p.evaluate(() =>
    document.querySelector("h2.hP").parentElement.nextElementSibling?.className === "phishguard-email-banner");
  const all = await worker.evaluate(() => chrome.storage.session.get(null));
  const stored = Object.entries(all).find(([k, v]) => k.startsWith("email:") && v.url?.endsWith(threadId))?.[1];
  await p.close();
  return { box, underSubject, stored };
}

await test("Gmail: email giả ngân hàng → thanh đỏ dưới tiêu đề, popup có kết quả", async () => {
  const { box, underSubject, stored } = await openFakeGmail("FAKEVCB1", fakeGmail(...SPOOF_VCB));
  if (!/phishing|suspicious/.test(box.cls)) throw new Error(`thanh sai: ${box.cls} ${box.text.slice(0, 60)}`);
  if (!underSubject) throw new Error("thanh không nằm dưới tiêu đề");
  if (!stored) throw new Error("popup không có kết quả email");
  return `${stored.result.verdict} ${stored.result.score}; ${box.text.slice(0, 50)}`;
});

// Cần backend có bản này (Render đã deploy, hoặc E2E_API trỏ tới backend ở máy).
await test("Gmail: thư mã đăng nhập thật (Albion) → không kết luận lừa đảo, có mục đã kiểm tra", async () => {
  const { box, stored } = await openFakeGmail("ALBIONALBION0001", fakeGmail("Access from new device", "Albion Online",
    "accounts@albiononline.com", "Are you logging into Albion Online using a new device or from another location? Please "
    + "use the following code to complete the process: VX9CFKA. If you haven't recently tried to log into Albion Online "
    + "from the IPhonePlayer device, please change your password immediately.", "Change password", "https://albiononline.com/account"));
  if (/phishing/.test(box.cls)) throw new Error(box.text);
  if (!/albiononline\.com/.test(box.text) || !stored?.result.checks?.length) throw new Error(`thiếu mục đã kiểm tra: ${box.text}`);
  return `${stored.result.verdict} ${stored.result.score}`;
});

// Gmail vẽ một số thư (vd lời mời Google Drive) trong khung riêng: div.a3s không có chữ.
await test("Gmail: thư nằm trong khung riêng → báo chưa đọc được, không im lặng, không báo an toàn", async () => {
  const html = `<!doctype html><meta charset="utf-8"><body><div class="ha"><h2 class="hP">Thư mục được chia sẻ với bạn</h2></div>
    <div class="gs"><span class="gD" email="drive-shares-dm-noreply@google.com" name="TKCA (thông qua Google Drive)">TKCA</span>
    <div class="ii gt"><div class="a3s"><iframe srcdoc="<p>TKCA đã chia sẻ một thư mục</p>"></iframe></div></div></div></body>`;
  const { box, stored } = await openFakeGmail("DRIVEDRIVEDRIVE1", html);
  if (!/unread/.test(box.cls) || !stored?.result.partial) throw new Error(`${box.cls} ${box.text}`);
  return box.text.slice(0, 90);
});

await test("Gmail: máy chủ bị chặn (429) → chấm link tại máy, link giả ngân hàng vẫn báo đỏ", async () => {
  await worker.evaluate(() => {
    self.realFetch = self.fetch;
    self.fetch = async () => new Response("Just a moment...", { status: 429 });
  });
  try {
    const { box, stored } = await openFakeGmail("OFFLINEOFFLINE01", fakeGmail("test dangerous mail", "Ngọc Bảo",
      "ban@gmail.com", "Xem:", "https://secure-vietcombank-xacminh.top/login", "https://secure-vietcombank-xacminh.top/login"));
    if (!/phishing/.test(box.cls) || stored?.result.source !== "local") throw new Error(`${box.cls} ${box.text}`);
    return box.text.slice(0, 60);
  } finally {
    await worker.evaluate(() => { self.fetch = self.realFetch; });
  }
});

await test("Gmail: thư bảo mật thật của Google → thanh xanh 'đã kiểm tra'", async () => {
  const { box, stored } = await openFakeGmail("FAKEGOOG1", fakeGmail(...REAL_GOOGLE));
  if (!box.cls.includes("safe")) throw new Error(`thanh sai: ${box.cls} ${box.text.slice(0, 80)}`);
  return `${stored?.result.verdict}; ${box.text.slice(0, 50)}`;
});

await test("Gmail: mở thư 1, quay ra, mở thư 2 (không F5) → thư 2 cũng được kiểm tra", async () => {
  const p = await browser.newPage();
  await p.setRequestInterception(true);
  p.on("request", (r) => (r.url().startsWith("https://mail.google.com/")
    ? r.respond({ status: 200, contentType: "text/html; charset=utf-8", body: GMAIL_SPA })
    : r.continue()));
  await p.goto("https://mail.google.com/mail/u/0/#inbox");
  // Thanh đang HIỂN THỊ (Gmail giữ thư cũ ở dạng ẩn).
  const shown = () => p.evaluate(() => {
    const host = [...document.querySelectorAll(".phishguard-email-banner")].find((h) => h.getClientRects().length);
    const b = host?.shadowRoot?.querySelector(".box");
    return b && !b.classList.contains("loading") ? b.className : null;
  });
  const state = () => p.evaluate(() => [...document.querySelectorAll(".phishguard-email-banner")].map((h) =>
    `${h.closest(".thread")?.id}:${h.getClientRects().length ? "hiện" : "ẩn"}:${h.shadowRoot?.querySelector(".box")?.className}`).join(", "));
  let stage = "thư 1";
  try {
    await p.evaluate(() => { location.hash = "#inbox/T1"; });
    const first = await waitFor(shown, 30000);
    await p.evaluate(() => { location.hash = "#inbox"; });
    await sleep(1000);
    stage = "thư 2";
    await p.evaluate(() => { location.hash = "#inbox/T2"; });
    const second = await waitFor(async () => { const c = await shown(); return c?.includes("safe") ? c : null; }, 30000);
    return `thư 1: ${first}; thư 2: ${second}`;
  } catch (e) {
    throw new Error(`${stage}: ${e.message}; các thanh: ${await state()}`);
  } finally {
    await p.close();
  }
});

// ---------- Mã QR ----------
// Trang có 10 mã: ảnh khác tên miền (link lừa đảo), canvas nhỏ (VietQR), PNG nền trong suốt, SVG nằm dưới
// màn hình (phải cuộn mới thấy), và 1 ảnh chứa 6 mã. Bản cũ chỉ đọc ảnh chụp màn hình và dừng ở mã đầu tiên.
const QR_BAD = "https://secure-vietcombank-xacminh.top/login";
const VIETQR = "00020101021238540010A00000072701240006970436011012345678900208QRIBFTTA53037045405500005802VN6304ABCD";
const QRCode = (await import("qrcode")).default;
IMAGES["/img/bad.png"] = await QRCode.toBuffer(QR_BAD, { width: 300, margin: 4 });
// SVG cần kích thước (thư viện qrcode chỉ ghi viewBox).
const qrSvg = (await QRCode.toString("https://www.google.com/", { type: "svg", margin: 2 })).replace("<svg ", '<svg width="180" height="180" ');
PAGES["/qr.html"] = `<!doctype html><meta charset="utf-8"><title>Nhiều mã QR</title>
  <body style="margin:0;padding:20px;font:14px sans-serif">
  <div style="display:flex;gap:30px;align-items:flex-start">
    <img id="bad" src="${BASE}/img/bad.png" width="300" height="300">
    <canvas id="pay" width="110" height="110"></canvas>
    <img id="clear" src="${await QRCode.toDataURL("https://vnexpress.net/", { width: 200, margin: 2, color: { light: "#0000" } })}" width="200">
  </div>
  <div style="height:1600px"></div>
  ${qrSvg}
  <div style="height:200px"></div>
  <canvas id="grid" width="660" height="440"></canvas>
  <script>
    const g = document.getElementById("grid").getContext("2d");
    g.fillStyle = "#fff";
    g.fillRect(0, 0, 660, 440);
    ${JSON.stringify(await Promise.all([1, 2, 3, 4, 5, 6].map((i) => QRCode.toDataURL(`https://example.com/poster-${i}`, { width: 180, margin: 1 }))))}
      .forEach((src, i) => { const m = new Image(); m.onload = () => g.drawImage(m, 30 + (i % 3) * 210, 30 + Math.floor(i / 3) * 210); m.src = src; });
    const im = new Image();
    im.onload = () => document.getElementById("pay").getContext("2d").drawImage(im, 0, 0, 110, 110);
    im.src = ${JSON.stringify(await QRCode.toDataURL(VIETQR, { width: 110, margin: 2 }))};
  </script></body>`;

await test("Popup: quét QR → đọc đủ 10 mã (ngoài màn hình, 6 mã/1 ảnh...)", async () => {
  const qrPage = await browser.newPage();
  await qrPage.setViewport({ width: 900, height: 700 });
  await qrPage.goto(`${SAFE}/qr.html`);
  await qrPage.bringToFront();
  await sleep(500);
  // Popup thật mở khi bấm icon; ở đây mở popup trong cửa sổ riêng và chỉ định cửa sổ cần quét (?win=).
  const winId = await worker.evaluate(async () => (await chrome.tabs.query({ active: true, lastFocusedWindow: true }))[0].windowId);
  const before = new Set(browser.targets());
  await worker.evaluate((id, wid) => chrome.windows.create({ url: `chrome-extension://${id}/popup.html?win=${wid}`, type: "popup", width: 480, height: 600 }), extId, winId);
  const popTarget = await browser.waitForTarget((t) => !before.has(t) && t.url().includes("popup.html"), { timeout: 10000 });
  const pop = await popTarget.page();
  const logs = [];
  pop.on("console", (m) => logs.push(m.text()));
  try {
    await pop.waitForSelector("#scan-qr");
    await pop.click("#scan-qr");
    const out = await waitFor(() => pop.$eval("#qr-result", (e) => {
      const t = e.textContent;
      return /Tìm thấy|Không thấy|Không (quét|đọc)/.test(t) && !/đang kiểm tra|Đang/.test(t) ? t : null;
    }), 45000);
    const want = [/Tìm thấy 10 mã QR/, /poster-1/, /poster-6/, /secure-vietcombank-xacminh\.top/, /Lừa đảo|Đáng ngờ/, /VietQR/, /1234567890/,
      /vnexpress\.net/, /google\.com/];
    const miss = want.filter((r) => !r.test(out));
    if (miss.length) throw new Error(`thiếu ${miss.join(" ")} | ${out.slice(0, 160)} | console: ${logs.join(" / ").slice(0, 200)}`);
    // Mã lừa đảo phải đứng đầu danh sách.
    const first = await pop.$eval(".qr-list .qr-box", (e) => e.textContent);
    if (!/secure-vietcombank/.test(first)) throw new Error(`mã đầu tiên không phải mã lừa đảo: ${first.slice(0, 80)}`);
    return out.replace(/\s+/g, " ").slice(0, 90);
  } finally {
    await pop.close().catch(() => {});
    await qrPage.close();
  }
});

await test("Rê chuột lên mã QR lừa đảo → tooltip cảnh báo", async () => {
  const p = await browser.newPage();
  await p.setViewport({ width: 900, height: 700 });
  await p.goto(`${SAFE}/qr.html`);
  await p.bringToFront();
  await sleep(500);
  const tipText = () => p.evaluate(() => document.getElementById("phishguard-qr-tip")?.shadowRoot?.querySelector(".tip")?.textContent ?? "");
  try {
    const box = await (await p.$("#bad")).boundingBox();
    await p.mouse.move(box.x + 50, box.y + 50);
    await p.mouse.move(box.x + box.width / 2, box.y + box.height / 2, { steps: 5 });
    const t = await waitFor(async () => {
      const s = await tipText();
      return /Lừa đảo|Đáng ngờ/.test(s) ? s : null;
    }, 30000);
    if (!/secure-vietcombank-xacminh\.top/.test(t)) throw new Error(t.slice(0, 100));
    // Rê sang mã VietQR → tooltip đổi sang mô tả chuyển khoản.
    const pay = await (await p.$("#pay")).boundingBox();
    await p.mouse.move(pay.x + pay.width / 2, pay.y + pay.height / 2, { steps: 5 });
    const t2 = await waitFor(async () => {
      const s = await tipText();
      return /VietQR/.test(s) ? s : null;
    }, 10000);
    // Rời khỏi ảnh → tooltip tắt.
    await p.mouse.move(850, 650, { steps: 3 });
    await waitFor(async () => !(await tipText()), 3000);
    return `${t.replace(/\s+/g, " ").slice(0, 50)} | ${t2.slice(0, 40)}`;
  } finally {
    await p.close();
  }
});

await test("Rê chuột lên ảnh thường → không có tooltip", async () => {
  const p = await browser.newPage();
  await p.goto(`${SAFE}/clean.html`);
  await p.bringToFront();
  await p.evaluate(() => {
    const c = document.createElement("canvas");
    c.id = "pic";
    c.width = c.height = 200;
    const ctx = c.getContext("2d");
    ctx.fillStyle = "#4a90d9";
    ctx.fillRect(0, 0, 200, 200);
    ctx.fillStyle = "#fff";
    ctx.fillRect(40, 40, 60, 60);
    document.body.append(c);
  });
  const box = await (await p.$("#pic")).boundingBox();
  await p.mouse.move(box.x + 100, box.y + 100, { steps: 4 });
  await sleep(1500);
  const has = await p.evaluate(() => !!document.getElementById("phishguard-qr-tip"));
  await p.close();
  if (has) throw new Error("hiện tooltip trên ảnh không phải mã QR");
});

// ---------- STK trong mã VietQR bị tố cáo ----------
// Backend thật (Render) có thể chưa có /check-account → giả lập fetch trong service worker.
async function fakeAccountApi(on) {
  await worker.evaluate((enable) => {
    if (!enable) {
      if (globalThis.__realFetch) globalThis.fetch = globalThis.__realFetch;
      return;
    }
    globalThis.__realFetch ??= globalThis.fetch;
    globalThis.__accountReports = [];
    globalThis.fetch = async (url, opts) => {
      const u = String(url);
      if (u.endsWith("/check-account")) {
        return new Response(JSON.stringify({ verdict: "phishing", bank_name: "Vietcombank", reporters: 4,
          reasons: ["Số tài khoản 1234567890 (Vietcombank) nằm trong danh sách lừa đảo đã được quản trị viên xác nhận."] }),
        { headers: { "Content-Type": "application/json" } });
      }
      if (u.endsWith("/report-account")) {
        globalThis.__accountReports.push(JSON.parse(opts.body));
        return new Response("{\"ok\":true}", { headers: { "Content-Type": "application/json" } });
      }
      return globalThis.__realFetch(url, opts);
    };
  }, on);
}

await test("VietQR: STK bị tố cáo → popup báo Lừa đảo, báo STK gửi đúng", async () => {
  await fakeAccountApi(true);
  const qrPage = await browser.newPage();
  await qrPage.setViewport({ width: 900, height: 700 });
  await qrPage.goto(`${SAFE}/qr.html`);
  await qrPage.bringToFront();
  await sleep(500);
  const winId = await worker.evaluate(async () => (await chrome.tabs.query({ active: true, lastFocusedWindow: true }))[0].windowId);
  const before = new Set(browser.targets());
  await worker.evaluate((id, wid) => chrome.windows.create({ url: `chrome-extension://${id}/popup.html?win=${wid}`, type: "popup", width: 480, height: 600 }), extId, winId);
  const pop = await (await browser.waitForTarget((t) => !before.has(t) && t.url().includes("popup.html"), { timeout: 10000 })).page();
  try {
    await pop.waitForSelector("#scan-qr");
    await pop.click("#scan-qr");
    const box = await waitFor(() => pop.evaluate(() => {
      const b = [...document.querySelectorAll(".qr-box")].find((x) => /VietQR/.test(x.textContent));
      return b && /STK bị tố cáo/.test(b.textContent) ? b.textContent : null;
    }), 45000);
    if (!/Lừa đảo/.test(box) || !/Vietcombank/.test(box)) throw new Error(box.slice(0, 120));
    // Báo STK: bấm 2 lần mới gửi.
    const clickReport = () => pop.evaluate(() => [...document.querySelectorAll(".qr-box a")].find((a) => /Báo STK|Bấm lần nữa/.test(a.textContent)).click());
    await clickReport();
    await sleep(300);
    if ((await worker.evaluate(() => globalThis.__accountReports.length)) !== 0) throw new Error("gửi ngay lần bấm đầu");
    await clickReport();
    const sent = await waitFor(() => worker.evaluate(() => globalThis.__accountReports[0] ?? null), 5000);
    if (sent.bank !== "970436" || sent.account !== "1234567890") throw new Error(JSON.stringify(sent));
    return `${box.replace(/\s+/g, " ").slice(0, 60)} | gửi ${sent.bank}/${sent.account}`;
  } finally {
    await pop.close().catch(() => {});
    await qrPage.close();
    await fakeAccountApi(false);
  }
});

await test("VietQR: rê chuột lên mã có STK bị tố cáo → tooltip đỏ", async () => {
  await fakeAccountApi(true);
  const p = await browser.newPage();
  await p.setViewport({ width: 900, height: 700 });
  await p.goto(`${SAFE}/qr.html?acc`); // link khác → không dùng lại kết quả nhớ của test trước
  await p.bringToFront();
  await sleep(500);
  try {
    const pay = await (await p.$("#pay")).boundingBox();
    await p.mouse.move(pay.x + 10, pay.y + 10);
    await p.mouse.move(pay.x + pay.width / 2, pay.y + pay.height / 2, { steps: 4 });
    const t = await waitFor(async () => {
      const s = await p.evaluate(() => document.getElementById("phishguard-qr-tip")?.shadowRoot?.querySelector(".tip")?.textContent ?? "");
      return /STK bị tố cáo/.test(s) ? s : null;
    }, 15000);
    if (!/Đừng chuyển tiền/.test(t)) throw new Error(t.slice(0, 100));
    return t.replace(/\s+/g, " ").slice(0, 70);
  } finally {
    await p.close();
    await fakeAccountApi(false);
  }
});

// ---------- Cảnh báo gõ mật khẩu vào trang lạ ----------
// localhost đóng vai trang thật (người dùng tự thêm vào danh sách bảo vệ), 127.0.0.1 đóng vai trang giả.
PAGES["/pwlogin.html"] = `<!doctype html><meta charset="utf-8"><title>Đăng nhập</title><body style="padding:260px 30px 30px">
  <form id="f" onsubmit="window.sent = (window.sent || 0) + 1; return false">
    <input id="user" value="ngoc"> <input id="pw" type="password"> <button id="go">Đăng nhập</button>
  </form></body>`;
const PW = "MatKhau#2026";
const pwStore = (keys) => worker.evaluate((k) => chrome.storage.local.get(k), keys);
const overlayText = (p) => p.evaluate(() => document.getElementById("phishguard-pw-alert")?.shadowRoot?.querySelector(".card")?.textContent ?? "");
async function typePw(url, value) {
  const p = await browser.newPage();
  await p.goto(url);
  await p.bringToFront();
  await sleep(300);
  await p.type("#pw", value, { delay: 15 });
  await sleep(1200); // chờ băm + so (PBKDF2)
  return p;
}

await test("Mật khẩu: đăng nhập trang được bảo vệ → nhớ mã băm (không lưu mật khẩu)", async () => {
  await worker.evaluate(() => chrome.storage.local.set({ pwSites: ["localhost"], pwEntries: [], pwLens: [], pwAllow: [] }));
  const p = await typePw(`${SAFE}/pwlogin.html`, PW);
  await p.click("#go");
  try {
    const d = await waitFor(async () => {
      const s = await pwStore(["pwEntries", "pwLens"]);
      return s.pwEntries?.length ? s : null;
    }, 8000);
    const e = d.pwEntries[0];
    if (e.label !== "localhost" || e.len !== PW.length) throw new Error(JSON.stringify(e));
    if (JSON.stringify(d).includes(PW)) throw new Error("mật khẩu bị lưu nguyên văn!");
    if (await overlayText(p)) throw new Error("cảnh báo ngay trên trang thật");
    return `${e.label}, độ dài ${e.len}, băm ${e.hash.slice(0, 10)}…`;
  } finally {
    await p.close();
  }
});

await test("Mật khẩu: gõ lại ở trang khác → cảnh báo, xóa ô, chặn gửi form", async () => {
  const p = await typePw(`${BASE}/pwlogin.html`, PW);
  try {
    const t = await waitFor(() => overlayText(p), 8000);
    if (!/trang lạ/.test(t) || !/localhost/.test(t)) throw new Error(t.slice(0, 100));
    const value = await p.$eval("#pw", (e) => e.value);
    if (value) throw new Error(`ô mật khẩu chưa bị xóa: ${value.length} ký tự`);
    await p.evaluate(() => document.getElementById("f").requestSubmit());
    const sent = await p.evaluate(() => window.sent ?? 0);
    if (sent) throw new Error("form vẫn gửi được");
    const { history } = await pwStore("history");
    if (!history?.some((h) => h.kind === "password")) throw new Error("không ghi lịch sử");
    return t.replace(/\s+/g, " ").slice(0, 70);
  } finally {
    await p.close();
  }
});

await test("Mật khẩu: gõ mật khẩu khác (cùng độ dài) → không cảnh báo", async () => {
  const p = await typePw(`${BASE}/pwlogin.html`, "KhacHan#2026");
  const t = await overlayText(p);
  await p.close();
  if (t) throw new Error("cảnh báo nhầm");
});

await test("Mật khẩu: bấm 'Đây là trang của tôi' → không cảnh báo ở trang đó nữa", async () => {
  const p = await typePw(`${BASE}/pwlogin.html`, PW);
  try {
    await waitFor(() => overlayText(p), 8000);
    await p.evaluate(() => document.getElementById("phishguard-pw-alert").shadowRoot.querySelector("button.link").click());
    await sleep(300);
    await p.type("#pw", PW, { delay: 15 });
    await sleep(1200);
    if (await overlayText(p)) throw new Error("vẫn cảnh báo");
    const { pwAllow } = await pwStore("pwAllow");
    if (!pwAllow?.includes("127.0.0.1")) throw new Error(JSON.stringify(pwAllow));
    return `bỏ qua: ${pwAllow.join(", ")}`;
  } finally {
    await p.close();
    await worker.evaluate(() => chrome.storage.local.remove(["pwSites", "pwEntries", "pwLens", "pwAllow"]));
  }
});

// Trang giả lập tại tên miền thật (chặn request, không gửi gì tới trang thật).
async function pwAt(host, password, button) {
  const p = await browser.newPage();
  await p.setRequestInterception(true);
  p.on("request", (r) => (r.isNavigationRequest() ? r.respond({ contentType: "text/html; charset=utf-8",
    // Nội dung thấp xuống: banner cảnh báo của PhishGuard (vd trang *.pages.dev) che mép trên, bấm nút sẽ trúng banner.
    body: `<!doctype html><title>x</title><body style="padding-top:200px">` +
      `<div><input id=pw type=password><button id=eye>Hiện</button><button id=eye2 type=button><svg width=16 height=16></svg></button></div>` +
      `<button id=go>Đăng nhập</button><button id=go2>Vào học ngay →</button>` }) : r.abort()));
  await p.goto(`https://${host}/`);
  await sleep(500);
  await p.type("#pw", password, { delay: 10 });
  await sleep(1000);
  const alert = await overlayText(p);
  if (button) { await p.click(button); await sleep(700); }
  return { p, alert };
}

await test("Mật khẩu: dùng chung cho hai trang chính chủ → không báo; trang giả → báo", async () => {
  await worker.evaluate(() => chrome.storage.local.set({ pwSites: [], pwEntries: [], pwLens: [], pwAllow: [] }));
  for (const host of ["www.facebook.com", "accounts.google.com"]) {
    const { p, alert } = await pwAt(host, PW, "#go");
    await p.close();
    if (alert) throw new Error(`báo nhầm ở ${host}`);
  }
  const { p, alert } = await pwAt("trang-gia-xyz.top", PW);
  await p.close();
  if (!alert) throw new Error("không báo ở trang giả");
});

await test("Mật khẩu: gõ dở rồi bấm 'Hiện', hoặc đăng nhập sai một lần → vẫn nhớ mật khẩu đúng", async () => {
  (await pwAt("www.facebook.com", "go-do-dang", "#eye")).p.close();
  const { pwEntries } = await pwStore("pwEntries");
  if (pwEntries.some((e) => e.len === "go-do-dang".length)) throw new Error("nhớ cả mật khẩu gõ dở");
  (await pwAt("www.facebook.com", "dang-nhap-sai", "#go")).p.close();
  const { p, alert } = await pwAt("trang-gia-xyz.top", PW);
  await p.close();
  if (!alert) throw new Error("quên mật khẩu đúng");
});

await test("Mật khẩu: trang tự thêm, nút ghi 'Vào học ngay' → vẫn nhớ; nút con mắt không chữ → không nhớ", async () => {
  await worker.evaluate(() => chrome.storage.local.set({ pwSites: ["hoc-ielts.pages.dev"], pwEntries: [], pwLens: [], pwAllow: [] }));
  (await pwAt("hoc-ielts.pages.dev", "go-do-con-mat", "#eye2")).p.close();
  (await pwAt("hoc-ielts.pages.dev", PW, "#go2")).p.close();
  const { pwEntries } = await pwStore("pwEntries");
  if (pwEntries.some((e) => e.len === "go-do-con-mat".length)) throw new Error("nhớ cả mật khẩu gõ dở (nút con mắt)");
  if (!pwEntries.some((e) => e.label === "hoc-ielts.pages.dev")) throw new Error("không nhớ mật khẩu khi bấm 'Vào học ngay'");
  const { p, alert } = await pwAt("trang-gia-xyz.top", PW);
  await p.close();
  if (!alert) throw new Error("không báo ở trang khác");
});

await test("Mật khẩu: đang bấm 'Hiện' (ô thành chữ thường) → vẫn nhớ, vẫn báo", async () => {
  await worker.evaluate(() => chrome.storage.local.set({ pwSites: ["hoc-ielts.pages.dev"], pwEntries: [], pwLens: [], pwAllow: [] }));
  // Trang thật: bấm "Hiện" trước rồi mới gõ, xong bấm "Vào học ngay".
  const shown = async (host, button) => {
    const p = await browser.newPage();
    await p.setRequestInterception(true);
    p.on("request", (r) => (r.isNavigationRequest() ? r.respond({ contentType: "text/html; charset=utf-8",
      body: `<!doctype html><title>x</title><body style="padding-top:200px"><div><input id=pw type=password>` +
        `<button id=eye onclick="pw.type = pw.type === 'password' ? 'text' : 'password'">Hiện</button></div>` +
        `<button id=go2>Vào học ngay →</button>` }) : r.abort()));
    await p.goto(`https://${host}/`);
    await sleep(500);
    await p.click("#eye");
    await p.type("#pw", PW, { delay: 10 });
    await sleep(1000);
    const alert = await overlayText(p);
    if (button) { await p.click(button); await sleep(700); }
    await p.close();
    return alert;
  };
  await shown("hoc-ielts.pages.dev", "#go2");
  const { pwEntries } = await pwStore("pwEntries");
  if (!pwEntries.some((e) => e.label === "hoc-ielts.pages.dev")) throw new Error("không nhớ khi đang hiện mật khẩu");
  if (!(await shown("trang-gia-xyz.top"))) throw new Error("không báo khi đang hiện mật khẩu");
});

await test("Mật khẩu: 'trang của tôi' ở a.pages.dev không tắt cảnh báo ở b.pages.dev", async () => {
  const a = await pwAt("a.pages.dev", PW);
  if (!a.alert) throw new Error("không báo ở a.pages.dev");
  await a.p.evaluate(() => document.getElementById("phishguard-pw-alert").shadowRoot.querySelector("button.link").click());
  await sleep(400);
  await a.p.close();
  const again = await pwAt("a.pages.dev", PW);
  await again.p.close();
  const b = await pwAt("b.pages.dev", PW);
  await b.p.close();
  await worker.evaluate(() => chrome.storage.local.remove(["pwSites", "pwEntries", "pwLens", "pwAllow"]));
  if (again.alert || !b.alert) throw new Error(`a: ${!!again.alert}, b: ${!!b.alert}`);
});

// ---------- Nút "Phân tích độ an toàn" ----------
// Popup mở trong tab thường thì "tab hiện tại" là chính nó → giả lập tab đang xem + kết quả quét.
// CHAT_LIVE=1: gọi /chat thật (cần E2E_API trỏ tới backend có /chat); không thì giả lập câu trả lời.
async function explain({ url, verdict = "phishing", status = 200, answer }) {
  const p = await browser.newPage();
  await p.evaluateOnNewDocument((o) => {
    chrome.tabs.query = async () => [{ id: 1, url: o.url, title: "Đăng nhập <b>Ngân hàng</b>" }];
    chrome.scripting.executeScript = async () => [{ result: { hasPasswordField: true, formCount: 1 } }];
    const send = chrome.runtime.sendMessage.bind(chrome.runtime);
    chrome.runtime.sendMessage = async (m) => (m.type === "GET_RESULT"
      ? { verdict: o.verdict, score: 0.9, reasons: ["Lý do thử"], source: "heuristic", url: o.url,
        breakdown: [{ layer: "rule", label: "Lý do thử", points: 0.9 }] } : send(m));
    if (!o.answer && o.status === 200) return;
    const real = globalThis.fetch;
    globalThis.fetch = async (u, opts) => {
      if (!String(u).endsWith("/chat")) return real(u, opts);
      globalThis.__sent = JSON.parse(opts.body);
      return new Response(JSON.stringify(o.answer ?? {}), { status: o.status });
    };
  }, { url, verdict, status, answer });
  await p.goto(`chrome-extension://${extId}/popup.html`);
  await sleep(500);
  const shown = await p.evaluate(() => !document.getElementById("explain-box").classList.contains("hidden"));
  if (!shown) {
    await p.close();
    return { shown };
  }
  await p.click("#explain");
  const r = await waitFor(() => p.evaluate(() => {
    const box = document.getElementById("explain-answer");
    if (!box.textContent || box.querySelector(".wait")) return null;
    return { shown: true, text: box.textContent, html: box.innerHTML, sent: globalThis.__sent, pwned: globalThis.__pwned,
      retry: !document.getElementById("explain").disabled };
  }), 75000);
  if (process.env.SHOT) await p.screenshot({ path: process.env.SHOT, fullPage: true });
  await p.close();
  return r;
}
const PHISH_URL = "https://secure-vietcombank-xacminh.top/login";

await test("Phân tích độ an toàn: hiện câu trả lời dạng chữ, ghi nguồn Gemini", async () => {
  const r = await explain({ url: PHISH_URL,
    answer: { reply: "Đừng nhập mật khẩu. <img src=x onerror='globalThis.__pwned=1'>", source: "gemini", verdict: "phishing" } });
  if (r.sent?.url !== PHISH_URL || r.sent.messages.length !== 1) throw new Error(`gửi sai: ${JSON.stringify(r.sent)}`);
  if (r.html.includes("<img") || r.pwned) throw new Error("câu trả lời bị chèn thành HTML");
  if (!r.text.includes("do Gemini viết") || r.text.includes("chấm lại")) throw new Error(r.text);
});

await test("Phân tích độ an toàn: giải thích điểm, thông tin riêng của trang, AI tắt vẫn hiện", async () => {
  const facts = ["Tên miền chính: secure-vietcombank-xacminh.top"];
  const r = await explain({ url: PHISH_URL, answer: { reply: "Đóng trang.", source: "phishguard", verdict: "phishing", facts } });
  for (const x of ["0,9 trên 1", "+0,9 Luật: Lý do thử", facts[0], "Đăng nhập <b>Ngân hàng</b>", "Nên làm gì", "Đóng trang."]) {
    if (!r.text.includes(x)) throw new Error(`thiếu "${x}": ${r.text}`);
  }
  if (r.sent.page?.hasPasswordField !== true || JSON.stringify(r.sent).includes("Ngân hàng")) throw new Error(JSON.stringify(r.sent));
  const off = await explain({ url: PHISH_URL, answer: { reply: "", source: "none", verdict: "phishing", facts } });
  if (!off.text.includes(facts[0]) || !off.text.includes("tạm nghỉ") || !off.retry) throw new Error(off.text);
});

await test("Phân tích độ an toàn: máy chủ chấm khác popup → báo rõ", async () => {
  const r = await explain({ url: PHISH_URL, answer: { reply: "Chưa thấy dấu hiệu.", source: "phishguard", verdict: "safe" } });
  if (!r.text.includes("chấm lại") || !r.text.includes("nguy hiểm hơn")) throw new Error(r.text);
});

await test("Phân tích độ an toàn: AI tắt / hỏi nhanh → báo và cho bấm lại", async () => {
  const off = await explain({ url: PHISH_URL, status: 503 });
  const fast = await explain({ url: PHISH_URL, status: 429 });
  if (!off.text.includes("tạm nghỉ") || !off.retry) throw new Error(off.text);
  if (!fast.text.includes("hơi nhanh") || !fast.retry) throw new Error(fast.text);
});

await test("Phân tích độ an toàn: không có ở mạng nội bộ, chrome://", async () => {
  for (const url of ["http://192.168.1.1/", "chrome://extensions/"]) {
    if ((await explain({ url })).shown) throw new Error(`hiện nút ở ${url}`);
  }
});

// ---------- Hỏi AI về nội dung trang ----------
await test("Hỏi AI về trang: gửi đúng phần liên quan, không gửi giá trị đã gõ, mở lại vẫn còn đoạn chat", async () => {
  const t = await browser.newPage();
  await t.goto(`${SAFE}/ask.html`);
  const tabId = await worker.evaluate(async () => (await chrome.tabs.query({})).find((x) => x.url?.endsWith("/ask.html")).id);
  const openPopup = async (verdict, answer) => {
    const p = await browser.newPage();
    await p.evaluateOnNewDocument((o) => {
      chrome.tabs.query = async () => [{ id: o.tabId, url: o.url, title: "Trường thử" }];
      const send = chrome.runtime.sendMessage.bind(chrome.runtime);
      chrome.runtime.sendMessage = async (m) => (m.type === "GET_RESULT"
        ? { verdict: o.verdict, score: 0, reasons: [], source: "heuristic", url: o.url } : send(m));
      const real = globalThis.fetch;
      globalThis.fetch = async (u, opts) => {
        if (!String(u).endsWith("/chat")) return real(u, opts);
        globalThis.__sent = JSON.parse(opts.body);
        return new Response(JSON.stringify(o.answer), { status: 200 });
      };
    }, { tabId, url: `${SAFE}/ask.html`, verdict, answer });
    await p.goto(`chrome-extension://${extId}/popup.html`);
    await p.waitForSelector("#ask-box:not(.hidden)", { timeout: 5000 });
    return p;
  };
  const answered = (p, n) => waitFor(() => p.evaluate((k) => document.querySelectorAll(".msg.assistant:not(.wait)").length >= k
    && { text: document.getElementById("ask-log").textContent, sent: globalThis.__sent, img: !!document.querySelector("#ask-log img") }, n), 10000);

  let p = await openPopup("safe", { reply: "15 triệu <img src=x>", source: "phishguard", verdict: "safe", read_page: true });
  await p.type("#ask-input", "Học phí bao nhiêu?");
  await p.keyboard.press("Enter");
  let r = await answered(p, 1);
  const text = r.sent.page.text;
  if (!text.includes("Mỗi kỳ 15 triệu") || text.length > 5000) throw new Error(`thiếu học phí, dài ${text.length}`);
  if (/BI MAT|bi-mat|3612/.test(JSON.stringify(r.sent))) throw new Error("gửi cả dữ liệu riêng tư");
  if (!text.includes("Ô nhập trên trang: Họ và tên, mật khẩu")) throw new Error(text.slice(0, 200));
  if (r.img || r.text.includes("⚠")) throw new Error(r.text);
  await p.close();

  p = await openPopup("phishing", { reply: "Trang nói về học phí.", source: "gemini", verdict: "phishing", read_page: true });
  await p.click("#ask-chips button");
  r = await answered(p, 2); // câu cũ + câu mới
  if (!r.text.includes("15 triệu") || !r.text.includes("đừng tin theo") || !r.text.includes("Gemini")) throw new Error(r.text);
  if (r.sent.messages.length !== 3) throw new Error(JSON.stringify(r.sent.messages));
  await p.close();

  p = await openPopup("safe", { reply: "Câu chung chung", source: "phishguard" }); // máy chủ bản cũ
  await p.click("#ask-chips button");
  r = await answered(p, 3);
  await p.close();
  await t.close();
  if (!r.text.includes("chưa cập nhật")) throw new Error(r.text);
});

if (process.env.CHAT_LIVE) {
  await test("Phân tích độ an toàn: hỏi AI thật", async () => {
    const r = await explain({ url: PHISH_URL });
    if (r.text.includes("tạm nghỉ")) throw new Error(r.text);
    return `\n${r.text}`;
  });
}

await test("Popup mở được, đủ các phần", async () => {
  const p = await browser.newPage();
  await p.goto(`chrome-extension://${extId}/popup.html`);
  await sleep(800);
  const info = await p.evaluate(() => ({
    adToggle: document.getElementById("ad-block")?.checked,
    gmailToggle: document.getElementById("gmail-scan")?.checked,
    qrBtn: !!document.getElementById("scan-qr"),
    qrHover: document.getElementById("qr-hover")?.checked,
    pwGuard: document.getElementById("pw-guard")?.checked,
    history: document.getElementById("history-count")?.textContent,
    adCount: document.getElementById("ad-count")?.textContent,
  }));
  await p.close();
  if (!info.adToggle || !info.gmailToggle || !info.qrBtn || !info.qrHover || !info.pwGuard) throw new Error(JSON.stringify(info));
  return `lịch sử ${info.history} dòng; ${info.adCount}`;
});

await browser.close();
server.close();
const passed = results.filter(Boolean).length;
console.log(`\n${passed}/${results.length} đạt.`);
process.exit(passed === results.length ? 0 : 1);
