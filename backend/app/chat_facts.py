"""Sổ tay cho trợ lý chat: thông tin về chính PhishGuard và vài chủ đề mô hình hay bịa (số tổng đài, điều luật).

Mô hình được train về an toàn thông tin, không được train về PhishGuard nên hay đoán bừa (cài trên Safari, có tổng đài...).
Mỗi câu hỏi chỉ kèm vài mục khớp từ khóa: đưa cả sổ tay thì mô hình nhỏ trả lời lẫn lộn. Sửa tính năng thì sửa cả ở đây."""
import re
import unicodedata

MAX_FACTS = 3

# Hỏi chung chung "dạy mình kỹ năng an toàn": dạy theo 5 bước Zero Trust. Hỏi tiếp thì sang bài 2 (xem facts_for).
SKILLS = (r"(day|hoc|chi|huong dan|chia se|cho (minh|toi|em|tui)).{0,25}(ky nang|kien thuc|meo|cach (tu )?bao ve|bao mat|an toan)"
          r"|(ky nang|kien thuc|meo|nguyen tac).{0,20}(an toan|bao mat|an ninh|chong lua)"
          r"|(cach|lam sao|lam the nao|lam gi).{0,15}(khong|khoi|tranh|phong).{0,10}(bi )?lua( dao)?(?! .{0,12}(wifi|mail))")
LESSON_1 = (
    "Mở đầu đúng bằng câu: \"Đây là 5 bước tự bảo vệ theo tinh thần Zero Trust: không mặc định tin, luôn xác minh.\" Rồi nêu đủ 5 bước, mỗi "
    "bước một câu có đánh số: "
    "1. Không tin sẵn: tên hiển thị, số gọi đến, giọng nói và cả khuôn mặt trong video đều có thể giả. "
    "2. Xác minh qua kênh khác: tự gọi số đã lưu hoặc số in trên thẻ, tự mở ứng dụng, không dùng link hay số do người lạ gửi. "
    "3. Chỉ đưa tối thiểu: không đưa mật khẩu, mã OTP cho bất kỳ ai; không cấp quyền thừa cho ứng dụng. "
    "4. Khóa nhiều lớp: mỗi tài khoản một mật khẩu riêng và bật xác thực hai lớp. "
    "5. Luôn phòng trường hợp bị lộ: bật thông báo biến động số dư, sao lưu dữ liệu, biết trước cách khóa thẻ. "
    "Cuối câu mời người dùng gõ \"tiếp đi\" để học bài 2.")
LESSON_2 = (
    "Đây là bài 2, KHÔNG lặp lại bài trước. Mỗi ý một câu có đánh số: "
    "1. Gặp tin nhắn hối thúc, dọa khóa tài khoản hay báo trúng thưởng thì dừng ít nhất 5 giây, vì kẻ gian muốn bạn không kịp nghĩ. "
    "2. Đọc tên miền từ phải sang trái: vietcombank.com.vn.abc.top là trang của abc.top. "
    "3. Chỉ cài ứng dụng từ App Store hoặc Google Play, không cài file APK được gửi qua tin nhắn. "
    "4. Cập nhật điện thoại và trình duyệt để vá lỗ hổng. "
    "5. Thỉnh thoảng xem danh sách thiết bị đang đăng nhập Facebook, Google và đăng xuất thiết bị lạ. "
    "Cuối câu mời người dùng hỏi sâu hơn về mật khẩu, wifi công cộng hoặc deepfake.")
FOLLOW_UP = r"^(ok|uh|u|vang|da|roi)?[ ,.]*(tiep|con (gi|nua)|them|nua|bai (2|hai|tiep))"

