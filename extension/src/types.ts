export interface PageInfo {
  url: string;
  hostname: string;
  protocol: string;
  title: string;
  formCount: number;
  hasPasswordField: boolean;
  linkCount: number;
  externalLinkCount: number;
  textSnippet: string; // chữ hiển thị trên trang (đã cắt ngắn), cho Gemini đọc
  gamblingWords?: string[]; // từ khóa cờ bạc dò được trong trang (chỉ từ khớp, không phải nội dung trang)
  kind?: "page" | "qr" | "manual"; // trang đang mở hay link quét từ mã QR
  collectedAt: number;
}

export interface EmailInfo {
  partial?: boolean; // Gmail vẽ thư trong khung riêng: chỉ đọc được người gửi và tiêu đề
  sender: string; // "Tên <a@b.com>"
  replyTo: string;
  subject: string;
  body: string;
  links: { text: string; href: string }[];
}

export type Verdict = "safe" | "suspicious" | "phishing";

export interface AnalysisResult {
  verdict: Verdict;
  score: number; // 0..1
  reasons: string[];
  source: string;
  url?: string; // trang được chấm (extension tự gắn để popup so với tab hiện tại)
  breakdown?: { layer: string; label: string; points: number }[]; // mỗi lớp góp bao nhiêu điểm
  partial?: boolean; // email: chưa đọc được nội dung thư nên "safe" KHÔNG có nghĩa là an toàn
  checks?: { status: "ok" | "warn" | "info"; text: string }[]; // chỉ có với email: những gì đã kiểm tra
}

/** Câu trả lời của trợ lý AI (POST /chat). */
export interface ChatAnswer {
  reply: string;
  source: "phishguard" | "gemini" | "none"; // none: AI không trả lời được, chỉ có facts
  read_page?: boolean; // đã đọc nội dung trang để trả lời
  facts?: string[]; // thông tin về trang do máy chủ tra ra, không phải AI viết
  verdict?: Verdict | null; // kết luận mà máy chủ dùng để giải thích
}

export interface ChatTurn { role: "user" | "assistant"; content: string }

/** Một dòng trong lịch sử cảnh báo (lưu ở chrome.storage.local, không gửi đi). */
export interface HistoryItem {
  url: string;
  verdict: Verdict;
  score: number;
  kind: "page" | "qr" | "email" | "password";
  at: number;
}

/** Cú bấm gần nhất trong một khung (clicktrack.ts), để nhận ra tab quảng cáo tự bật. */
export interface ClickInfo {
  at: number;
  href: string; // link được bấm ("" nếu bấm vào chỗ không phải link)
  overlay: boolean; // link trong suốt / phủ kín màn hình
  formSubmit: boolean; // bấm nút gửi form (chuyển trang do gửi form là bình thường)
}

/** Kết quả email đang mở trong Gmail, lưu theo tab để popup hiện lại. */
export interface EmailResult {
  url: string; // URL Gmail lúc phân tích (có #id thư)
  subject: string;
  sender: string;
  result: AnalysisResult;
}

/** Số tài khoản trong mã VietQR có bị báo lừa đảo không ("unknown": chưa đủ người báo, KHÔNG phải "an toàn"). */
export interface AccountCheck {
  verdict: "unknown" | "suspicious" | "phishing";
  bank_name: string;
  reporters: number;
  reasons: string[];
}

export interface ReportInfo {
  url: string;
  hostname: string;
  kind: "false_positive" | "phishing";
  note: string;
}

export type ExtMessage =
  | { type: "PAGE_INFO"; payload: PageInfo }
  | { type: "SHOW_WARNING"; result: AnalysisResult }
  | { type: "GET_RESULT"; tabId: number }
  | { type: "ANALYZE_EMAIL"; payload: EmailInfo; pageUrl?: string }
  | { type: "ANALYZE_URL"; url: string; kind: "qr" | "manual" }
  | { type: "PW_SAVE"; password: string } // đăng nhập ở trang được bảo vệ → nhớ mã băm
  | { type: "PW_CHECK"; password: string } // trả về tên trang có mật khẩu trùng, hoặc null
  | { type: "PW_ALLOW" } // "đây là trang của tôi"
  | { type: "PW_LEAVE" }
  | { type: "CHECK_ACCOUNT"; bank: string; account: string } // trả về AccountCheck | null
  | { type: "REPORT_ACCOUNT"; bank: string; account: string; note: string } // trả về boolean
  | { type: "QR_DECODE"; src?: string; dataUrl?: string } // trả về string[]: nội dung các mã QR trong ảnh
  | { type: "REPORT"; payload: ReportInfo }
  | { type: "AD_ALLOW"; url: string; always: boolean }
  | { type: "CLICK"; click: ClickInfo }
  | { type: "GET_EMAIL_RESULT"; tabId: number };
