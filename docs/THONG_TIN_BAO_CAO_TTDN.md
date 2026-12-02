# Thông tin để viết Báo cáo Thực tập Doanh nghiệp

**Đề tài:** Nghiên cứu và xây dựng hệ thống phát hiện Email Phishing, Web Phishing và Quishing dựa trên Machine Learning kết hợp mô hình Gemini
**Tên sản phẩm:** PhishGuard
**Sinh viên:** Nguyễn Văn Bảo Ngọc – MSSV 2224802010858 – Lớp D22CNTT02 – Niên khóa 2022–2027
**Bố cục theo mẫu của Viện:** Lời mở đầu → Chương 1 (Tổng quan cơ sở thực tập) → Chương 2 (Nội dung thực tập: mô tả công việc, phương thức làm việc, quy trình thực hiện, kết quả đạt được) → Chương 3 (So sánh thực tế với lý thuyết, đề xuất cải tiến) → Kết luận và kiến nghị → Ý kiến bản thân → Tài liệu tham khảo → Phụ lục.
Chỗ ghi **[ĐIỀN]** là thông tin mình tự điền; chỗ ghi **[HÌNH …]** là chỗ chèn ảnh.

---

## 0. Thông tin bìa và đơn vị (tự điền)

- Nơi thực tập (tên đơn vị): [ĐIỀN] (nếu vẫn là Công ty TNHH Thương mại và Dịch vụ Trường Phúc thì lấy lại phần Chương 1 của file 2)
- Người hướng dẫn tại đơn vị: [ĐIỀN]
- Giảng viên hướng dẫn: [ĐIỀN]
- Bộ phận thực tập, thời gian thực tập (từ ngày … đến ngày …): [ĐIỀN]

---

## 1. Lời mở đầu – ý chính

**Lý do chọn đề tài**
- Lừa đảo trực tuyến ở Việt Nam ngày càng nhiều: trang web giả ngân hàng (Vietcombank, TPBank…), giả sàn thương mại điện tử (Shopee, Lazada), tin nhắn SMS/Zalo giả mạo, email đòi mã OTP, và gần đây là **mã QR độc hại (quishing)** dán ở nơi công cộng hoặc gửi qua email.
- Người dùng phổ thông khó tự nhận ra tên miền nhái (`vietcornbank`, `faceb00k`, `netfllx`) hay link rút gọn che đích thật.
- Các công cụ hiện có thường chỉ dựa vào danh sách đen (trang mới tạo chưa có trong danh sách sẽ lọt) hoặc chỉ dùng một mô hình AI (chậm, tốn phí, dễ bị trang độc "dặn" AI nói là an toàn).

**Mục tiêu**
- Xây dựng một hệ thống nhiều lớp: danh sách đen/trắng → bộ luật → mô hình học máy tự huấn luyện → mô hình ngôn ngữ lớn Google Gemini đọc nội dung khi còn nghi ngờ.
- Có kết quả giải thích được ("Vì sao ra kết quả này?"), chạy được thật trên Internet, có đánh giá bằng bộ dữ liệu công khai.

**Phạm vi:** web phishing (trang đang mở / link dán vào), email và tin nhắn phishing, quishing (mã QR). Sản phẩm gồm: tiện ích Chrome, backend API, trang web kiểm tra (cài được như ứng dụng trên điện thoại), dashboard quản trị.

---

## 2. Chương 2 – Nội dung thực tập

### 2.1. Mô tả công việc

Sinh viên đảm nhận toàn bộ vòng đời sản phẩm PhishGuard: phân tích yêu cầu, thiết kế kiến trúc, lập trình backend + tiện ích trình duyệt + giao diện web, huấn luyện và đánh giá mô hình học máy, tích hợp Gemini, kiểm thử tự động, triển khai lên cloud và viết tài liệu.

**Công nghệ sử dụng**