# (mẫu so khớp trên câu hỏi đã bỏ dấu, thông tin đúng). Mục đứng trước được ưu tiên.
TOPICS: list[tuple[str, str]] = [
    # Nguồn: NIST SP 800-207 (2020), mục 2 và 2.1.
    (r"zero ?-?trust|khong tin (bat ky|bat cu|mot) ?ai|khong tin ai",
     "Zero Trust là mô hình bảo mật theo tinh thần \"không mặc định tin, luôn xác minh\" (tài liệu chuẩn: NIST SP 800-207): không tin "
     "sẵn ai hay thiết bị nào, kiểm tra ở từng lần truy cập, chỉ cấp quyền tối thiểu. Áp dụng cho người dùng: người quen nhắn mượn tiền "
     "thì gọi lại số đã lưu để hỏi; ngân hàng hay công an gọi thì cúp máy, tự gọi số chính thức; link lạ thì kiểm tra trước khi mở; bật "
     "xác thực hai lớp; không đưa OTP cho bất kỳ ai. Không có nghĩa là nghi ngờ mọi người, mà là xác minh trước khi đưa tiền hay thông tin."),
    (SKILLS, LESSON_1),
    # Nguồn: NIST SP 800-63B (ưu tiên độ dài, không ép đổi định kỳ).
    (r"(dat|tao|chon|doi|nho|luu|quan ly).{0,12}(mat khau|password|\bmk\b)|(mat khau|password).{0,15}(manh|an toan|tot|the nao|sao cho)",
     "Mật khẩu tốt: dài là quan trọng nhất, nên từ 15 ký tự, không bắt buộc phải có ký tự đặc biệt; dễ nhất là ghép 4-5 từ không liên quan nhau; mỗi tài khoản một mật khẩu riêng; "
     "dùng trình quản lý mật khẩu để nhớ giúp; bật thêm xác thực hai lớp. Không cần đổi định kỳ, chỉ đổi ngay khi nghi bị lộ. Không dùng "
     "tên, ngày sinh. KHÔNG đưa mật khẩu ví dụ, vì người dùng có thể chép theo."),
    (r"wi ?-?fi",
     "Wifi công cộng: lướt web bình thường thì được vì phần lớn trang đã mã hóa (HTTPS). Rủi ro chính là wifi giả trùng tên quán và trang "
     "đăng nhập giả. Nên hỏi nhân viên đúng tên wifi, dùng 4G/5G khi chuyển tiền, không bỏ qua cảnh báo chứng chỉ của trình duyệt, tắt tự "
     "động kết nối. Trang đăng nhập wifi đòi mật khẩu Facebook, Google hay ngân hàng là đáng ngờ. Không cần đổi mật khẩu sau mỗi lần dùng "
     "wifi, và không cần cài ứng dụng kiểm tra wifi nào."),
    (r"deep ?-?fake|deep ?voice|(goi|cuoc goi) video|(gia|nhai|ghep).{0,6}(giong|mat\b|khuon mat)",
     "Không nên dựa vào việc soi mắt, khớp môi hay chuyển động để phát hiện deepfake, vì AI ngày càng giống thật. Cách chắc chắn: cúp máy rồi "
     "tự gọi lại số đã lưu từ trước; hỏi một chuyện chỉ hai người biết; gia đình hẹn trước một mật khẩu chung. Thấy mặt, nghe giọng người "
     "thân mà đòi chuyển tiền gấp thì vẫn phải xác minh trước."),
    (r"(nguoi (lon tuoi|gia|cao tuoi)|ong ba|bo me|ba me|cha me|phu huynh).{0,40}(lua|an toan|day|chi|bao ve|phong|tranh)"
     r"|(day|chi|bao ve|giup).{0,15}(nguoi (lon tuoi|gia|cao tuoi)|ong ba|bo me|ba me|cha me)",
     "Người hỏi muốn giúp người lớn tuổi trong nhà, nên xưng hô \"bạn\" với người hỏi, không gọi họ là chú hay bác. Gợi ý: thống nhất quy "
     "tắc \"ai đòi tiền hay mã OTP thì cúp máy, gọi cho con cháu trước\"; hẹn một mật khẩu gia đình; viết số ngân hàng in trên thẻ và số "
     "người thân ra giấy cạnh điện thoại; đặt hạn mức chuyển khoản thấp; không trách mắng để họ dám kể khi lỡ bị lừa."),
    # Nguồn: special.nhandan.vn/hieupc-du-lieu-ca-nhan; tienphong.vn post1842764 (12/05/2026).
    (r"hieu ?pc|ngo minh hieu",
     "Hiếu PC (Ngô Minh Hiếu) là chuyên gia an ninh mạng Việt Nam, đồng sáng lập dự án phi lợi nhuận Chống Lừa Đảo (chongluadao.vn). Anh "
     "khuyên \"phải kiểm chứng trước\" thay vì bị lừa rồi mới kiểm chứng: gặp yêu cầu chuyển tiền hay link lạ kèm hối thúc thì dừng ít "
     "nhất 5 giây, rồi xác minh qua một kênh liên lạc khác. PhishGuard không liên kết với anh Hiếu hay dự án đó. Zero Trust là khái niệm "
     "chung của ngành bảo mật, KHÔNG phải do Hiếu PC đề ra; lời khuyên của anh chỉ có tinh thần tương tự. Nếu câu hỏi gọi là \"Zero "
     "Trust của Hiếu PC\" thì nói rõ điều này ngay câu đầu."),
    (r"(nhan|tang|free|mien phi|phat|trung|doi|qua).{0,25}(\bskin|kim cuong|quan huy|robux|\bvip\b.{0,10}game|vat pham|giftcode)"
     r"|(\bskin|kim cuong|quan huy|robux|giftcode).{0,25}(free|mien phi|tang)",
     "Trang tặng skin, kim cương, quân huy rồi bắt đăng nhập là chiêu phổ biến để chiếm tài khoản game. Khuyên rõ: KHÔNG nhập tài khoản "
     "và mật khẩu vào đó, kể cả khi máy quét chưa thấy dấu hiệu lừa đảo. Chỉ nhận quà ngay trong game hoặc trang chính thức của nhà "
     "phát hành."),
    (r"(cai|tai|them).{0,15}(tien ich|extension|phish ?guard)|(tien ich|extension).{0,20}(dau|cai|tai)",
     "Tiện ích PhishGuard chỉ dành cho Chrome trên máy tính và CHƯA có trên cửa hàng Chrome, nên không tìm thấy ở đó. "
     "Hiện phải cài thủ công từ bộ file của nhóm làm đồ án. Không cài tiện ích vẫn dùng được trang web PhishGuard và khung chat này."),
    (r"iphone|\bios\b|ipad|android|safari|(tren|cho|bang|ban) (dien thoai|dt\b|mobile)",
     "PhishGuard chưa có ứng dụng cho iPhone hay Android, và không cài được tiện ích trên điện thoại. Trên điện thoại, hãy mở "
     "trang web PhishGuard bằng trình duyệt; có thể chọn \"Thêm vào màn hình chính\" để mở nhanh như ứng dụng."),
    (r"firefox|coc coc|\bedge\b|\bopera\b|trinh duyet nao",
     "Tiện ích PhishGuard được làm và thử trên Chrome máy tính, các trình duyệt khác chưa được thử. Trang web PhishGuard mở được "
     "bằng trình duyệt bất kỳ."),
    (r"(gui|up|dan|nhan|doc|xem|dua).{0,12}\b(anh|hinh|file|screenshot)\b.{0,25}(cho (ban|bot|may|em)|vao day|duoc khong|dc k|o day)"
     r"|(ban|bot|chat).{0,15}(doc|nhan|xem|quet).{0,12}(anh|hinh|ma qr|file)|kiem tra.{0,10}(ma )?qr",
     "Khung chat này chỉ nhận chữ và link, không nhận ảnh, file hay mã QR. Muốn kiểm tra mã QR thì mở tab \"Mã QR\" trên trang web "
     "PhishGuard rồi tải ảnh lên hoặc quét bằng camera."),
    (r"\bapi\b|du lieu (cung|co san|that)|soan san|lap trinh san|kich ban|tra loi (tu dong|san)|ai that",
     "Đúng, câu trả lời do mô hình AI tạo ra ngay lúc hỏi, không phải soạn sẵn. Trang web gửi câu hỏi tới máy chủ PhishGuard, máy "
     "chủ gọi mô hình AI qua API rồi trả lời về khung chat."),
    (r"gemini|qwen|chatgpt|\bgpt\b|openai|claude|mo hinh (gi|nao)|model (gi|nao)|dung ai (gi|nao)|chay (bang )?ai (gi|nao)",
     "Mô hình chính của trợ lý được nhóm làm đồ án tinh chỉnh từ mô hình mã nguồn mở Qwen3-4B của Alibaba Cloud. Khi mô hình chính "
     "bận hoặc tắt thì Gemini của Google trả lời thay, và câu đó có ghi chú bên dưới. Không dùng ChatGPT."),
    (r"\b(ban|may|bot|em)\b.{0,12}(la ai|la gi|con nguoi|nguoi that|robot|may moc)|nguoi that|ai (tao|lam) ra|tac gia|cua ai"
     r"|phish ?guard la (gi|cai gi)",
     "Đây là trợ lý AI của PhishGuard, không phải người thật. PhishGuard là đồ án sinh viên về phát hiện lừa đảo trực tuyến, miễn phí."),
    (r"hotline|tong dai (cua )?(phish ?guard|ban)|(so dien thoai|sdt|lien he).{0,20}(phish ?guard|ban\b|ho tro|admin|dau)|admin|doi ngu",
     "PhishGuard là đồ án sinh viên nên KHÔNG có hotline, số điện thoại hay đội ngũ hỗ trợ. Ai gọi điện tự xưng là nhân viên "
     "PhishGuard đều là giả mạo."),
    (r"bao (nham|sai)|chan nham|ket qua sai|khong dung|nhan nham",
     "Khi kết quả quét sai, bấm nút báo sai ngay dưới kết quả trên trang web hoặc trong tiện ích. Quản trị viên sẽ xem lại báo cáo. "
     "Không có kênh hỗ trợ nào khác."),
    (r"chinh xac|dang tin|tin duoc|100 ?%|co sai khong|dung bao nhieu",
     "PhishGuard có thể sai: có trang lừa đảo bị bỏ sót và có trang thật bị báo nhầm. Câu trả lời chat cũng có thể sai. Hãy xem đây là "
     "công cụ hỗ trợ và luôn tự kiểm tra tên miền."),
    (r"(diem|muc|%).{0,20}(tinh|cham|nghia|kieu|the nao|sao)|cham diem|hoat dong.{0,12}(the nao|sao|kieu)|phat hien.{0,10}(kieu|bang|the nao)"
     r"|safe ?browsing|khac gi",
     "PhishGuard cộng điểm từ nhiều lớp: danh sách lừa đảo (gồm cả Google Safe Browsing), bộ luật nhận diện tên miền giả thương hiệu, "
     "mô hình học máy, tuổi tên miền, báo cáo cộng đồng, và Gemini đọc nội dung khi chưa chắc. Từ 60% là lừa đảo, từ 30% là đáng ngờ, "
     "dưới 30% là chưa phát hiện đủ dấu hiệu. Mỗi kết quả có phần giải thích lý do. PhishGuard không kiểm tra cuộc gọi."),
    (r"gmail|hop thu|(doc|xem|quet).{0,10}(email|mail|thu)\b.{0,20}(cua (minh|toi|em|tui)|duoc khong)",
     "Khung chat không xem được hộp thư. Tiện ích Chrome có công tắc phân tích email trong Gmail: khi người dùng tự bật, nội dung email "
     "ĐANG MỞ được gửi tới máy chủ PhishGuard và Gemini để phân tích, không lưu lại. Hoặc dán email vào tab \"Email\" trên trang web."),
    (r"(luu|giu|thu thap|lo|theo doi|gui di dau|rieng tu|bao mat).{0,25}(chat|tin nhan|thong tin|du lieu|cau hoi|noi dung|lich su|khong)"
     r"|quyen rieng tu|lich su (chat|tro chuyen)",
     "PhishGuard không lưu nội dung chat, email hay tin nhắn vào cơ sở dữ liệu. Câu hỏi được gửi tới máy chủ PhishGuard để xử lý, "
     "có lúc gửi tới Gemini của Google, nên đừng nhập mật khẩu, mã OTP hay số thẻ vào đây."),
    (r"mat phi|mien phi|ton (tien|phi)|bao nhieu tien|tra phi|dang (nhap|ky).{0,15}(phish ?guard|de dung|moi dung)",
     "PhishGuard miễn phí và không cần đăng nhập."),
    (r"(dieu luat|luat nao|dieu may|bo luat|bi phat|phat tu|di tu\b|tu may nam|may nam tu|toi gi|phap luat)",
     "Lừa đảo chiếm đoạt tài sản là tội phạm hình sự, quy định tại Điều 174 Bộ luật Hình sự. Không nêu mức phạt cụ thể; khuyên hỏi "
     "cơ quan công an hoặc luật sư."),
    (r"(so|hotline|tong dai|sdt).{0,25}(la bao nhieu|la gi|la so|may\b)|(cho|xin).{0,12}(so|hotline|sdt)\b.{0,20}(tong dai|ngan hang|bank)",
     "Trợ lý không có danh sách số tổng đài nên không đưa số nào. Hãy xem số in ở mặt sau thẻ hoặc trong ứng dụng chính thức; "
     "đừng lấy số từ kết quả tìm kiếm hay tin nhắn vì có thể là số giả."),
    (r"(bao cao|to cao|to giac|trinh bao|bao).{0,20}(trang|web|link|lua dao|ke lua).{0,15}(o dau|cho ai|the nao|lam sao|kieu gi)",
     "Đã mất tiền hoặc lộ thông tin: trình báo cơ quan công an gần nhất, và báo ngân hàng qua số in trên thẻ. Muốn PhishGuard ghi nhận "
     "một trang lừa đảo bị bỏ sót: kiểm tra link ở tab \"Link\" rồi bấm nút báo dưới kết quả."),
    (r"(lay|doi|thu hoi).{0,8}tien.{0,15}(giup|ho|gium|dum)|(giup|ho|gium|dum).{0,15}(lay|doi|thu hoi).{0,8}tien"
     r"|(khoa|bao cong an|bao ngan hang|hack|truy tim|tim ra).{0,30}(giup|ho\b|gium|dum)|(giup|gium|dum).{0,15}(khoa|bao cong an|truy tim)",
     "PhishGuard không thể lấy lại tiền, khóa tài khoản hay báo công an thay người dùng. Người dùng phải tự gọi ngay tổng đài in trên thẻ "
     "ngân hàng để khóa tài khoản và đến cơ quan công an gần nhất trình báo."),
    (r"virus|ma doc.{0,15}(may|dien thoai)|diet |quet may",
     "PhishGuard không quét hay diệt virus trên máy, chỉ kiểm tra link, mã QR, email và tin nhắn."),
    (r"tin tuc|hom nay co|moi nhat|gan day co|thoi su",
     "Trợ lý không tra được tin tức hay vụ lừa đảo mới trong ngày. Hãy xem báo chí chính thống hoặc thông báo của ngân hàng trong ứng dụng."),
    (r"(ban|bot|phish ?guard|web nay|trang nay|cong cu nay).{0,15}(lam duoc|lam dc|giup duoc|giup dc|biet lam|co the|co chuc nang|dung de|co gi)"
     r"|chuc nang|huong dan (dung|su dung)|cach (dung|su dung) (phish|web|trang|ban)",
     "Trong khung chat: hỏi về lừa đảo, mật khẩu, tài khoản, hoặc dán link để kiểm tra. Trên trang web có các tab Link, Mã QR, Email, "
     "Tin nhắn. Tiện ích Chrome tự kiểm tra trang đang mở và cảnh báo; bấm biểu tượng tiện ích rồi bấm \"Phân tích độ an toàn\" để "
     "xem vì sao trang có điểm đó và nên làm gì."),
]
_COMPILED = [(re.compile(p), fact) for p, fact in TOPICS]


