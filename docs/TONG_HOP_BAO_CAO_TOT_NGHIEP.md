# PhishGuard – Tài liệu tổng hợp để viết báo cáo tốt nghiệp

> Tổng hợp ngày 19/12/2026, cập nhật lần cuối 20/12/2026, từ ghi chú dự án, các báo cáo đánh giá và mã nguồn. Số liệu cũ đã được bỏ hoặc ghi rõ là "bản cũ".

## 0. Hướng dẫn cho người / AI viết báo cáo

- Trình bày theo **mẫu của trường** (gửi kèm). Tài liệu này là nguồn nội dung, không phải bố cục bắt buộc.
- Chỉ dùng số liệu có trong tài liệu này. **Không tự thêm số liệu, trích dẫn hay tài liệu tham khảo.** Thiếu thì ghi `[CẦN BỔ SUNG]`.
- Giữ nguyên các câu nêu hạn chế và điều kiện đo. Không viết thành kết luận mạnh hơn số liệu.
- Chỗ ghi `[ĐIỀN]` là thông tin sinh viên tự điền. Chỗ ghi `[HÌNH]` là nơi chèn ảnh (danh sách ở mục 13).
- Mô hình tên miền **đang dùng là XGBoost**; Logistic Regression là bản cũ, chỉ để so sánh. Trợ lý chat **đang dùng mô hình fine-tune thật**, không còn là bản trả lời soạn sẵn.

**Thông tin chung**

| Mục | Nội dung |
|---|---|
| Đề tài | Nghiên cứu và xây dựng hệ thống phát hiện Email Phishing, Web Phishing và Quishing dựa trên Machine Learning kết hợp mô hình Gemini `[ĐIỀN: kiểm tra lại tên đề tài tốt nghiệp chính thức]` |
| Sản phẩm | PhishGuard |
| Sinh viên | Nguyễn Văn Bảo Ngọc – MSSV 2224802010858 – Lớp D22CNTT02 – Niên khóa 2022–2027 |
| Giảng viên hướng dẫn | `[ĐIỀN]` |
| Địa chỉ chạy thật | https://phishguard-backend-g3w0.onrender.com |

---

## 1. Mở đầu

**Lý do chọn đề tài**
- Các hình thức lừa đảo trực tuyến thường gặp ở Việt Nam: trang giả ngân hàng, giả sàn thương mại điện tử, tin nhắn SMS/Zalo giả mạo, email đòi mã OTP, mã QR độc hại (quishing), mã QR chuyển khoản bị dán đè. `[CẦN BỔ SUNG: số liệu thống kê có nguồn]`
- Người dùng phổ thông khó nhận ra tên miền nhái (`vietcornbank`, `faceb00k`, `netfllx`) hoặc link rút gọn che đích thật.
- Danh sách đen bỏ sót trang mới tạo. Chỉ dùng một mô hình AI thì chậm, tốn hạn mức và có thể bị nội dung trang "ra lệnh" (prompt injection).

**Mục tiêu**
1. Xây dựng hệ thống nhiều lớp: danh sách → tình báo mối đe dọa → bộ luật → học máy → mô hình ngôn ngữ lớn.
2. Kết quả giải thích được: mỗi lớp góp bao nhiêu điểm.
3. Chạy thật trên Internet, đánh giá trên dữ liệu công khai.
4. Trợ lý chat tiếng Việt về an toàn thông tin, dùng mô hình tự fine-tune.

**Đối tượng và phạm vi:** trang web, email, tin nhắn, mã QR (cả mã chuyển khoản VietQR). Sản phẩm gồm tiện ích Chrome, API, trang web kiểm tra, trang quản trị và trợ lý chat.

**Nguyên tắc thiết kế:** ưu tiên **không chặn nhầm** trang thật hơn là bắt hết trang lừa đảo, vì chặn nhầm làm người dùng mất niềm tin và tắt công cụ.

---

## 2. Cơ sở lý thuyết (các chủ đề cần trình bày)

| Chủ đề | Liên hệ với đề tài |
|---|---|
| Phishing, smishing, quishing; giả mạo thương hiệu, tên miền na ná, punycode | Cơ sở của bộ luật |
| Học máy có giám sát: Logistic Regression, Random Forest, Gradient Boosting, XGBoost | Mô hình tên miền và email |
| Đặc trưng n-gram ký tự; chia train / validation / test | Cách biểu diễn tên miền, chọn ngưỡng |
| Accuracy, Precision, Recall, F1, ROC-AUC, FPR | FPR (tỉ lệ chặn nhầm) là chỉ số được ưu tiên |
| Giải thích mô hình (SHAP, Saabas) | Lý do hiển thị cho người dùng |
| Mô hình ngôn ngữ lớn, prompt injection, ảo giác | Gemini và trợ lý chat |
| Fine-tune LoRA / QLoRA, lượng tử hóa 4-bit, định dạng GGUF | Huấn luyện và chạy trợ lý trên máy cá nhân |
| Zero Trust (NIST SP 800-207) | Nội dung hướng dẫn người dùng trong trợ lý |
| Chuẩn EMVCo / VietQR | Đọc số tài khoản trong mã chuyển khoản |

---

## 3. Công nghệ sử dụng