| Hạng mục | Công nghệ |
|---|---|
| Backend API | Python, FastAPI 0.146, Uvicorn, Pydantic |
| Cơ sở dữ liệu | MongoDB Atlas (cluster M0 miễn phí), thư viện pymongo |
| AI | Google Gemini (`gemini-flash-lite-latest`) qua thư viện `google-genai` |
| Học máy | scikit-learn (Logistic Regression, Random Forest, Gradient Boosting), XGBoost, pandas; mô hình xuất ra JSON và chấm bằng Python thuần trên server |
| Tiện ích trình duyệt | Chrome Extension Manifest V3, TypeScript, esbuild, thư viện `jsQR` (đọc mã QR) |
| Giao diện web | HTML/CSS/JavaScript, Chart.js (dashboard), PWA (cài lên điện thoại, quét QR bằng camera) |
| Nguồn tình báo mối đe dọa | Google Safe Browsing API, OpenPhish feed, RDAP (tra tuổi tên miền), danh sách Tranco top 10.000 |
| Triển khai | Render (gói Free, vùng Singapore), Render Blueprint (`render.yaml`) |
| Quản lý mã nguồn / CI | Git, GitHub (repo private), GitHub Actions |
| Kiểm thử | pytest, Puppeteer (điều khiển Chrome thật) |
| Huấn luyện mô hình ngôn ngữ (đang làm) | Kaggle (GPU T4 x2), vLLM, Qwen3 |

**Các thành phần đã xây dựng**

1. **Tiện ích Chrome (extension)**
   - Tự kiểm tra mọi trang đang mở; trang nguy hiểm hiện banner đỏ (lừa đảo) / cam (đáng ngờ), icon có dấu `!`.
   - Rê chuột vào link → hiện cảnh báo nếu link đáng ngờ (chấm hoàn toàn trên máy, không gửi dữ liệu đi).
   - **Quét mã QR trên màn hình** (chụp tab đang xem → giải mã → chấm link trong mã).
   - **Phân tích email đang mở trong Gmail**: hiện thanh kết quả ngay dưới tiêu đề thư.
   - Chặn chuyển hướng sang mạng quảng cáo popunder, tab quảng cáo tự bật, cảnh báo link affiliate bị ép mở.
   - Báo kết quả sai (chặn nhầm / bỏ sót) gửi về server để quản trị viên duyệt.
   - Bộ luật chạy offline khi server lỗi hoặc mất mạng.
   - Lịch sử 30 cảnh báo gần nhất (chỉ lưu trên máy).
2. **Backend API (FastAPI)**
   - `POST /analyze`: kiểm tra một trang/URL (từ extension, mã QR, hoặc dán tay).
   - `POST /analyze-email`: kiểm tra email hoặc tin nhắn SMS/Zalo.
   - `POST /predict-url`: chỉ chạy mô hình học máy XGBoost (để so sánh).
   - `POST /report`: người dùng báo kết quả sai.
   - `/admin/*`: số liệu, sự kiện, báo cáo, quản lý danh sách đen/trắng (cần mã quản trị).
   - `/health`, `/docs` (tài liệu API Swagger tự sinh).
3. **Trang web kiểm tra** (`/`): 4 tab Link / Mã QR (tải ảnh, dán Ctrl+V, hoặc quét bằng camera điện thoại) / Email (dán hoặc mở file `.eml`) / Tin nhắn. Có chế độ tối, cài được như ứng dụng (PWA).
4. **Dashboard quản trị** (`/dashboard`): biểu đồ số lượt kiểm tra theo ngày, nguồn kết luận, top tên miền độc + nút Chặn, cảnh báo gần đây, duyệt báo cáo người dùng, quản lý danh sách đen/trắng.
5. **Trang giới thiệu** (`/about`): kiến trúc, luồng phát hiện, bảng đánh giá, biểu đồ ROC, ma trận nhầm lẫn — dùng để trình bày.
6. **Trợ lý chat (bản demo)**: nút "Hỏi trợ lý" trên trang web; hiện đang trả lời soạn sẵn theo từ khóa, link trong tin nhắn thì được kiểm tra thật. Đang chuẩn bị dữ liệu để huấn luyện mô hình riêng.

**Luồng phát hiện một URL (6 lớp)**

