// Trợ lý chat: hỏi mô hình đã fine-tune qua POST /chat; link trong tin nhắn được quét bằng /analyze (check.js).
// Mô hình chạy ở máy cá nhân nên có lúc tắt: máy chủ hỏi Gemini thay (có ghi nguồn); Gemini cũng hết lượt thì
// dùng câu soạn sẵn theo từ khóa (CHAT_FAQ) và nói rõ điều đó.
// Nội dung soạn sẵn giữ đúng theo FACTS trong training/chat_data/common.py.
const CHAT_LINK_RE = /https?:\/\/[^\s<>"')]+|(?<![@\w.-])(?:[a-z0-9-]+\.)+[a-z]{2,}(?:\/[^\s<>"')]*)?/i;

const chatHistory = []; // chỉ nằm trong tab này, tải lại trang là mất

const CHAT_FAQ = [
  [/\b(da|lo|bi)\b.*(chuyen tien|chuyen khoan|dua otp|cho otp|mat tien)/,
    "Hãy làm ngay:\n• Liên hệ ngân hàng qua số tổng đài in trên thẻ hoặc ứng dụng chính thức để khóa tài khoản/thẻ.\n• Lưu lại tin nhắn, số tài khoản nhận tiền, ảnh chụp màn hình.\n• Báo cơ quan công an nơi gần nhất.\nCẩn thận với người tự nhận “hỗ trợ lấy lại tiền”: đó thường là lừa đảo lần hai."],
  [/\b(da|lo)\b.*(nhap|dien|bam|click)/,
    "Nếu mới bấm link mà chưa nhập gì, hãy đóng trang đó lại và không tải tệp nào về.\nNếu đã nhập mật khẩu vào trang lạ:\n• Đổi ngay mật khẩu của tài khoản đó từ ứng dụng hoặc trang chính thức, và ở mọi nơi dùng chung mật khẩu.\n• Bật xác thực hai lớp, xem lại các thiết bị đăng nhập lạ.\nNếu đó là tài khoản ngân hàng/thẻ, hãy gọi ngân hàng để khóa ngay."],
  [/otp/,
    "Ngân hàng, cơ quan nhà nước và sàn thương mại điện tử không bao giờ xin mật khẩu hay mã OTP qua điện thoại, tin nhắn hoặc đường link. Ai xin OTP thì hãy dừng lại và gọi tổng đài chính thức in trên thẻ để hỏi."],
  [/\bqr\b|quishing/,
    "Phần lớn mã QR thanh toán là thật, rủi ro nằm ở mã bị dán đè hoặc mã lạ dẫn tới trang đăng nhập.\n• Khi chuyển khoản, kiểm tra tên người nhận trong app ngân hàng trước khi xác nhận.\n• Không nhập mật khẩu vào trang mở ra từ mã QR.\nBạn có thể kiểm tra mã ở tab “Mã QR” phía trên."],
  [/e-?mail|gmail|thu dien tu/,
    "Với email đáng ngờ, hãy xem địa chỉ người gửi thật (không chỉ tên hiển thị), link có dẫn đúng trang chính thức không và thư có hối thúc bạn không. Bạn có thể dán thư vào tab “Email” phía trên để kiểm tra."],
  [/sms|tin nhan|zalo|messenger/,
    "Tin nhắn báo khóa tài khoản, trúng thưởng hay giao hàng kèm link đều nên nghi ngờ. Đừng bấm link: hãy tự mở ứng dụng chính thức để xem. Bạn có thể dán tin vào tab “Tin nhắn” phía trên để kiểm tra."],
  [/https|o khoa|ssl/,
    "HTTPS và biểu tượng ổ khóa chỉ cho biết kết nối được mã hóa, không chứng minh trang là thật: hầu hết trang lừa đảo đều có HTTPS. Hãy kiểm tra tên miền phải kết thúc đúng bằng tên chính thức."],
  [/dau tu|viec lam|cong tac vien|lam online/,
    "Nếu bị mời đầu tư hoặc làm việc online rồi yêu cầu nạp tiền: hãy dừng nạp, không đóng thêm bất kỳ “phí/thuế” nào để rút tiền, lưu bằng chứng và báo công an."],
  [/mat khau|2fa|hai lop|hai yeu to/,
    "Dùng mật khẩu dài và khác nhau cho từng tài khoản, bật xác thực hai lớp cho email, mạng xã hội và ngân hàng, và không nhập mật khẩu vào trang mở từ link được gửi tới."],
  [/phishguard|ban (la ai|lam|co the|giup)|chuc nang|lam duoc gi/,
    "Mình là trợ lý của PhishGuard. Lúc AI tạm nghỉ mình vẫn có thể:\n• Kiểm tra link bạn gửi vào khung chat bằng hệ thống phát hiện thật.\n• Trả lời một số câu hỏi về OTP, mã QR, email, tin nhắn, mật khẩu, và việc cần làm khi lỡ bị lừa."],
  [/nhan biet|dau hieu|lua dao|phishing|gia mao/,
    "Dấu hiệu thường gặp:\n• Hối thúc, đe dọa: “khóa tài khoản trong 24h”.\n• Xin mật khẩu, OTP, thông tin thẻ.\n• Tên miền chỉ “có chứa” tên thương hiệu, như shopee-hoantien.vn.\nCách an toàn nhất là tự mở ứng dụng chính thức, không bấm link được gửi tới. Bạn cũng có thể gửi link vào đây để mình kiểm tra."],
  [/^(xin chao|chao|hello|hi|alo)\b/,
    "Chào bạn! Hãy gửi một đường link để mình kiểm tra, hoặc hỏi về OTP, mã QR, email, tin nhắn lừa đảo."],
  [/cam on|thank/,
    "Không có gì! Khi nghi ngờ, cứ gửi link vào đây để kiểm tra nhé."],
];
const CHAT_FALLBACK = "Câu này chưa có câu trả lời soạn sẵn. Bạn thử lại sau, gửi một đường link, hoặc hỏi về OTP, mã QR, email, tin nhắn lừa đảo.";

function chatScripted(text) {
  const plain = text.normalize("NFD").replace(/[\u0300-\u036f]/g, "").replace(/đ/gi, "d").toLowerCase().trim();
  return CHAT_FAQ.find(([re]) => re.test(plain))?.[1] ?? CHAT_FALLBACK;
}

function chatAdd(who, text, color) {
  const bubble = el("div", { class: `chat-msg ${who}` }, text);
  if (color) bubble.style.borderLeft = `4px solid ${color}`;
  $("chat-log").append(bubble);
  // Cuộn tới ĐẦU tin mới: câu trả lời dài thì vẫn thấy dòng kết luận trước.
  $("chat-log").scrollTop = bubble.offsetTop - $("chat-log").offsetTop - 8;
  return bubble;
}

// Quét link bằng hệ thống phát hiện, hiện thẻ kết quả ngay. Trả về true nếu quét được.
async function chatCheckLink(u) {
  const waiting = chatAdd("bot", `Đang kiểm tra ${u.hostname}…`);
  try {
    const r = await checkUrl(u, "manual");
    const reasons = r.reasons.length ? `\n${r.reasons.map((x) => `• ${x}`).join("\n")}` : "";
    waiting.remove();
    chatAdd("bot", `${u.hostname}: ${LABEL[r.verdict]} (mức nguy hiểm ${Math.round(r.score * 100)}%)${reasons}\n${ADVICE[r.verdict]}`, COLOR[r.verdict]);
    return true;
  } catch (err) {
    waiting.remove();
    chatAdd("bot", err.message || "Không kết nối được máy chủ, thử lại sau nhé.");
    return false;
  }
}

// Hỏi AI: mô hình riêng trước, tắt/bận thì máy chủ tự hỏi Gemini. null = cả hai đều không dùng được.
async function chatAskAI(url) {
  try {
    const res = await fetch("/chat", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ messages: chatHistory.slice(-8), url }),
      signal: AbortSignal.timeout(60000),
    });
    if (res.status === 429) return { error: "Bạn hỏi hơi nhanh, đợi một phút rồi hỏi tiếp nhé." };
    return res.ok ? await res.json() : null; // {reply, source}
  } catch {
    return null;
  }
}