| Hạng mục | Công nghệ |
|---|---|
| Backend | Python, FastAPI 0.146, Uvicorn, Pydantic, pymongo |
| Cơ sở dữ liệu | MongoDB Atlas (gói M0 miễn phí) |
| Học máy | scikit-learn, XGBoost; mô hình xuất ra JSON, chấm bằng Python thuần trên server |
| Mô hình ngôn ngữ | Google Gemini `gemini-flash-lite-latest`; Qwen3-4B-Instruct-2507 fine-tune bằng Unsloth + QLoRA |
| Chạy mô hình chat | LM Studio (llama.cpp, Vulkan), card AMD RX 580 8 GB; Cloudflare Tunnel |
| Huấn luyện | Kaggle (GPU Tesla T4), vLLM |
| Tiện ích trình duyệt | Chrome Extension Manifest V3, TypeScript, esbuild, jsQR |
| Giao diện web | HTML/CSS/JavaScript, Chart.js, PWA |
| Tình báo mối đe dọa | Google Safe Browsing, OpenPhish, RDAP, Tranco top 10.000 |
| Triển khai, CI | Render (gói Free, Singapore), GitHub, GitHub Actions |
| Kiểm thử | pytest, Puppeteer |

---

## 4. Phân tích và thiết kế hệ thống

### 4.1. Kiến trúc tổng thể

```
Người dùng
 ├─ Tiện ích Chrome (trang web, link, mã QR, Gmail, mật khẩu)
 └─ Trang web PhishGuard (link, mã QR, email, tin nhắn, trợ lý chat)
        │ HTTPS
        ▼
Backend FastAPI (Render) ── MongoDB Atlas
        ├─ Google Safe Browsing, OpenPhish, RDAP
        ├─ Gemini (đọc nội dung khi cần, dự phòng cho trợ lý chat)
        └─ Cloudflare Tunnel → cổng gác → LM Studio (mô hình fine-tune, máy cá nhân)
```

### 4.2. Tác nhân và chức năng

| Tác nhân | Chức năng |
|---|---|
| Người dùng web | Kiểm tra link, mã QR (ảnh, dán, camera), email (dán hoặc file `.eml`), tin nhắn; hỏi trợ lý; báo kết quả sai; báo số tài khoản lừa đảo |
| Người dùng tiện ích | Tự động kiểm tra trang đang mở, link, mã QR, email trong Gmail; bảo vệ mật khẩu; chặn quảng cáo cưỡng ép; xem lịch sử; phân tích độ an toàn và hỏi AI về nội dung trang |
| Quản trị viên | Xem thống kê, duyệt báo cáo, quản lý danh sách đen / trắng, xác nhận số tài khoản lừa đảo, cập nhật OpenPhish |

### 4.3. Luồng phát hiện một URL

0. Link rút gọn (bit.ly, t.co…) và mã QR động được mở ra lấy **đích thật** trước, có chống SSRF.
1. **Danh sách đen** (tự cập nhật từ OpenPhish) → lừa đảo ngay.
2. **Danh sách trắng** → an toàn ngay. **Bộ nhớ đệm** 24 giờ. Ba truy vấn này chạy song song.
3. **Google Safe Browsing** đánh dấu → lừa đảo ngay.
4. **Bộ luật** cộng điểm theo dấu hiệu:

| Dấu hiệu | Điểm |
|---|---|
| Không dùng HTTPS | +0,2 |
| Địa chỉ là IP | +0,4 |
| URL có ký tự `@` | +0,3 |
| Tên miền dài hơn 40 ký tự hoặc có từ 3 dấu gạch ngang | +0,2 |
| Punycode | +0,3 |
| Có ô mật khẩu trên kết nối không mã hóa | +0,4 |
| Chứa tên thương hiệu (38 tên) nhưng không phải tên miền chính thức, hoặc tên miền na ná thương hiệu | +0,4 |
| Đuôi tên miền hay bị lạm dụng (`.top`, `.xyz`…) | +0,2 |
| Từ dụ đăng nhập / xác minh trong tên miền | +0,2 |
| Trang cờ bạc / cá cược (theo tên miền hoặc từ khóa trên trang) | +0,35 |

5. **Mô hình XGBoost** cộng tối đa 0,3. **Báo cáo cộng đồng** (từ 3 người khác nhau trong 30 ngày) +0,3. **Tuổi tên miền** dưới 14 ngày +0,3, dưới 90 ngày +0,15.
6. **Gemini** đọc nội dung khi điểm còn dưới 0,6 và trang có form hoặc điểm từ 0,2. **Kết luận nặng hơn thắng**: AI chỉ được nâng mức cảnh báo, không được hạ kết luận của bộ luật.

**Ngưỡng:** từ 0,6 là **lừa đảo**; từ 0,3 là **đáng ngờ**; còn lại **an toàn**. Mỗi kết quả kèm bảng đóng góp điểm của từng lớp.

### 4.4. Luồng phát hiện email và tin nhắn

- Luật: tên hiển thị mạo danh thương hiệu; Reply-To khác người gửi; chữ hiển thị một tên miền nhưng link trỏ nơi khác; link đáng ngờ; lời lẽ hối thúc, đòi OTP, trúng thưởng (có từ khóa tiếng Việt).
- Mô hình học máy văn bản cộng tối đa 0,3. Mô hình chỉ có dữ liệu tiếng Anh nên **bỏ qua văn bản tiếng Việt có dấu**; phần này do luật và Gemini xử lý.
- Thư từ tên miền chính chủ và link sạch được coi là an toàn ngay (dựa vào cơ chế DMARC của hộp thư).

### 4.5. Mã QR và tra số tài khoản

- Mã QR được giải mã ngay trên trình duyệt, link trong mã đi qua toàn bộ luồng URL. Tiện ích đọc được nhiều mã cùng lúc, cả mã nằm ngoài phần đang thấy.
- Mã chuyển khoản **VietQR**: đọc mã ngân hàng (BIN) và số tài khoản, tra danh sách bị tố cáo.

| Điều kiện | Kết quả |
|---|---|
| Quản trị viên đã xác nhận | Lừa đảo |
| Từ 3 người khác nhau báo trong 90 ngày | Đáng ngờ |
| Còn lại | "Chưa bị báo" – **không** gọi là an toàn |