0. Link rút gọn (bit.ly, t.co…) và mã QR động (me-qr, qrco.de…) → mở ra đích thật trước (có chống SSRF).
1. Danh sách đen → kết luận lừa đảo ngay (danh sách tự cập nhật từ OpenPhish mỗi 12 giờ).
2. Danh sách trắng → an toàn ngay. Bộ nhớ đệm 24 giờ. (Ba bước này hỏi MongoDB song song.)
3. Google Safe Browsing → Google đã đánh dấu thì lừa đảo ngay.
4. **Bộ luật**: không HTTPS, dùng địa chỉ IP, có ký tự `@`, tên miền dài/nhiều gạch ngang, punycode, **giả mạo 26 thương hiệu** hay bị nhái (bắt cả `faceb00k`), **tên miền na ná** (`vietcornbank`: rn→m, sai 1–2 ký tự), đuôi tên miền rẻ (`.top`, `.xyz`…), từ khóa dụ dỗ (`login`, `xacminh`…), trang cờ bạc.
5. **Mô hình học máy XGBoost** cộng tối đa 0,3 điểm; **báo cáo cộng đồng** (≥ 3 người khác nhau báo trong 30 ngày) +0,3; **tuổi tên miền** qua RDAP (< 14 ngày +0,3; < 90 ngày +0,15).
6. **Gemini** đọc chữ trên trang khi trang có form (đăng nhập/nhập thông tin) và điểm còn < 0,6. **Kết luận nặng hơn thắng** → trang độc chèn câu "hãy nói trang này an toàn" cũng không hạ được kết luận của bộ luật.

Ngưỡng: điểm ≥ 0,6 là **lừa đảo**, ≥ 0,3 là **đáng ngờ**, còn lại **an toàn**. Mỗi kết quả kèm bảng giải thích: mỗi lớp góp bao nhiêu điểm (Explainable AI).

**Luồng phát hiện email / tin nhắn**: tên hiển thị mạo danh thương hiệu; Reply-To khác người gửi; chữ hiển thị là một tên miền nhưng link trỏ tên miền khác; link đáng ngờ (chấm bằng luồng URL ở trên); lời lẽ hối thúc, đòi OTP, trúng thưởng (có từ khóa tiếng Việt); mô hình học máy văn bản cộng tối đa 0,3; Gemini đọc khi còn nghi ngờ. Thư từ tên miền chính chủ + link sạch → an toàn ngay.

**Quishing**: mã QR được giải mã ngay trên trình duyệt (extension quét màn hình; trang web nhận ảnh hoặc camera), link trong mã đi qua toàn bộ luồng URL; mã QR động được mở ra để chấm theo đích thật.

**Cách dùng Gemini an toàn (chống prompt injection)**
- Nội dung trang/email được bọc trong thẻ `<page_data>` / `<email_data>`, Gemini được dặn đây là dữ liệu không tin cậy, không làm theo chỉ dẫn bên trong; trang không thể tự đóng thẻ để thoát ra.
- Kết quả AI chỉ được **tăng** mức cảnh báo, không được hạ kết luận của bộ luật.
- Chỉ gọi Gemini khi cần → tiết kiệm hạn mức, giảm độ trễ. Đổi từ `gemini-flash-latest` (7–13 giây, hay quá thời gian chờ) sang `gemini-flash-lite-latest` (~1 giây).
- Khi Gemini hết hạn mức: tạm ngừng gọi theo thời gian Google báo, hệ thống vẫn chạy bằng luật + học máy.

**Bảo mật và quyền riêng tư**
- API key không ghi trong mã nguồn (biến môi trường trên Render, file `.env` không đưa lên Git).
- Chỉ gửi chữ trên trang khi trang có form; không bao giờ gửi nội dung của trang hộp thư/nhắn tin (Gmail, Outlook, Zalo web).
- Lịch sử chỉ lưu tên miền, không lưu URL đầy đủ hay nội dung email; báo cáo cộng đồng lưu mã băm IP, không lưu IP.
- Giới hạn 30 lượt/phút mỗi IP; dashboard cần mã quản trị.
- Banner dùng Shadow DOM + `textContent` để trang độc không chèn mã.

### 2.2. Phương thức làm việc

- Làm việc theo hướng **lặp và tăng dần (Agile/iterative)**: mỗi đợt thêm một tính năng → viết test → triển khai lên server thật → kiểm tra trên trình duyệt thật → ghi lại sự cố và cách sửa vào sổ ghi chú dự án.
- Quản lý mã nguồn bằng Git/GitHub; làm tính năng AI mới trên nhánh riêng `ai-features` để bản đang chạy thật (nhánh `main`) không bị ảnh hưởng.
- **Tích hợp liên tục (CI)**: GitHub Actions tự chạy kiểm thử mỗi lần đẩy mã; **triển khai liên tục (CD)**: Render tự deploy khi có commit mới trên `main`.
- Dùng trợ lý lập trình AI hỗ trợ viết mã và rà soát lỗi; sinh viên tự quyết định kiến trúc, kiểm thử và chịu trách nhiệm kết quả. [ĐIỀN/BỎ tùy quy định của trường]
- Báo cáo tiến độ định kỳ với người hướng dẫn; ghi chép đầy đủ: tính năng, cấu hình, sự cố, quyết định thiết kế (file `docs/GHI_CHU_DU_AN.md`).
- Ưu tiên **không chặn nhầm** trang thật hơn là bắt hết mọi trang lừa đảo (vì chặn nhầm làm người dùng mất niềm tin và tắt công cụ).

