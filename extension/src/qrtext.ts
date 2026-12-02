// Hiểu nội dung mã QR (không dùng jsQR nên content script nhúng được mà không nặng).

/** Link web trong mã QR. Mã chỉ ghi "www.abc.vn/x" thì camera điện thoại vẫn mở như link → coi là https. */
export function qrUrl(text: string): string | null {
  const t = text.trim();
  if (/^https?:\/\/\S+$/i.test(t)) return t;
  if (/^(www\.)?[a-z0-9-]+(\.[a-z0-9-]+)*\.[a-z]{2,}(:\d+)?([/?#]\S*)?$/i.test(t)) return `https://${t}`;
  return null;
}

/** Tách chuỗi kiểu EMVCo (VietQR): mã 2 số + độ dài 2 số + giá trị. */
function tlv(s: string): Map<string, string> {
  const m = new Map<string, string>();
  let i = 0;
  while (i + 4 <= s.length) {
    const len = Number(s.slice(i + 2, i + 4));
    if (!Number.isInteger(len)) break;
    m.set(s.slice(i, i + 2), s.slice(i + 4, i + 4 + len));
    i += 4 + len;
  }
  return m;
}

export interface VietQr {
  bank: string; // mã BIN ngân hàng (6 số)
  account: string;
  name: string; // tên người nhận (nhiều mã không ghi)
  amount: number;
}

/** Mã chuyển khoản VietQR (chuẩn EMVCo của NAPAS): ngân hàng + số tài khoản nằm trong trường 38. */
export function parseVietQr(text: string): VietQr | null {
  const t = text.trim();
  if (!/^000201/.test(t)) return null;
  const top = tlv(t);
  const acc = tlv(tlv(top.get("38") ?? "").get("01") ?? "");
  const bank = acc.get("00") ?? "";
  const account = acc.get("01") ?? "";
  return {
    bank: /^\d{6}$/.test(bank) ? bank : "",
    account: /^[0-9A-Za-z]{4,19}$/.test(account) ? account : "",
    name: top.get("59") ?? "",
    amount: Number(top.get("54")) || 0,
  };
}

/** Mô tả mã QR không chứa link web (chuyển khoản, Wi-Fi, gọi điện...). */
export function describeQrText(text: string): string {
  const t = text.trim();
  const vq = parseVietQr(t);
  if (vq) {
    const parts: string[] = [];
    if (vq.account) parts.push(`số tài khoản ${vq.account}`);
    if (vq.name) parts.push(`người nhận ${vq.name}`);
    if (vq.amount > 0) parts.push(`số tiền ${vq.amount.toLocaleString("vi-VN")}đ`);
    return `Mã chuyển khoản / thanh toán (VietQR)${parts.length ? `: ${parts.join(", ")}` : ""}. `
      + "Trước khi chuyển, xem kỹ tên người nhận hiện trong app ngân hàng có đúng người/cửa hàng bạn muốn trả không.";
  }
  if (/^WIFI:/i.test(t)) {
    const ssid = /(?:^WIFI:|;)S:((?:\\.|[^;])*)/i.exec(t)?.[1] ?? "";
    return `Mã kết nối Wi-Fi${ssid ? ` "${ssid}"` : ""}. Chỉ kết nối nếu bạn biết rõ mạng này: Wi-Fi lạ có thể bị nghe lén.`;
  }
  if (/^(tel|sms|smsto|mms):/i.test(t)) return "Mã gọi điện / nhắn tin. Xem kỹ số điện thoại; tin nhắn tới đầu số lạ có thể bị tính phí.";
  if (/^mailto:/i.test(t)) return "Mã soạn email. Xem kỹ địa chỉ người nhận trước khi gửi.";
  if (/^[a-z][a-z0-9+.-]*:/i.test(t)) return "Mã mở một ứng dụng trên máy. Chỉ mở nếu bạn tin nguồn của mã này.";
  return "Mã QR không chứa link web. Cẩn thận nếu nó yêu cầu chuyển tiền hoặc kết nối Wi-Fi lạ.";
}