async function chatSend(text) {
  text = text.trim();
  if (!text) return;
  chatAdd("user", text);
  chatHistory.push({ role: "user", content: text });
  $("chat-chips").classList.add("hidden"); // nhường chỗ cho câu trả lời
  $("chat-input").value = "";
  $("chat-send").disabled = true;

  const link = text.match(CHAT_LINK_RE);
  const parsed = link && parseUrl(link[0].replace(/[.,;:!?]+$/, ""));
  const u = parsed && /^https?:$/.test(parsed.protocol) ? parsed : null;
  const scanned = u ? await chatCheckLink(u) : false;

  const waiting = chatAdd("bot", "Đang soạn câu trả lời…");
  waiting.classList.add("wait");
  const answer = await chatAskAI(scanned ? u.href : "");
  waiting.remove();
  if (answer?.error) {
    chatHistory.pop();
    chatAdd("bot", answer.error);
  } else if (answer) {
    const bubble = chatAdd("bot", answer.reply);
    if (answer.source === "gemini") bubble.append(el("small", { class: "chat-src" }, "Trả lời bởi Gemini (AI của PhishGuard đang bận hoặc tắt)"));
    chatHistory.push({ role: "assistant", content: answer.reply });
  } else {
    // Không giả làm AI: nói rõ đây là câu soạn sẵn. Link đã có thẻ kết quả ở trên nên chỉ cần báo.
    chatHistory.pop();
    chatAdd("bot", scanned ? "Trợ lý AI đang tạm nghỉ nên chưa giải thích thêm được. Kết quả kiểm tra link ở trên vẫn dùng được."
      : `Trợ lý AI đang tạm nghỉ, đây là câu trả lời soạn sẵn:\n${chatScripted(text)}`);
  }
  $("chat-send").disabled = false;
  $("chat-input").focus();
}

function chatToggle(open) {
  $("chat-panel").classList.toggle("hidden", !open);
  $("chat-open").classList.toggle("hidden", open);
  if (open) $("chat-input").focus();
}

$("chat-open").addEventListener("click", () => chatToggle(true));
$("chat-close").addEventListener("click", () => chatToggle(false));
$("chat-form").addEventListener("submit", (e) => {
  e.preventDefault();
  if (!$("chat-send").disabled) chatSend($("chat-input").value);
});
document.querySelectorAll(".chat-chip").forEach((chip) => {
  chip.addEventListener("click", () => { if (!$("chat-send").disabled) chatSend(chip.textContent); });
});