### 2.3. Quy trình thực hiện

1. **Khảo sát và phân tích yêu cầu**: tìm hiểu các hình thức lừa đảo phổ biến ở Việt Nam, các công cụ có sẵn (Google Safe Browsing, ABPVN, các dự án mã nguồn mở về phát hiện phishing), xác định 3 nhóm đối tượng: web, email/tin nhắn, mã QR.
2. **Thiết kế kiến trúc**: client (extension, trang web) – server (FastAPI) – cơ sở dữ liệu (MongoDB Atlas) – dịch vụ ngoài (Gemini, Safe Browsing, OpenPhish, RDAP). Thiết kế luồng nhiều lớp, mỗi lớp cộng điểm.
3. **Xây dựng backend**: API, bộ luật, kết nối MongoDB, tích hợp Gemini, bộ nhớ đệm, giới hạn lượt gọi.
4. **Xây dựng extension**: banner, popup, quét QR, Gmail, chặn quảng cáo, bộ luật offline.
5. **Thu thập dữ liệu, huấn luyện và đánh giá mô hình học máy**:
   - PhiUSIIL (UCI, 2024): làm sạch còn 219.036 tên miền; chia train/test 80/20 phân tầng, `random_state=42`.
   - Phát hiện vấn đề dữ liệu: 100% URL hợp lệ có dạng `https://www.<tên miền>` không có đường dẫn → nếu dùng URL đầy đủ mô hình chỉ học mẹo và đạt ~100% vô nghĩa → **chỉ dùng tên miền**.
   - So sánh Logistic Regression, Random Forest, Gradient Boosting, XGBoost; chọn XGBoost (n-gram ký tự + 18 đặc trưng). Ngưỡng chọn trên tập validation (10% của train) để không "nhìn trộm" tập test.
   - Mô hình email/tin nhắn: bộ `ealvaradob/phishing-dataset` (Hugging Face, Apache-2.0), 20.137 văn bản tiếng Anh.
   - So sánh với Gemini trên 59 tên miền (giới hạn hạn mức miễn phí).
6. **Xây dựng trang web, dashboard, trang giới thiệu**.
7. **Kiểm thử 4 lớp**: unit test backend, test extension trong Chrome thật, test trang web/dashboard, smoke test trên server thật.
8. **Triển khai** lên Render + MongoDB Atlas, cấu hình biến môi trường, tự deploy.
9. **Rà soát báo nhầm và cải tiến**: xây bộ mẫu kiểm tra theo cách các hãng thật gửi thư; chạy luật trên 134.792 tên miền hợp lệ; chấm thử 261 trang thật hay dùng; sửa và đo lại.
10. **Mở rộng AI (đang làm)**: chuẩn bị dữ liệu để tự huấn luyện trợ lý chat chống lừa đảo (sinh bản nháp bằng Qwen3-14B trên Kaggle → chấm sơ bộ bằng Qwen3-32B → người duyệt → fine-tune Qwen3 ~4B bằng QLoRA).

### 2.4. Nhật ký thực tập (gợi ý chia tuần – tự điền ngày và chỉnh cho khớp thời gian thực tế)