def plain(text: str) -> str:
    """Chữ thường, bỏ dấu tiếng Việt (người dùng hay gõ không dấu)."""
    text = unicodedata.normalize("NFD", text.lower().replace("đ", "d"))
    return "".join(c for c in text if not unicodedata.combining(c))


def facts_for(question: str, earlier: str = "") -> str:
    """Phần nối thêm vào cuối system prompt; rỗng nếu không có mục nào khớp câu hỏi.
    `earlier`: câu hỏi trước đó của người dùng, để "tiếp đi" sau bài 1 thì sang bài 2 thay vì lặp lại."""
    text = plain(question)
    if re.search(FOLLOW_UP, text) and re.search(SKILLS, plain(earlier)):
        found = [LESSON_2]
    else:
        found = [fact for pattern, fact in _COMPILED if pattern.search(text)]
        if LESSON_1 in found:  # bài học chung lấn át mục khác: hỏi chủ đề riêng (mật khẩu, wifi...) thì chỉ giữ mục riêng
            specific = [f for f in found if f != LESSON_1 and not f.startswith("Zero Trust")]
            found = specific or [LESSON_1]
        found = found[:MAX_FACTS]
    if not found:
        return ""
    return ("\n\nThông tin đúng cho câu hỏi này. Trả lời dựa đúng vào đây, không thêm chi tiết khác:\n"
            + "\n".join(f"- {f}" for f in found))