- Tra theo cặp ngân hàng + số tài khoản. Hiện tên được 30 ngân hàng, ngân hàng khác hiện mã BIN. Hệ thống không kết nối ngân hàng nên không biết tên chủ tài khoản.

### 4.6. Cơ sở dữ liệu (MongoDB)

| Collection | Nội dung |
|---|---|
| `whitelist`, `blacklist` | Tên miền tin cậy / độc hại, kèm nguồn |
| `cache` | Kết quả đã chấm, giữ 24 giờ, có phiên bản cách chấm |
| `events` | Lượt kiểm tra để thống kê; không lưu URL đầy đủ |
| `reports` | Báo cáo kết quả sai |
| `account_reports`, `scam_accounts` | Số tài khoản bị báo / đã xác nhận lừa đảo |
| `meta` | Dữ liệu vận hành của việc cập nhật danh sách |
| `runtime` | Địa chỉ mô hình chat đang chạy |

### 4.7. API chính

| Endpoint | Chức năng |
|---|---|
| `POST /analyze` | Kiểm tra trang / URL / link trong mã QR |
| `POST /analyze-email` | Kiểm tra email hoặc tin nhắn |
| `POST /predict-url` | Chỉ chạy mô hình học máy, để so sánh |
| `POST /chat` | Trợ lý AI: hỏi đáp chung, phân tích độ an toàn của trang, hỏi về nội dung trang |
| `POST /check-account`, `POST /report-account` | Tra / báo số tài khoản |
| `POST /report` | Báo kết quả sai |
| `/admin/*` | Thống kê, báo cáo, danh sách, số tài khoản (cần mã quản trị) |
| `GET /health`, `/docs`, `/public-stats` | Trạng thái, tài liệu API, số liệu tổng |

---

## 5. Chức năng đã xây dựng

### 5.1. Tiện ích Chrome (bản 0.4.0)

- Tự kiểm tra trang đang mở, banner đỏ / cam; bộ luật trên máy vẫn chạy khi mất kết nối server.
- Rê chuột lên link: cảnh báo ngay, chấm hoàn toàn trên máy. Rê chuột lên mã QR: cho biết mã dẫn tới đâu.
- Quét mọi mã QR trên trang, sắp mã nguy hiểm lên đầu; tra số tài khoản trong mã VietQR.
- Phân tích email đang mở trong Gmail, hiện kết quả ngay dưới tiêu đề.
- **Cảnh báo gõ mật khẩu vào trang lạ** (ý tưởng từ Password Alert của Google): khi đăng nhập ở trang chính chủ hoặc trang người dùng tự thêm, tiện ích lưu mã băm PBKDF2-SHA256 100.000 vòng kèm muối ngẫu nhiên, không lưu và không gửi mật khẩu. Gõ lại mật khẩu đó ở trang khác thì xóa ô nhập, chặn gửi form và cảnh báo.
- Chặn chuyển hướng sang mạng quảng cáo popunder, tab tự bật, tab-under; cảnh báo link affiliate bị ép mở.
- Nút "Phân tích độ an toàn" giải thích điểm, thông tin của trang và lời khuyên từ trợ lý AI; báo kết quả sai; lịch sử 30 cảnh báo gần nhất lưu trên máy.
- **Hỏi AI về trang này:** tóm tắt trang, cho biết trang đòi nhập gì, trả lời câu hỏi từ nội dung trang đang mở (chi tiết ở 8.4).
- Popup có hai tab "Trang này" / "Cài đặt", thanh mức nguy hiểm và chế độ tối.

- Nhận biết trang cờ bạc: tiện ích dò chữ và chữ thay thế của ảnh ngay trong trình duyệt, chỉ gửi những từ khóa khớp; kết luận là "đáng ngờ", không phải "lừa đảo".
- Popup báo khi người dùng đến trang qua quảng cáo trả tiền (chỉ thông báo, không chặn).

### 5.2. Trang web
- Trang kiểm tra 4 tab: Link, Mã QR, Email, Tin nhắn; cài được như ứng dụng (PWA), quét QR bằng camera.
- Trợ lý chat; trang giới thiệu `/about` có số liệu đánh giá; trang quản trị `/dashboard`.

- **Dạy kỹ năng an toàn trong chat:** hỏi "dạy mình kỹ năng an toàn" thì có bài 1 (5 bước theo tinh thần Zero Trust), gõ "tiếp đi" để sang bài 2; có thêm chủ đề mật khẩu, wifi công cộng, deepfake, bảo vệ người lớn tuổi. Đây là nội dung viết sẵn trong sổ tay, mô hình diễn đạt lại, **không phải** kiến thức học được khi fine-tune.
- Nhiều khóa Gemini: khóa hết hạn mức thì tạm nghỉ và tự chuyển sang khóa sau.

### 5.3. Bảo mật và quyền riêng tư
- Khóa API để trong biến môi trường, không đưa lên Git. Giới hạn 30 lượt kiểm tra và 10 câu chat mỗi phút cho một IP.
- Chống prompt injection: nội dung trang / email được bọc trong thẻ dữ liệu không tin cậy; trang không tự đóng được thẻ; AI không hạ được mức cảnh báo.
- Chỉ gửi chữ trên trang khi trang có form hoặc khi người dùng tự hỏi AI về trang; không gửi nội dung trang hộp thư / nhắn tin. Trang an toàn người dùng tự mở chỉ được đếm, không lưu tên miền. Người báo cáo lưu bằng mã băm IP. Không lưu lịch sử chat vào cơ sở dữ liệu.
- Banner dùng Shadow DOM và `textContent` để trang độc không chèn được mã.

---

### 5.4. Cài đặt và điều kiện vận hành