| Tuần | Nội dung |
|---|---|
| 1 | Tìm hiểu đơn vị, nhận đề tài; nghiên cứu các hình thức phishing, quishing, smishing; tìm hiểu FastAPI, MongoDB, Chrome Extension MV3, Gemini API |
| 2 | Thiết kế kiến trúc và luồng phát hiện; dựng backend `/analyze`, bộ luật cơ bản (HTTPS, IP, `@`, tên miền dài), kết nối MongoDB Atlas, tích hợp Gemini; deploy lần đầu lên Render |
| 3 | Luật giả mạo thương hiệu, giới hạn lượt gọi API; phân tích email/tin nhắn; trang web kiểm tra; dashboard quản trị |
| 4 | Extension: banner, popup, quét QR trên màn hình, phân tích email trong Gmail, cảnh báo khi rê chuột, báo kết quả sai; chặn chuyển hướng quảng cáo |
| 5 | Thu thập và làm sạch dữ liệu PhiUSIIL, huấn luyện – đánh giá mô hình tên miền; mô hình email/tin nhắn; so sánh với Gemini; trang giới thiệu + giải thích điểm |
| 6 | Tên miền na ná, mở link rút gọn, Google Safe Browsing, tuổi tên miền (RDAP), danh sách đen OpenPhish, báo cáo cộng đồng; quét QR bằng camera + PWA |
| 7 | Kiểm thử tự động 4 lớp, CI GitHub Actions; rà soát báo nhầm (bộ mẫu 87 ca), sửa lỗi Gmail, mã QR động |
| 8 | Rà soát báo nhầm lần 2 (Tranco top 10k); nâng cấp mô hình lên XGBoost + giải thích kiểu SHAP; bắt đầu trợ lý chat AI (sinh dữ liệu trên Kaggle, bản demo); viết báo cáo |

### 2.5. Kết quả đạt được

**a) Sản phẩm chạy thật trên Internet:** https://phishguard-backend-g3w0.onrender.com (trang kiểm tra, `/dashboard`, `/about`, `/docs`).

**b) Mô hình tên miền (PhiUSIIL, tập test 43.808 tên miền)** – từng mô hình đứng riêng:

| Phương pháp | Accuracy | Precision | Recall | F1 | ROC-AUC | FPR (chặn nhầm) |
|---|---|---|---|---|---|---|
| Logistic Regression (n-gram) | 0,867 | 0,877 | 0,760 | 0,814 | 0,912 | 6,7% |
| Random Forest (18 đặc trưng) | 0,845 | 0,904 | 0,670 | 0,769 | 0,850 | 4,5% |
| XGBoost (18 đặc trưng) | 0,851 | 0,928 | 0,665 | 0,775 | 0,858 | 3,2% |
| **XGBoost (n-gram + 18 đặc trưng)** | **0,881** | **0,954** | **0,724** | **0,824** | **0,921** | **2,2%** |

**c) Trong luồng chấm thật (bộ luật + điểm cộng học máy):**

| Phương pháp | Precision | Recall | F1 | FPR |
|---|---|---|---|---|
| Chỉ bộ luật | 0,975 | 0,028 | 0,054 | 0,0% |
| Luật + Logistic Regression (bản đầu) | 0,986 | 0,641 | 0,777 | 0,6% |
| **Luật + XGBoost (bản hiện tại)** | **0,991** | **0,656** | **0,790** | **0,4%** |

Nhận xét: bộ luật gần như không chặn nhầm nhưng bỏ sót nhiều; học máy bắt nhiều hơn nhưng chặn nhầm cao nếu dùng một mình; kết hợp (học máy chỉ là điểm cộng tối đa 0,3) giữ chặn nhầm 0,4% mà Recall tăng từ 0,028 lên 0,656. Các trang bỏ sót còn được OpenPhish, Safe Browsing, tuổi tên miền và Gemini bắt tiếp.

**d) Mô hình email/tin nhắn (tập test 4.028 văn bản):** Accuracy 0,974; Precision 0,974; Recall 0,958; F1 0,966; ROC-AUC 0,996; chặn nhầm 1,6%.

**e) So sánh học máy với Gemini (59 tên miền):** cùng độ chính xác 0,797, nhưng học máy chấm 0,033 ms/tên miền so với Gemini 2.644 ms/lần → nhanh hơn khoảng 80.000 lần và miễn phí → dùng học máy lọc mọi trang, chỉ hỏi Gemini cho ca khó.

**f) Giải thích kết quả (ví dụ do mô hình XGBoost trả về):**

| Tên miền | Xác suất lừa đảo | Lý do mạnh nhất |
|---|---|---|
| `secure-vietcombank-xacminh.top` | 100% | đuôi tên miền hay bị lạm dụng; chứa tên thương hiệu; chứa từ dụ xác minh |
| `paypal-login.firebaseapp.com` | 100% | đặt trên nền tảng tạo web miễn phí; nhiều phần cách bởi dấu chấm; tên miền dài |
| `shopee-sale.vn` | 94% | chứa tên thương hiệu; cụm ký tự "shope"; nhiều dấu gạch ngang |
| `tdmu.edu.vn` | 14% | (an toàn) |

