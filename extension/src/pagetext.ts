/** Lấy nội dung trang cho khung "Hỏi AI về trang này". Chỉ chạy khi người dùng gửi câu hỏi. */

/** Hộp thư / nhắn tin: chữ trên trang là thư và tin nhắn riêng tư, không gửi đi.
 *  (Email đang mở trong Gmail được phân tích riêng bởi gmail.ts, có công tắc tắt.) */
export const PRIVATE_APPS = new Set([
  "mail.google.com", "outlook.live.com", "outlook.office.com", "outlook.office365.com",
  "mail.yahoo.com", "chat.zalo.me", "web.telegram.org", "www.messenger.com", "web.whatsapp.com",
]);

export interface PageRead {
  title: string;
  lines: string[];
  fields: string[]; // TÊN các ô nhập, không phải giá trị đã gõ
  hasPasswordField: boolean;
  formCount: number;
}

/** Chạy TRONG trang (không dùng được biến bên ngoài hàm). Đọc chữ đang hiển thị, không bao giờ đọc giá trị ô nhập. */
export function readPage(): PageRead {
  const MAX = 60000;
  const main = document.querySelector<HTMLElement>("article, main, [role='main']");
  // Phần chính đứng trước, rồi tới cả trang (menu, chân trang). Dòng lặp lại thì bỏ.
  const raw = `${(main?.innerText ?? "").slice(0, MAX)}\n${(document.body?.innerText ?? "").slice(0, MAX)}`;
  const lines = [...new Set(raw.split("\n").map((l) => l.replace(/\s+/g, " ").trim()).filter((l) => l.length > 1))];
  const fields = new Set<string>();
  const skip = /^(hidden|submit|button|reset|image|checkbox|radio|search)$/;
  for (const el of Array.from(document.querySelectorAll<HTMLInputElement>("input, textarea, select"))) {
    if (skip.test(el.type) || !el.getClientRects().length) continue;
    const name = el.labels?.[0]?.innerText || el.getAttribute("aria-label") || el.getAttribute("placeholder")
      || (el.type === "password" ? "mật khẩu" : el.name) || el.type;
    fields.add(name.replace(/\s+/g, " ").trim().slice(0, 50));
    if (fields.size >= 15) break;
  }
  return {
    title: document.title,
    lines,
    fields: [...fields].filter(Boolean),
    hasPasswordField: document.querySelector("input[type='password']") !== null,
    formCount: document.forms.length,
  };
}

const plain = (s: string) => s.toLowerCase().replace(/đ/g, "d").normalize("NFD").replace(/[\u0300-\u036f]/g, "");
const STOP = new Set(("trang nay web minh ban toi em la gi co khong cua va cho voi cac nhung nao the sao o dau thi ma duoc ve giup "
  + "hay noi dung thong tin tom tat bao nhieu khi trong tren").split(" "));

/** Mô hình chỉ đọc được vài nghìn chữ: giữ phần đầu trang + những dòng liên quan tới câu hỏi nhất, đúng thứ tự trên trang. */
export function pickText(page: PageRead, question: string, limit = 4800): string {
  // Số dài 12–19 chữ số (thẻ ngân hàng, CCCD) thì che ngay trên máy.
  const clean = (s: string) => s.replace(/\d(?:[ .-]?\d){11,18}/g, "[số đã che]").slice(0, 600);
  const head = `Tiêu đề: ${clean(page.title).slice(0, 200)}\nÔ nhập trên trang: ${page.fields.map(clean).join(", ") || "không có"}\n`;
  const lines = page.lines.map(clean);
  const keep = new Set<number>();
  let left = limit - head.length;
  const take = (i: number) => {
    if (keep.has(i) || i < 0 || i >= lines.length || lines[i].length + 1 > left) return;
    keep.add(i);
    left -= lines[i].length + 1;
  };
  for (let i = 0, used = 0; i < lines.length && used < 1500; used += lines[i++].length) take(i);

  const split = (s: string) => new Set(plain(s).split(/[^a-z0-9]+/));
  const words = [...split(question)].filter((w) => w.length > 1 && !STOP.has(w));
  const tokens = lines.map(split);
  // Từ càng hiếm trên trang càng đáng giá.
  const weight = new Map<string, number>(words.map((w) => {
    const n = tokens.filter((t) => t.has(w)).length;
    return [w, n ? Math.log(1 + lines.length / n) : 0];
  }));
  const scored = tokens
    .map((t, i) => ({ i, score: words.reduce((sum, w) => sum + (t.has(w) ? weight.get(w)! : 0), 0) }))
    .filter((x) => x.score > 0)
    .sort((a, b) => b.score - a.score || a.i - b.i)
    .slice(0, 20);
  for (const { i } of scored) [i, i + 1, i + 2, i - 1].forEach(take); // dòng kề: "Học phí", dòng dưới mới là số tiền
  for (let i = 0; i < lines.length && left > 40; i++) take(i);
  return head + [...keep].sort((a, b) => a - b).map((i) => lines[i]).join("\n");
}