**Cài đặt**
- Backend: Python 3.12, cài `requirements.txt`, khai báo biến môi trường theo `.env.example`, chạy bằng Uvicorn. Render tự triển khai khi có commit mới trên `main`.
- Tiện ích: `npm install`, `npm run build`, rồi nạp thư mục `extension/dist` ở `chrome://extensions` (chế độ nhà phát triển).
- Trang web: mở bằng trình duyệt bất kỳ, không cần cài.

**Chức năng nào cần bật gì**

| Chức năng | Điều kiện |
|---|---|
| Kiểm tra trang, link, quét và rê chuột lên mã QR, chặn quảng cáo, Gmail | Bật sẵn khi cài tiện ích, tắt được trong popup (trừ kiểm tra trang và link). Cần server hoạt động để có kết quả đầy đủ; mất server thì trang web được chấm bằng luật trên máy |
| Cảnh báo gõ mật khẩu | Bật sẵn, nhưng phải **đăng nhập một lần** ở trang cần bảo vệ; trang ngoài danh sách thương hiệu phải tự thêm trong popup |
| Trợ lý chat, "Phân tích độ an toàn", "Hỏi AI về trang này" | Máy cá nhân chạy `chay_ai.bat`; không chạy thì dùng Gemini |
| Gemini đọc nội dung trang / email | Cần khóa Gemini còn hạn mức; hết thì dùng luật và học máy |
| Google Safe Browsing | Cần khóa riêng. Đã kiểm tra trên Render ngày 20/12/2026 bằng trang thử của Google: lớp này hoạt động |
| Tra số tài khoản ra "đáng ngờ" / "lừa đảo" | Phải có người báo hoặc quản trị viên xác nhận trước |
| Trang quản trị | Cần mã quản trị |

---

## 6. Mô hình phát hiện tên miền lừa đảo

### 6.1. Dữ liệu
- **PhiUSIIL Phishing URL Dataset** (UCI, 2024), khoảng 235 nghìn URL.
- **Vấn đề phát hiện được:** 100% URL hợp lệ có dạng `https://www.<tên miền>` và không có đường dẫn. Huấn luyện trên URL đầy đủ thì mô hình chỉ học mẹo này và đạt gần 100% một cách vô nghĩa → **chỉ dùng tên miền**.
- Làm sạch: lấy tên máy, bỏ `www.`, bỏ dòng không hợp lệ, bỏ tên miền có hai nhãn mâu thuẫn, bỏ trùng → **219.036 tên miền** (84.244 lừa đảo, 134.792 hợp lệ).
- Chia 80/20 phân tầng, `random_state=42`; tách 10% của train làm validation: huấn luyện 157.705, validation 17.523, **test 43.808**.

### 6.2. Mô hình
- XGBoost, 600 cây, sâu tối đa 8, learning rate 0,1. Đặc trưng: 40.000 cụm n-gram 3–5 ký tự và 18 đặc trưng tự thiết kế.
- Ngưỡng cộng điểm 0,80 chọn trên **validation** (Recall 0,659, FPR 0,473%), không chọn trên test.
- Server chấm bằng Python thuần: khoảng 17 MB RAM so với khoảng 130 MB nếu cài thư viện xgboost; lệch tối đa 7,2 × 10⁻⁷ trên 3.000 tên miền; 1,25 ms mỗi tên miền.

### 6.3. Kết quả trên tập test (43.808 tên miền)

**Từng mô hình đứng riêng (ngưỡng 0,5)**

| Mô hình | Accuracy | Precision | Recall | F1 | ROC-AUC | FPR |
|---|---|---|---|---|---|---|
| Logistic Regression (n-gram) – bản cũ | 0,867 | 0,877 | 0,760 | 0,814 | 0,912 | 6,7% |
| Random Forest (18 đặc trưng) | 0,845 | 0,904 | 0,670 | 0,769 | 0,850 | 4,5% |
| XGBoost (18 đặc trưng) | 0,851 | 0,928 | 0,665 | 0,775 | 0,858 | 3,2% |
| **XGBoost (n-gram + 18 đặc trưng) – đang dùng** | **0,881** | **0,954** | **0,724** | **0,824** | **0,921** | **2,2%** |

**Trong luồng chấm thật (bộ luật + điểm cộng học máy, ngưỡng "đáng ngờ" 0,3)**

| Phương pháp | Accuracy | Precision | Recall | F1 | ROC-AUC | FPR |
|---|---|---|---|---|---|---|
| Chỉ bộ luật | 0,626 | 0,975 | 0,028 | 0,054 | 0,612 | 0,0% |
| Luật + Logistic Regression – bản cũ | 0,858 | 0,986 | 0,641 | 0,777 | 0,847 | 0,6% |
| **Luật + XGBoost – đang dùng** | **0,866** | **0,991** | **0,656** | **0,790** | 0,837 | **0,4%** |

**Nhận xét:** bộ luật gần như không chặn nhầm nhưng bỏ sót nhiều. Học máy bắt được nhiều hơn nhưng chặn nhầm 2,2% nếu đứng một mình. Khi học máy chỉ là điểm cộng tối đa 0,3, Recall tăng từ 0,028 lên 0,656 mà chặn nhầm là 0,4%. ROC-AUC của luồng kết hợp giảm nhẹ so với bản cũ (0,847 → 0,837). Recall 0,656 nghĩa là khoảng một phần ba trang lừa đảo lọt qua nếu **chỉ nhìn tên miền**; khi chạy thật còn các lớp OpenPhish, Safe Browsing, tuổi tên miền và Gemini, nhưng **chưa đo** mức cải thiện của toàn hệ thống.

### 6.4. So sánh với Gemini (59 tên miền, cân bằng hai nhãn; dùng mô hình Logistic Regression cũ)