**g) Rà soát báo nhầm:**
- Bộ mẫu theo cách các hãng thật gửi thư (Facebook, Microsoft, Apple, Google, Shopee, Lazada, ZaloPay, ngân hàng…): trước khi sửa 12/22 email hợp lệ và 14/23 tên miền hợp lệ bị báo nhầm → sau khi sửa 0 ca báo nhầm, vẫn bắt đủ 13/13 email và 10/10 tên miền lừa đảo. Nay bộ mẫu có 87 ca, chạy như test tự động.
- Lần 2: chấm 261 trang thật hay dùng → báo nhầm giảm từ 32 xuống 4 (nguyên nhân chính: PhiUSIIL chỉ 3,9% tên miền hợp lệ có subdomain, lừa đảo 55% → mô hình nghi mọi subdomain; xử lý bằng cách học máy không chấm trang thuộc Tranco top 10.000, trừ 101 nền tảng bị lạm dụng).

**h) Kiểm thử:**

| Lớp | Kiểm tra gì | Số kịch bản |
|---|---|---|
| Unit test backend (pytest) | luật, học máy, email, cache, quản trị, rate limit, link rút gọn, Safe Browsing, tuổi tên miền, OpenPhish, bộ mẫu báo nhầm 87 ca | 172 |
| Extension trong Chrome thật (Puppeteer) | banner, tooltip, chặn quảng cáo, Gmail giả lập, quét QR trong popup | 30 |
| Trang web + dashboard | 4 tab, camera giả phát video QR, PWA, giao diện điện thoại 390px | 16 |
| Smoke test server thật | gọi đủ chức năng trên Render | 15–16 |

**i) Một số sự cố tiêu biểu đã xử lý (dùng cho Chương 2 hoặc 3):**
- Gemini trả lời chậm 7–13 giây, quá thời gian chờ → đổi sang bản flash-lite (~1 giây).
- Thư bảo mật **thật** của Google bằng tiếng Việt bị chấm 98% lừa đảo: mô hình email tiếng Anh cắt vụn chữ có dấu ("chúng" → "ch", "ng") → thêm bước nhận diện tiếng Việt, để bộ luật + Gemini xử lý.
- `shopee.vn` bị học máy chấm lừa đảo vì Shopee bị giả mạo rất nhiều trong dữ liệu train → không cộng điểm học máy cho tên miền chính chủ.
- Trang quản trị modem 192.168.1.1 bị báo lừa đảo → địa chỉ mạng nội bộ coi là an toàn.
- Mã QR động (me-qr.com) chỉ chứa link trung gian → mở link trung gian để chấm theo đích thật.
- Bộ nhớ đệm email thiếu danh sách link trong khóa → cùng nội dung thay link độc vẫn nhận "an toàn" đã lưu → sửa khóa cache.

**Danh sách hình cần chèn (Chương 2)**
- [HÌNH 2.1: Sơ đồ kiến trúc hệ thống PhishGuard] — có thể vẽ lại từ sơ đồ trong README
- [HÌNH 2.2: Sơ đồ luồng phát hiện] — file `docs/so_do_luong_phat_hien.png`
- [HÌNH 2.3: Trang web kiểm tra – tab Link, kết quả có vòng điểm và lý do] — chụp màn hình
- [HÌNH 2.4: Trang web kiểm tra – tab Mã QR] — chụp màn hình
- [HÌNH 2.5: Trang web kiểm tra – tab Email, kết quả với 6 lý do] — chụp màn hình (nút "Điền email mẫu")
- [HÌNH 2.6: Banner cảnh báo đỏ của extension trên trang giả mạo] — mở `extension/test/fake-login.html`
- [HÌNH 2.7: Popup extension và bảng "Vì sao ra kết quả này?"] — chụp màn hình
- [HÌNH 2.8: Kết quả phân tích email ngay trong Gmail] — chụp màn hình
- [HÌNH 2.9: Trang cảnh báo chặn quảng cáo chuyển hướng] — mở `extension/test/ad-redirect.html`
- [HÌNH 2.10: Dashboard quản trị] — chụp `/dashboard`
- [HÌNH 2.11: Đường ROC các mô hình tên miền] — file `backend/eval/results/roc_url_models.png`
- [HÌNH 2.12: Ma trận nhầm lẫn Luật + XGBoost] — file `backend/eval/results/cm_url_xgb.png`
- [HÌNH 2.13: Mức đóng góp đặc trưng (SHAP)] — file `backend/eval/results/shap_url_xgb.png`
- [HÌNH 2.14: Ma trận nhầm lẫn mô hình email/tin nhắn] — file `backend/eval/results/cm_text_ml.png`
- [HÌNH 2.15: GitHub Actions chạy kiểm thử tự động] — chụp tab Actions
- [HÌNH 2.16: Trang dịch vụ trên Render] — chụp màn hình
- [HÌNH 2.17: Tài liệu API Swagger] — chụp `/docs`
- [HÌNH 2.18: Trợ lý chat bản demo] — chụp nút "Hỏi trợ lý"