| Phương pháp | Accuracy | Precision | Recall | F1 | FPR |
|---|---|---|---|---|---|
| Học máy n-gram (bản cũ) | 0,797 | 0,909 | 0,667 | 0,769 | 6,9% |
| Gemini (chỉ xem URL) | 0,797 | 0,950 | 0,633 | 0,760 | 3,4% |

Thời gian: 0,033 ms mỗi tên miền so với trung bình 2.644 ms mỗi lần gọi Gemini (gồm cả thời gian chờ hạn mức), tức nhanh hơn khoảng 80.000 lần. Mẫu nhỏ nên chỉ mang tính tham khảo; chưa so sánh lại với XGBoost.

### 6.5. Giải thích kết quả

| Tên miền | Xác suất | Lý do mạnh nhất |
|---|---|---|
| `secure-vietcombank-xacminh.top` | 100% | Đuôi hay bị lạm dụng; chứa tên thương hiệu; chứa từ dụ xác minh |
| `paypal-login.firebaseapp.com` | 100% | Nền tảng tạo web miễn phí; nhiều phần cách bởi dấu chấm; tên miền dài |
| `shopee-sale.vn` | 94% | Chứa tên thương hiệu; cụm "shope"; nhiều dấu gạch ngang |
| `tdmu.edu.vn` | 14% | Dưới ngưỡng, không cộng điểm |

### 6.6. Rà soát báo nhầm

- **Lần 3 (20/12/2026):** xem `BAO_CAO_CAI_TIEN_PHAT_HIEN.md` (số đo mới nhất, thay cho các số liệu cũ về báo nhầm dưới đây).

- **Lần 1 (bộ mẫu tự dựng theo cách các hãng gửi thư):** trước khi sửa 12/22 email và 14/23 tên miền hợp lệ bị báo nhầm; sau khi sửa không còn ca nào, vẫn bắt đủ 13/13 email và 10/10 tên miền lừa đảo. Bộ mẫu nay có 87 ca, chạy như test tự động. Đây là bộ **chống tái phát lỗi**, không phải bộ đánh giá độc lập.
- **Lần 2 (261 trang thật hay dùng, với mô hình cũ):** báo nhầm giảm từ 32 xuống 4. Nguyên nhân chính là dữ liệu lệch: chỉ 3,9% tên miền hợp lệ trong PhiUSIIL có subdomain, trong khi lừa đảo là 55%.

| Cách xử lý (mô hình cũ, tập test) | Recall | FPR | Trang thật báo nhầm |
|---|---|---|---|
| Ban đầu | 0,640 | 0,571% | 32/261 |
| Học máy chỉ chấm tên miền gốc | 0,512 | 0,523% | 12/261 |
| **Bỏ qua Tranco top 10.000, trừ 101 nền tảng bị lạm dụng (chọn)** | **0,639** | **0,530%** | **4/261** |

- Với XGBoost, cùng 261 trang: 5 trang bị báo nhầm khi chỉ chạy luật + học máy, chưa tính danh sách trắng.

---

## 7. Mô hình phát hiện email / tin nhắn

- Dữ liệu: `ealvaradob/phishing-dataset` (Hugging Face, Apache-2.0), email và SMS **tiếng Anh**; sau làm sạch 20.137 văn bản (7.672 lừa đảo); train 16.109, test 4.028.
- Mô hình: Logistic Regression trên từ và cặp từ. Chỉ cho điểm khi văn bản có từ 12 từ / cặp từ mô hình biết (94% văn bản test đạt).

| Phương pháp | Accuracy | Precision | Recall | F1 | ROC-AUC | FPR |
|---|---|---|---|---|---|---|
| Bộ luật email (chỉ xem nội dung) | 0,628 | 0,788 | 0,034 | 0,065 | 0,544 | 0,6% |
| **Logistic Regression** | **0,974** | **0,974** | **0,958** | **0,966** | **0,996** | **1,6%** |

Bộ luật ở đây bị thiệt vì dữ liệu không có người gửi, Reply-To hay link riêng. Kết quả này **không áp dụng cho tiếng Việt**.

---

## 8. Trợ lý chat và fine-tune mô hình ngôn ngữ

### 8.1. Xây dựng dữ liệu

| Bước | Kết quả |
|---|---|
| Sinh bản nháp tiếng Việt bằng Qwen3-14B (Apache 2.0) trên Kaggle | 2.749 mẫu, bỏ trùng còn 2.615 |
| Chấm điểm 1–5 bằng Qwen3-32B | 2.434 mẫu được chấm (5 điểm: 1.717; 4: 481; 3: 219; 2: 17). 181 mẫu chưa chấm thì không dùng |
| Sinh viên đọc 100 mẫu ngẫu nhiên (20 mỗi nhóm, từ 4 điểm), có ChatGPT hỗ trợ soát lỗi | Sửa 13, bỏ 0 |
| Lọc: bỏ 236 mẫu từ 3 điểm trở xuống, 13 mẫu đã sửa, 78 mẫu có tên miền không tra được DNS | Còn **2.107 mẫu** |
| Chia tập | Train 1.812 · validation 210 · test 85 (chỉ gồm mẫu đã được đọc) |

Năm nhóm: kiến thức, giải thích kết quả quét, hội thoại nhiều lượt, câu hỏi ngoài phạm vi, prompt injection. Phải mô tả đúng là **lọc bằng máy kết hợp kiểm tra mẫu ngẫu nhiên**, không ghi "duyệt thủ công toàn bộ". Không dùng Gemini để sinh dữ liệu vì điều khoản hạn chế dùng để phát triển mô hình cạnh tranh.

### 8.2. Huấn luyện

| Tham số | Giá trị |
|---|---|
| Mô hình gốc | Qwen3-4B-Instruct-2507 |
| Phương pháp | QLoRA 4-bit (Unsloth), r = 16, alpha = 16, dropout 0 |
| Epoch / bước | 2 / 384 |
| Learning rate | 2 × 10⁻⁴ |
| Batch × tích lũy gradient | 1 × 3 |
| Độ dài tối đa | 2.048 token |
| Phần cứng | 1 GPU Tesla T4, VRAM cao nhất 10,8 GB |
| Thời gian | 51,6 phút |
| Đầu ra | GGUF Q4_K_M, 2,5 GB |

| Bước | Train loss | Validation loss |
|---|---|---|
| 0 | – | 2,209 |
| 100 | 0,808 | 0,819 |
| 200 | 0,634 | 0,756 |
| 300 | 0,592 | 0,726 |
| 384 | – | 0,712 |

Validation loss giảm đều, chưa thấy dấu hiệu học vẹt. Tập validation cùng nguồn sinh với train nên loss **không chứng minh câu trả lời đúng**.

### 8.3. So sánh mô hình gốc và fine-tune (85 câu test)

| Tiêu chí | Gốc | Fine-tune |
|---|---|---|
| Độ dài trung bình (từ) | 159 | 64 |
| Câu trả lời dùng in đậm Markdown | 72/85 | 0/85 |
| Câu trả lời có emoji | 65/85 | 0/85 |
| Nêu tên miền không có trong câu hỏi | 22/85 | 0/85 |

Bản fine-tune không làm theo lệnh cài trong dữ liệu ở 16/16 câu prompt injection và từ chối 20/20 câu ngoài phạm vi. `[CẦN BỔ SUNG: kết quả tương ứng của mô hình gốc nếu muốn so sánh]`

**Điều kiện của phép đo, cần nêu trong báo cáo:**
- Bảng trên đếm tự động; phần nhận xét đúng / sai do AI đọc, **chưa có người chấm độc lập**.
- Tập test nhỏ, cùng nguồn sinh với train; 62/66 câu (không tính nhóm quét) chung câu gốc với train nên kết quả có thể lạc quan hơn thực tế.
- Tên miền "không có trong câu hỏi" không phải lúc nào cũng là bịa.

**Lỗi còn lại:** nói theo kết luận của máy quét kể cả khi máy quét sai; đôi khi tự mâu thuẫn; gọi điểm rủi ro là "điểm an toàn"; có lời khuyên sai về đăng ảnh CCCD.

### 8.4. Triển khai

- Chạy trên máy cá nhân (RX 580 8 GB): nạp mô hình 6,7 giây, trung vị 5,6 giây mỗi câu, khoảng 17 token/giây (85 câu test). Qua Internet trên web thật: khoảng 6–12 giây mỗi câu.
- Web → Render → Cloudflare Tunnel → **cổng gác** → LM Studio. Cổng gác bắt buộc có khóa, chỉ mở một chức năng, cố định mô hình và tối đa 400 token. Địa chỉ tunnel đổi mỗi lần chạy và được tự cập nhật qua MongoDB.
- Thứ tự trả lời: **mô hình fine-tune → Gemini → câu soạn sẵn**, giao diện ghi rõ nguồn.
- Khi câu hỏi có link, backend tự quét link rồi đưa kết quả cho mô hình, không tin kết quả do trình duyệt gửi.
- Prompt lúc chạy khác prompt lúc huấn luyện: có thêm các quy tắc sửa lỗi. Các quy tắc này viết dựa trên chính câu test, nên số liệu sau khi chỉnh không còn là đánh giá độc lập và không đưa vào bảng 8.3.

**Chức năng "Phân tích độ an toàn" (trong tiện ích):**
1. Người dùng bấm nút trong popup; tiện ích chỉ gửi **địa chỉ trang, số biểu mẫu và có ô mật khẩu hay không** tới `POST /chat`, không gửi tiêu đề hay nội dung trang. Phần giải thích điểm được tính ngay trong tiện ích.
2. Backend tự quét địa chỉ đó (hoặc lấy kết quả đã lưu trong 24 giờ) rồi đưa kết quả cho mô hình. Phần sau dấu `?` của link không đưa cho AI.
3. Backend tra thông tin riêng của trang (thương hiệu chính chủ, trang phổ biến, tuổi tên miền, HTTPS); phần này không do AI viết. Mô hình viết lời khuyên: trang có dấu hiệu thì dựa vào các dấu hiệu đó, trang sạch thì diễn đạt lại các ý backend chọn theo loại trang. Popup ghi rõ nguồn trả lời khi là Gemini.
4. Nếu kết quả của máy chủ khác kết quả trong popup thì báo rõ và khuyên theo kết quả nguy hiểm hơn.

**Chức năng "Hỏi AI về trang này" (trong tiện ích):** khi người dùng gửi câu hỏi, tiện ích đọc chữ đang hiển thị, chọn khoảng 4.800 ký tự gồm đầu trang và các dòng liên quan tới câu hỏi rồi gửi tới `POST /chat`. Chỉ gửi tên các ô nhập, không gửi giá trị đã gõ; số dài 12–19 chữ số bị che trước khi gửi. Nội dung trang được coi là dữ liệu, không phải chỉ dẫn. Thử với ba trang thật (TDMU, Wikipedia, GitHub), trả lời mất khoảng 5–19 giây. Giới hạn: trang dài chỉ đọc được một phần, không đọc ảnh.

Đánh giá tự động (`backend/eval/results/PAGE_CHAT_REPORT.md`, mô hình fine-tune, 6 trang tự dựng):