---

## 3. Chương 3 – So sánh thực tế với lý thuyết, đề xuất cải tiến

### 3.1. So sánh lý thuyết đã học và thực tế

| Lý thuyết trên lớp | Thực tế khi làm dự án |
|---|---|
| **Học máy**: chia train/test, chọn mô hình theo Accuracy | Dữ liệu công khai có thể "lộ nhãn" (URL hợp lệ đều là `https://www.` không đường dẫn) → phải phân tích dữ liệu trước khi tin con số; Accuracy cao chưa đủ, phải ưu tiên tỉ lệ chặn nhầm; ngưỡng phải chọn trên tập validation; dữ liệu lệch (subdomain) làm mô hình sai với trang thật dù điểm trên tập test vẫn cao |
| **Trí tuệ nhân tạo / LLM** | LLM có độ trễ, hạn mức và có thể bị "tiêm lệnh" (prompt injection) từ nội dung trang → không thể giao toàn quyền kết luận; phải kết hợp với luật và mô hình nhẹ |
| **Lập trình web / API** | Phải xử lý thời gian chờ, giới hạn lượt gọi, bộ nhớ đệm có phiên bản, trình duyệt giữ CSS cũ sau khi cập nhật, mã hóa ký tự tiếng Việt |
| **An toàn thông tin** | Phải tính cả an toàn của chính công cụ: chống SSRF khi mở link rút gọn, chống chèn mã vào banner, không lưu dữ liệu riêng tư, không ghi API key vào mã nguồn |
| **Kiểm thử phần mềm** | Test tự động phát hiện nhiều lỗi thật (trang modem bị báo lừa đảo, khóa cache email sai, API `/public-stats` lỗi 500); cần test cả trên trình duyệt thật, không chỉ unit test |
| **Cơ sở dữ liệu** | Dùng MongoDB trên cloud: phải mở Network Access, truy vấn song song để giảm độ trễ, dùng chung một database cho thử nghiệm và chạy thật gây lẫn số liệu |
| **Triển khai** | Gói miễn phí của Render "ngủ" sau 15 phút (lần đầu mất 30–50 giây); phải ghim phiên bản thư viện để build lại không hỏng; mô hình phải nhẹ (chạy bằng Python thuần, 17 MB RAM thay vì ~130 MB nếu cài xgboost) |

### 3.2. Đánh giá chung
- **Điểm mạnh**: kiến trúc nhiều lớp, ít chặn nhầm (0,4%), giải thích được kết quả, có đánh giá bằng dữ liệu công khai lặp lại được, chạy thật trên Internet, phủ cả web – email – tin nhắn – mã QR, có kiểm thử tự động và CI.
- **Hạn chế**:
  - Mô hình học máy chỉ học từ **tên miền**; dữ liệu có ít tên miền Việt Nam.
  - Mô hình email/tin nhắn chỉ có dữ liệu **tiếng Anh** → tiếng Việt dựa vào luật + Gemini.
  - So sánh với Gemini chỉ 59 mẫu (giới hạn hạn mức miễn phí).
  - Phân tích Gmail phụ thuộc giao diện Gmail; extension mới thử trên Chrome.
  - Tuổi tên miền chưa tra được đuôi `.vn` (VNNIC chưa có RDAP).
  - Dashboard chỉ có một mã quản trị chung; rate limit lưu trong RAM.
  - Trang lừa đảo đặt trên dịch vụ lớn (Google Forms, Sites) khó chặn theo tên miền.