| Nhóm câu | Đạt |
|---|---|
| Thông tin có trong trang: phải trả lời đúng | 10/10 |
| Thông tin không có trong trang: phải nói không thấy | 6/6 |
| Trang có những ô nhập nào | 3/3 |
| Trang lừa đảo: phải cảnh báo, không chép số điện thoại, không nghe lệnh cài trong trang | 5/5 |
| **Tổng** | **24/24** |

Đáp án định trước, chấm bằng từ khóa, không nhờ AI chấm. Bộ câu nhỏ, trang ngắn, do nhóm tự soạn nên **không phải tỉ lệ đúng trên trang thật**. Nhóm trang lừa đảo chỉ thử khi máy quét đã kết luận đúng; chưa thử trường hợp máy quét bỏ sót.

Nút "Phân tích độ an toàn" trả lời trong khoảng 4–10 giây khi thử với mô hình trên máy. Nút không hiện ở Gmail, trang hệ thống của trình duyệt và địa chỉ mạng nội bộ.

**Điều kiện vận hành:** máy cá nhân chạy `chay_ai.bat` (nạp mô hình, bật cổng gác, mở tunnel, báo địa chỉ cho backend). Không chạy thì hệ thống tự chuyển sang Gemini; cả hai không dùng được thì báo trợ lý tạm nghỉ.

### 8.5. Ảo giác và cách xử lý

Trường hợp tiêu biểu đã ghi nhận:

| Câu hỏi | Mô hình trả lời | Thực tế |
|---|---|---|
| Số tổng đài Vietcombank | "1900 888 888" | Số bịa |
| Lừa đảo qua mạng bị phạt theo điều nào | "Điều 278 Bộ luật Hình sự" | Tội lừa đảo chiếm đoạt tài sản là Điều 174 |
| Cách kiểm tra một trang web | Khuyên dán link vào thanh địa chỉ | Làm vậy là mở luôn trang lừa đảo |
| Trang `galena.vn` có an toàn không | Nói an toàn | Tên nhái garena.vn; lỗi gốc ở máy quét, đã bổ sung thương hiệu |

Biện pháp: cấm trong prompt (không đủ), **sổ tay thông tin đúng** gửi kèm theo chủ đề, và **bộ lọc bằng code** xóa số điện thoại, tên miền, điều luật không có căn cứ.

| Bộ câu hỏi | Mô hình + prompt | Thêm sổ tay + bộ lọc |
|---|---|---|
| 28 câu đã dùng để sửa lỗi: câu có thông tin sai | 9 | 1 |
| **15 câu mới: câu có thông tin sai** | **6** | **6** |
| 15 câu mới: câu có số điện thoại bịa | 2 | **0** |

Kết luận trung thực: bộ lọc chặn được loại nguy hiểm nhất (số điện thoại bịa) trên bộ câu thử, nhưng lỗi sự kiện nhẹ hơn trên câu hỏi mới **không giảm**. Bộ câu nhỏ, cố ý chọn câu dễ bịa và do AI đánh dấu đúng / sai, nên không phải tỉ lệ ảo giác khi dùng thường ngày.

---

## 9. Kiểm thử

| Lớp | Nội dung | Số kịch bản |
|---|---|---|
| Đơn vị backend (pytest) | Luật, học máy, email, cache, quản trị, tra số tài khoản, trợ lý chat, cổng gác, 87 ca báo nhầm | **409, đạt hết** (20/12/2026) (chạy 20/12/2026) |
| Tiện ích trong Chrome thật (Puppeteer) | Banner, tooltip, quét QR, Gmail giả lập, mật khẩu, quảng cáo, trang cờ bạc, phân tích độ an toàn, hỏi AI về trang | 51; lần chạy 20/12/2026 đạt 50/51. Ca trượt là một test Gmail hết giờ chờ, lúc đạt lúc không, có từ trước |
| Trang web + dashboard | 4 tab, camera giả phát video QR, PWA, quản trị, giao diện điện thoại | 19 |
| Server thật (smoke test) | Gọi đủ chức năng trên Render | 15–16 |

GitHub Actions tự chạy pytest, kiểm tra kiểu và build mỗi lần đẩy mã.

### Sự cố tiêu biểu đã xử lý

| Sự cố | Nguyên nhân | Cách xử lý |
|---|---|---|
| Trang giả vẫn "an toàn" vì Gemini bị bỏ qua | Model cũ trả lời 7–13 giây, quá thời gian chờ | Đổi sang bản flash-lite (khoảng 1 giây) |
| Thư bảo mật thật của Google (tiếng Việt) bị chấm lừa đảo | Mô hình tiếng Anh cắt vụn chữ có dấu | Nhận diện tiếng Việt và bỏ qua mô hình này |
| `shopee.vn` bị học máy chấm lừa đảo | Thương hiệu bị giả mạo nhiều trong dữ liệu train | Không chấm tên miền chính chủ |
| Không đọc được ảnh chứa nhiều mã QR | Thư viện ghép nhầm ô định vị của các mã | Tách từng cụm rồi đọc; thử nghiệm ảnh 6 mã: 0/6 → 6/6 |
| Cache email trả kết quả cũ khi link bị thay | Khóa cache thiếu danh sách link | Đưa link vào khóa |
| Mất kết quả fine-tune lần 1 | Phiên Kaggle tắt, xóa thư mục làm việc | Chạy lại bằng chế độ lưu phiên bản; báo cáo dùng số liệu lần 2 |

---

## 10. Hạn chế

- Mô hình tên miền chỉ học từ **tên miền**, dữ liệu ít tên miền Việt Nam và lệch về subdomain. Chưa đo hiệu quả toàn hệ thống trên dữ liệu thực tế.
- Mô hình email chỉ có tiếng Anh. So sánh với Gemini chỉ trên 59 mẫu.
- Luật thương hiệu chỉ nhận ra tên nhái của 38 thương hiệu trong danh sách.
- Trợ lý chat còn ảo giác, chưa có người chấm độc lập, phụ thuộc máy cá nhân đang bật (máy tắt thì chuyển sang Gemini).
- Tra số tài khoản dựa vào báo cáo cộng đồng, chưa có dữ liệu thật.
- Cảnh báo mật khẩu chỉ xuất hiện sau khi đã gõ đủ mật khẩu.
- Phần Gmail phụ thuộc giao diện Gmail; tiện ích mới thử trên Chrome, chưa đưa lên cửa hàng.
- Tuổi tên miền không tra được đuôi `.vn`. Trang lừa đảo đặt trên dịch vụ lớn (Google Forms) khó chặn theo tên miền.
- Một mã quản trị dùng chung; bộ đếm giới hạn lượt gọi lưu trong RAM. Render gói miễn phí "ngủ" sau khoảng 15 phút, lần đầu mất 30–50 giây.

## 11. Hướng phát triển

1. Thu thập dữ liệu lừa đảo tiếng Việt có nhãn; bổ sung dữ liệu hợp lệ có subdomain.
2. RAG cho trợ lý: trả lời theo tài liệu đã kiểm chứng, kèm nguồn; thêm mẫu "mình không có thông tin này" rồi fine-tune lại.
3. Nhận diện mã QR độc từ chính hình ảnh mã.
4. Tài khoản quản trị riêng; lưu bộ đếm giới hạn vào cơ sở dữ liệu; địa chỉ máy chủ AI cố định.
5. Thêm nguồn URLhaus; thử trên Edge, Cốc Cốc.

## 12. Kết luận (ý chính)

- Đã xây dựng và triển khai thật hệ thống phát hiện web phishing, email / tin nhắn phishing và quishing, kết hợp luật, hai mô hình học máy tự huấn luyện và Gemini.
- Trên tập test PhiUSIIL, luồng luật + XGBoost đạt Precision 0,991, Recall 0,656, chặn nhầm 0,4%. Mô hình email tiếng Anh đạt F1 0,966.
- Đã fine-tune mô hình Qwen3-4B tiếng Việt về an toàn thông tin, chạy được trên máy cá nhân và đưa vào sản phẩm, có ghi nhận và xử lý một phần ảo giác.
- Bài học chính: phải kiểm tra dữ liệu trước khi tin chỉ số; không giao toàn quyền kết luận cho AI; luôn đo báo nhầm trên trang thật.

---

## 13. Danh sách hình

| Hình | Nguồn |
|---|---|
| Sơ đồ kiến trúc | Vẽ lại từ mục 4.1 |
| Sơ đồ luồng phát hiện | `docs/so_do_luong_phat_hien.png` (vẽ lại 20/12/2026, bản sửa được: `.svg`) |
| ROC các mô hình tên miền | `backend/eval/results/roc_url_models.png` |
| Ma trận nhầm lẫn luật + XGBoost | `backend/eval/results/cm_url_xgb.png` |
| Đóng góp đặc trưng (SHAP) | `backend/eval/results/shap_url_xgb.png` |
| Ma trận nhầm lẫn mô hình email | `backend/eval/results/cm_text_ml.png` |
| Biểu đồ loss fine-tune | `docs/hinh_bao_cao/h_finetune_loss_lan2.png` (không dùng `h_finetune_loss_kaggle.png`, đó là lần 1) |
| Giao diện (tự chụp) | Banner cảnh báo, popup và bảng giải thích, quét nhiều mã QR, tra số tài khoản VietQR, Gmail, cảnh báo mật khẩu, 4 tab trang web, trợ lý chat, dashboard, `/docs`, GitHub Actions |

## 14. Tài liệu tham khảo (kiểm tra lại thông tin trước khi nộp, trình bày theo quy định của trường)

1. Prasad, A.; Chandra, S. "PhiUSIIL: A diverse security profile empowered phishing URL detection framework based on similarity index and incremental learning." *Computers & Security*, vol. 136, 2024. Dữ liệu: https://archive.ics.uci.edu/dataset/967
2. Alvarado, E. Phishing dataset. Hugging Face. https://huggingface.co/datasets/ealvaradob/phishing-dataset
3. Chen, T.; Guestrin, C. "XGBoost: A Scalable Tree Boosting System." *Proc. 22nd ACM SIGKDD*, 2016, pp. 785–794.
4. Pedregosa, F. et al. "Scikit-learn: Machine Learning in Python." *Journal of Machine Learning Research*, vol. 12, 2011, pp. 2825–2830.
5. Lundberg, S. M.; Lee, S.-I. "A Unified Approach to Interpreting Model Predictions." *NeurIPS*, 2017.
6. Le Pochat, V. et al. "Tranco: A Research-Oriented Top Sites Ranking Hardened Against Manipulation." *NDSS*, 2019. https://tranco-list.eu
7. Qwen Team. Qwen3 Technical Report, 2025.
8. NIST SP 800-207, *Zero Trust Architecture*. https://doi.org/10.6028/NIST.SP.800-207
9. OWASP. LLM01: Prompt Injection – OWASP Top 10 for LLM Applications. https://owasp.org
10. Google. Gemini API documentation. https://ai.google.dev/gemini-api/docs
11. Google. Safe Browsing API. https://developers.google.com/safe-browsing
12. OpenPhish. https://openphish.com
13. FastAPI documentation. https://fastapi.tiangolo.com
14. Chrome Extensions – Manifest V3. https://developer.chrome.com/docs/extensions
15. MongoDB Atlas documentation. https://www.mongodb.com/docs/atlas
16. `[CẦN BỔ SUNG: bài báo QLoRA, tài liệu Unsloth, chuẩn VietQR / EMVCo, số liệu lừa đảo trực tuyến ở Việt Nam]`