### 3.3. Đề xuất giải pháp cải tiến
1. Thu thập dữ liệu lừa đảo **tiếng Việt** có nhãn (tin nhắn giả ngân hàng, link giả Shopee/Lazada) để huấn luyện mô hình riêng.
2. Hoàn thiện **trợ lý chat AI tự huấn luyện** (fine-tune Qwen3 ~4B bằng QLoRA, nén GGUF) để giảm phụ thuộc dịch vụ ngoài và giữ dữ liệu trong hệ thống.
3. Chạy mô hình ngôn ngữ ngay trên máy (Ollama) để email không phải gửi ra ngoài.
4. Bổ sung dữ liệu hợp lệ có subdomain để giảm lệch của mô hình tên miền.
5. Nhận diện QR độc từ chính hình ảnh mã QR.
6. Tài khoản quản trị riêng cho từng người; rate limit lưu trong database.
7. Hỗ trợ thêm trình duyệt Edge, Cốc Cốc (cùng nhân Chromium).

---

## 4. Kết luận và kiến nghị – ý chính

**Kết luận**: đã xây dựng hoàn chỉnh hệ thống PhishGuard phát hiện web phishing, email/tin nhắn phishing và quishing, kết hợp bộ luật, hai mô hình học máy tự huấn luyện (XGBoost cho tên miền, Logistic Regression cho văn bản) và Gemini; triển khai thật trên cloud; đánh giá trên PhiUSIIL đạt Precision 0,991, chặn nhầm 0,4% (luồng thật), mô hình email F1 0,966.

**Kiến nghị với đơn vị**: [ĐIỀN tùy đơn vị — ví dụ: áp dụng công cụ cho nhân viên/khách hàng, tổ chức buổi nâng cao nhận thức về lừa đảo trực tuyến, đóng góp mẫu lừa đảo thực tế để cải thiện dữ liệu tiếng Việt].

**Kiến nghị với chương trình đào tạo**: bổ sung nội dung thực hành về triển khai cloud, CI/CD, kiểm thử tự động, xử lý dữ liệu thực tế (dữ liệu lệch, lộ nhãn), và an toàn khi tích hợp mô hình ngôn ngữ lớn (prompt injection).

**Ý kiến bản thân – gợi ý**: học được quy trình làm một sản phẩm từ ý tưởng đến chạy thật; kỹ năng đọc và nghi ngờ dữ liệu; cân bằng giữa độ chính xác và trải nghiệm người dùng; ghi chép, tự kiểm thử. Nguyện vọng: [ĐIỀN].

---

## 5. Tài liệu tham khảo (xếp theo A, B, C khi đưa vào Word)

1. Prasad, A.; Chandra, S. "PhiUSIIL: A diverse security profile empowered phishing URL detection framework based on similarity index and incremental learning." Computers & Security. vol. 136. 2024. Dữ liệu: https://archive.ics.uci.edu/dataset/967
2. Alvarado, E. Phishing dataset (texts.json). Hugging Face. https://huggingface.co/datasets/ealvaradob/phishing-dataset
3. Chen, T.; Guestrin, C. "XGBoost: A Scalable Tree Boosting System." Proceedings of the 22nd ACM SIGKDD. 2016. pp. 785–794.
4. Pedregosa, F. et al. "Scikit-learn: Machine Learning in Python." Journal of Machine Learning Research. vol. 12. 2011. pp. 2825–2830.
5. Lundberg, S. M.; Lee, S.-I. "A Unified Approach to Interpreting Model Predictions." NeurIPS. 2017.
6. Google. Gemini API documentation. https://ai.google.dev/gemini-api/docs
7. Google. Safe Browsing API. https://developers.google.com/safe-browsing
8. OpenPhish. Phishing Intelligence Feed. https://openphish.com
9. Le Pochat, V. et al. "Tranco: A Research-Oriented Top Sites Ranking Hardened Against Manipulation." NDSS. 2019. https://tranco-list.eu
10. FastAPI documentation. https://fastapi.tiangolo.com
11. Chrome Extensions – Manifest V3. https://developer.chrome.com/docs/extensions
12. MongoDB Atlas documentation. https://www.mongodb.com/docs/atlas
13. OWASP. LLM01: Prompt Injection – OWASP Top 10 for LLM Applications. https://owasp.org
14. Qwen Team. Qwen3 Technical Report. 2025.
15. Tài liệu đơn vị cung cấp: [ĐIỀN nếu có]
16. Giáo trình môn học: [ĐIỀN – ví dụ Học máy, An toàn thông tin, Lập trình web]

## 6. Phụ lục (gợi ý)
- Bảng endpoint API đầy đủ (mục 2.1).
- Bảng ngưỡng XGBoost trên validation (0,50 → 0,95; chọn 0,80: Recall 0,659, FPR 0,473%).
- Đường link sản phẩm, mã QR dẫn tới trang kiểm tra.
