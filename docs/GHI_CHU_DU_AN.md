# Ghi chú dự án PhishGuard

> File này để tự xem lại: đã làm gì, cấu hình ở đâu, cái gì hay hỏng và vì sao lại làm như vậy.
> Cập nhật lần cuối: 19/12/2026 (rà lại cả file, đối chiếu với code).
> **Không ghi mật khẩu / API key vào file này** — chúng nằm ở chỗ ghi trong mục 1.

---

## 1. Tài khoản, dịch vụ và chỗ để bí mật

| Thứ | Ở đâu | Ghi chú |
|---|---|---|
| Mã nguồn | https://github.com/baongocdz/phishguard (Private) | Dùng app **Fork** để commit/push. Remote `origin` phải là URL GitHub này |
| Backend chạy thật | https://phishguard-backend-g3w0.onrender.com | Render, gói Free, region Singapore, service `phishguard-backend` (Blueprint `phishguard`) |
| Trang kiểm tra | `<URL Render>/` | Link / mã QR / email / tin nhắn |
| Dashboard | `<URL Render>/dashboard` | Đăng nhập bằng `PHISHGUARD_ADMIN_TOKEN` |
| Tài liệu API | `<URL Render>/docs` | Swagger tự sinh của FastAPI |
| Database | MongoDB Atlas, `Cluster0` (M0 Free), project "Project 0" | User `nguyentienatp_db_user`. Network Access đã mở `0.0.0.0/0` (bắt buộc cho Render) |
| AI | Google Gemini, model `gemini-flash-lite-latest` | Key tạo ở https://aistudio.google.com/apikey |

**Bí mật nằm ở 2 chỗ, không có trong Git:**
- Máy mình: `backend/.env` (đã `.gitignore`). Mẫu các biến: `backend/.env.example`.
- Render: service → **Environment**.

| Biến | Dùng cho |
|---|---|
| `PHISHGUARD_MONGO_URI` | Chuỗi `mongodb+srv://...` của Atlas |
| `PHISHGUARD_GEMINI_API_KEY` | Key Gemini (để trống = chỉ dùng luật + ML). Nhiều key thì cách nhau bằng dấu phẩy |
| `PHISHGUARD_GEMINI_MODEL` | `gemini-flash-lite-latest` (xem mục 6 vì sao) |
| `PHISHGUARD_ADMIN_TOKEN` | Mật khẩu vào `/dashboard` (để trống = khóa dashboard) |
| `PHISHGUARD_RATE_LIMIT_PER_MINUTE` | Mặc định 30 lượt/phút/IP |
| `PHISHGUARD_SAFE_BROWSING_KEY` | Key Google Safe Browsing (để trống = bỏ qua lớp này) |
| `PHISHGUARD_LLM_URL` | Địa chỉ mô hình chat. Ở máy: `http://127.0.0.1:1234/v1`. Trên Render để trống: `chay_ai.bat` tự ghi địa chỉ vào MongoDB |
| `PHISHGUARD_LLM_API_KEY` | Key của cổng gác AI, phải giống nhau ở `backend/.env` và Render |
| `PHISHGUARD_LLM_MODEL` | Tên model trong LM Studio, mặc định `phishguard` |

**Giá trị thật của các key/mật khẩu:** `docs/BI_MAT.local.md` — chỉ có trên máy (đã `.gitignore` theo mẫu
`*.local.md`), không lên GitHub. Mất file thì xem lại `backend/.env` hoặc Render → Environment.

### Đổi key (khi lộ hoặc hết hạn)
Đổi xong luôn sửa **3 chỗ**: `backend/.env`, Render → Environment (Save, rebuild, and deploy), `docs/BI_MAT.local.md`.

| Key | Cách tạo lại |
|---|---|
| Mật khẩu MongoDB | Atlas → Database & Network Access → Database Users → user → Edit → Edit Password (chỉ chữ + số) → sửa phần mật khẩu trong `PHISHGUARD_MONGO_URI` |
| Gemini | https://aistudio.google.com/apikey → Create API key (xóa key cũ) |
| Safe Browsing | Google Cloud → APIs & Services → Credentials → bấm key → Regenerate key. Tạo mới: Create credentials → API key, API restrictions = Safe Browsing API, Application restrictions = None |
| Mã quản trị dashboard | Tự đặt chuỗi mới cho `PHISHGUARD_ADMIN_TOKEN` (không dấu tiếng Việt cho chắc) |

---

## 2. Tính năng đã làm

### Extension Chrome (`extension/`, bản 0.4.0)
| Tính năng | File chính | Ghi chú |
|---|---|---|
| Tự kiểm tra mọi trang đang mở, banner đỏ/cam | `src/content.ts`, `src/background.ts` | Banner dùng Shadow DOM + `textContent` (chống trang độc chèn mã) |
| Badge `!` trên icon, popup xem kết quả + lý do | `src/popup.ts`, `popup.html` | |
| Bộ luật chạy offline khi backend lỗi | `src/analyzer.ts` → `analyzeLocal` | **Phải giữ giống** `backend/app/heuristics.py` |
| Rê chuột vào link → tooltip nếu đáng ngờ | `src/content.ts` (cuối file) | Chỉ chấm bằng luật trên máy, không gửi gì lên server |
| Quét **mọi** mã QR trên trang (quishing) — làm lại 02/12/2026 | `src/popup.ts` → `scanQr`, `src/qr.ts` → `scanImage` | Hai nguồn gộp theo nội dung mã: (1) `chrome.scripting.executeScript` vào **mọi khung** lấy ảnh / canvas / SVG / ảnh nền CSS / ảnh tải lười (`data-src`) — **cả phần chưa cuộn tới**, đọc ảnh gốc (popup tải lại ảnh khác tên miền bằng quyền extension); (2) ảnh chụp phần đang thấy (bắt video, canvas khác tên miền). Ra **danh sách**: "Tìm thấy N mã: x lừa đảo, y an toàn…", mã nguy hiểm lên đầu, nút **📍 Chỉ trên trang** (cuộn tới + nháy khung). Mã không phải link: nhận ra **VietQR** (đọc số tài khoản, số tiền), Wi-Fi, gọi điện; link không có `https://` (`www.abc.vn`) vẫn được chấm (`src/qrtext.ts`) |
| **Rê chuột lên mã QR → tooltip** mã dẫn tới đâu + an toàn không | `src/qrhover.ts` (chạy mọi khung), background `QR_DECODE` | `elementsFromPoint` (bắt cả ảnh bị lớp trong suốt phủ). Ảnh cùng tên miền/canvas đọc tại trang; ảnh khác tên miền thì background tải lại **không kèm cookie** (trang độc không nhờ extension đọc trộm ảnh cần đăng nhập ở web khác được); SVG đổi sang PNG ngay tại trang (service worker không vẽ được SVG). Nhớ kết quả theo link ảnh, ảnh không phải QR thì không hiện gì. Công tắc trong popup (`qrHover`), link được gửi lên server như nút quét |
| **Cảnh báo gõ mật khẩu vào trang lạ** (02/12/2026, kiểu Password Alert của Google) | `src/pwguard.ts` (trong trang, `document_start`, mọi khung), `src/pwguard-bg.ts` (background) | Đăng nhập ở trang **chính chủ** (thương hiệu trong `brands.json`) hoặc trang người dùng tự thêm trong popup → lưu **mã băm PBKDF2-SHA256 100.000 vòng + muối ngẫu nhiên của máy** (`pwSalt`) và độ dài, **không lưu mật khẩu, không gửi đi**. Giữ 2 mật khẩu gần nhất mỗi trang; popup có danh sách trang đang bảo vệ, nút ✕ để bỏ từng trang. Không báo ở trang chính chủ khác. Gõ ở trang khác (ô password hoặc ô chữ che bằng `-webkit-text-security`): độ dài khớp mới băm để so → trùng thì **xóa ô, chặn gửi form, phủ cảnh báo đỏ** (Rời trang / Báo lừa đảo / "Đây là trang của tôi"), ghi lịch sử 🔑. Tên miền lấy từ `sender.url`, không tin trang tự khai. Bắt được cả trang giả mới tinh mà luật/ML/danh sách chưa biết |
| **Tra số tài khoản trong mã VietQR** (02/12/2026) | `src/qrtext.ts` → `parseVietQr`, popup + `src/qrhover.ts`, backend `/check-account` | Đọc mã BIN ngân hàng + STK (trường 38 chuẩn EMVCo) → tra danh sách bị tố cáo. Popup có nút **🚩 Báo STK này lừa đảo** (bấm 2 lần). STK chưa ai báo hiện "STK chưa bị báo" — **không** gọi là an toàn |
| Phân tích email đang mở trong Gmail | `src/gmail.ts` | Dựa vào class DOM của Gmail (`h2.hP`, `span.gD`, `div.a3s` **đang hiển thị**) → **Gmail đổi giao diện là hỏng**. Hiện thanh "đang kiểm tra" → xanh (an toàn) / đỏ, cam (nguy hiểm). Popup trên Gmail hiện kết quả **email đang mở** (lưu theo tab). Tắt được trong popup. **Đã thử thật 19/10/2026: chạy** |
| Giải thích kết quả email (20/12/2026) | `email_checks` (`email_rules.py`) → trường `checks`; hiện ở `gmail.ts`, `popup.ts`, trang web | Lý do trích đúng từ bị bắt trong thư; mục "Đã kiểm tra": người gửi, tuổi tên miền (RDAP), link dẫn tới đâu |
| Báo kết quả sai (chặn nhầm / báo lừa đảo) | `src/popup.ts` → `/report` | Hiện trong dashboard để duyệt |
| Chặn chuyển hướng sang mạng quảng cáo popunder | `src/adblock.ts`, `src/ad-domains.json`, `blocked.html` | Dùng `declarativeNetRequest`. Trang cảnh báo: Quay lại / Mở lần này (60 giây) / Luôn cho phép |
| Cảnh báo link affiliate Shopee/Lazada bị ép mở | như trên (`affiliate` trong JSON) | Chỉ khi trang **bên thứ ba** đẩy sang. Ý tưởng từ bộ lọc ABPVN |
| **Chặn tab quảng cáo tự bật của mạng lạ** (không cần danh sách) | `src/popunder.ts`, `src/clicktrack.ts` | Trang tự mở tab sang **web khác** sau cú bấm, mà chỗ bấm không phải link tới đó (nút Play, nền, link trong suốt phủ kín) → trang cảnh báo `pop`. Cả **cửa sổ nhỏ** (popunder cổ điển) — chỉ miễn cửa sổ có đường dẫn đăng nhập/thanh toán (`/oauth`, `/login`, `/checkout`…). **Tab-under** (chính tab bị đổi sang web khác sau cú bấm) → trang cảnh báo `tu` (nút Quay lại về trang trước); xét ở `onCommitted` để biết loại điều hướng (chỉ xét "link", bỏ gõ địa chỉ/bookmark/Back), so với địa chỉ **ban đầu** (trước chuyển hướng server), bỏ qua gửi form. Bỏ qua: cùng web, thương hiệu chính chủ, danh sách "luôn cho phép". `clicktrack.js` chạy mọi khung (cả iframe trình phát), gửi cú bấm cho background |
| Popup báo "Bạn đến trang này qua quảng cáo" | `src/popup.ts` → `adLandingInfo` | `utm_medium` trả tiền (cpm, cpc, display, video, banner…) hoặc mã quảng cáo (gclid, dclid, msclkid…). **Chỉ thông báo, không chặn** — quảng cáo hợp pháp (vd Skoda `utm_medium=cpm`) không nguy hiểm |
| Chặn URL tự khai là quảng cáo bật lên (`utm_medium` chứa `popunder/popup/onclick...`) | `src/adblock.ts` (`POP_MARKER`, trang cảnh báo loại `mk`) | Bắt `yo88.town/?utm_medium=popunder`, `net88.forum/?utm_medium=banner_popup_400x400` — kể cả khi người dùng tự bấm banner (vẫn "Mở lần này" được). Cần `host_permissions` mọi trang (luật redirect) |
| Giải thích điểm (mỗi lớp góp bao nhiêu) | `src/popup.ts` → `renderBreakdown` | Dùng trường `breakdown` backend trả về |
| **Hỏi AI về trang này** (20/12/2026) | `src/popup.ts` → `setupAsk`, `src/pagetext.ts`, backend `/chat` có `page.text` → `chat.reply_about_page`, `page_chat_prompt.txt` | Chỉ đọc trang khi người dùng gửi câu hỏi. Mô hình chỉ nhớ được 4096 token nên tiện ích chọn khoảng 4.800 ký tự: đầu trang + các dòng liên quan câu hỏi. Chỉ lấy TÊN ô nhập, không lấy giá trị đã gõ; che số dài 12–19 chữ số ngay trên máy. Không có ở hộp thư, nhắn tin, mạng nội bộ. Dùng prompt riêng vì prompt chung làm mô hình chèn cảnh báo vào mọi câu. Trang đáng ngờ: popup tự ghi cảnh báo, số điện thoại và link của trang bị bỏ khỏi câu trả lời. Đoạn chat giữ trong `storage.session` |
| **Popup mới** (20/12/2026) | `popup.html`, `popup.css` | Hai tab "Trang này" / "Cài đặt", thanh mức nguy hiểm, có chế độ tối, cùng bảng màu với trang web |
| **Nút "Phân tích độ an toàn"** (tên cũ "Giải thích trang này", đổi 20/12/2026) | `src/popup.ts` → `setupExplain`, `scoreLines`, `src/analyzer.ts` → `explainPage`, backend `/chat` + `app/page_facts.py` | Đổi tên vì tên cũ dễ hiểu là tóm tắt nội dung trang. Hiện 3 phần: **Vì sao có điểm này** (tính trong tiện ích từ kết quả đang hiện), **Về trang này** (code tra: thương hiệu chính chủ, Tranco, tuổi tên miền, HTTPS, ô mật khẩu; tiêu đề chỉ hiện tại chỗ, không gửi đi), **Nên làm gì** (AI). Trang sạch: code chọn ý theo loại trang (`TIPS`), AI chỉ diễn đạt lại và không nhận `<scan_result>`, vì trước đó trang nào cũng ra cùng một câu. AI tắt thì vẫn có hai phần đầu. Chỉ gửi địa chỉ trang, số biểu mẫu, có ô mật khẩu hay không. Máy chủ chấm **khác** popup → báo rõ. Phần sau `?` của link không đưa cho AI. Popup gọi thẳng máy chủ, không qua background, vì Chrome tắt service worker khi một fetch chờ quá 30 giây. Không hiện ở mạng nội bộ, Gmail. Mất khoảng 4–10 giây với mô hình ở máy |
| Lịch sử cảnh báo (30 dòng) | `src/background.ts` → `addHistory`, popup | Chỉ lưu trên máy (`chrome.storage.local`) |

#### Quét mã QR hoạt động thế nào (bản tóm tắt để trình bày, 20/12/2026)
**Công nghệ:** thư viện mã nguồn mở **jsQR 1.4.0** (JavaScript), đọc mã ngay trong trình duyệt. Ảnh không gửi lên máy chủ, đọc mã không cần AI.
jsQR chỉ đổi hình thành chữ; tìm nhiều mã cùng lúc và xét nội dung mã là phần nhóm tự làm.

**Ba cách quét:** (1) nút "Quét mã QR trên trang" trong popup; (2) rê chuột lên mã; (3) trang web: tải / kéo thả ảnh, Ctrl+V, camera.

**Các bước khi bấm nút trong popup:**
1. Lấy ảnh từ hai nguồn: ảnh trong trang (cả phần chưa cuộn tới) và ảnh chụp phần đang hiện (bắt được mã trong video đang thấy).
2. jsQR mỗi lần chỉ trả một mã → cắt từng vùng để đọc, đọc xong thì tô trắng mã đó rồi tìm tiếp.
3. Gộp mã trùng, chấm từng mã, đưa mã nguy hiểm lên đầu. Không có mã nào thì báo "Không thấy mã QR nào" kèm số ảnh đã xem.

**Xét nội dung mã:**
| Trong mã có | Cách xét |
|---|---|
| Link web | Chấm qua `/analyze` như mọi link khác |
| VietQR | Tách ngân hàng, STK, tên, số tiền → `/check-account`: quản trị viên xác nhận → lừa đảo; từ 3 người khác nhau báo trong 90 ngày → đáng ngờ; còn lại "chưa bị báo", không gọi là an toàn |
| Wi-Fi, gọi điện, email, mở ứng dụng | Chỉ giải thích và nhắc cẩn thận, không chấm điểm |

**Giới hạn:** mã mờ, quá nhỏ, bị che nhiều có thể không đọc được; trang web mỗi lần chỉ đọc một mã; STK lừa đảo chưa ai báo thì chưa phát hiện được;
không biết mã ngoài đời có bị dán đè không, chỉ xét được nội dung bên trong mã.

**Nói gọn:** "Nhóm dùng thư viện jsQR để đọc mã ngay trên trình duyệt. Phần nhóm tự làm là tìm nhiều mã cùng lúc trên trang, rồi kiểm tra link và số tài khoản bên trong mã."

### Backend (`backend/`, FastAPI)
| Endpoint | Làm gì |
|---|---|
| `POST /analyze` | Kiểm tra 1 trang/URL. Trường `kind`: `page` (extension), `qr`, `manual` (dán vào web) |
| `POST /predict-url` | Chỉ mô hình học máy chấm tên miền: `{label, probability, reasons[], model, used_in_analyze}` (để thử/so sánh; kết luận đầy đủ dùng `/analyze`) |
| `POST /analyze-email` | Kiểm tra email hoặc tin nhắn SMS (tin nhắn = email chỉ có `body`) |
| `POST /chat` | Trợ lý AI: mô hình fine-tune ở máy cá nhân → Gemini dự phòng → 503 (web hiện câu soạn sẵn). Giới hạn 10 câu/phút/IP. Xem mục 10 |
| `POST /report` | Người dùng báo sai |
| `POST /check-account` | `{bank, account}` (BIN 6 số + STK từ VietQR) → `{verdict: unknown/suspicious/phishing, bank_name, reporters, reasons}`. `app/accounts.py`: quản trị viên xác nhận (`scam_accounts`) → `phishing`; ≥ `report_threshold` **người khác nhau** báo trong 90 ngày (`account_reports`, IP băm như `/report`) → `suspicious`; còn lại `unknown` |
| `POST /report-account` | Báo STK lừa đảo |
| `GET/POST /admin/accounts`, `DELETE /admin/accounts/{bank}/{stk}`, `DELETE /admin/account-reports/{bank}/{stk}` | Dashboard: xem STK bị báo, xác nhận lừa đảo, gỡ xác nhận, bỏ qua (xóa báo cáo) |
| `GET /admin/stats`, `/admin/events`, `/admin/reports`, `/admin/lists/{whitelist|blacklist}` | Cho dashboard, cần header `X-Admin-Token` |
| `DELETE /admin/reports/{id}`, `POST /admin/feeds/openphish`, `POST /admin/lists/{tên}`, `DELETE /admin/lists/{tên}/{tên miền}` | Dashboard: xóa báo cáo, cập nhật OpenPhish, thêm / xóa tên miền trong danh sách |
| `GET /`, `/dashboard`, `/about`, `/static/*` | Trang web (file trong `app/web/`) |
| `GET /public-stats` | Con số tổng + kết quả đánh giá cho trang `/about` (không có tên miền) |
| `GET /eval/*` | Ảnh ROC / ma trận nhầm lẫn (thư mục `eval/results/`) |
| `GET /health` | Kiểm tra sống — mở cái này để "đánh thức" Render |

**Luồng chấm một URL** (`app/service.py → analyze`):
0. Link rút gọn (bit.ly, t.co...) → mở ra đích thật trước (`app/shortlinks.py`, chống SSRF).
1. Danh sách đen → lừa đảo ngay. 2. Danh sách trắng → an toàn ngay. 3. Cache 24h.
   (3 bước này hỏi MongoDB **song song**.)
   Danh sách đen tự cập nhật từ **OpenPhish** (`app/threatfeeds.py`): lúc khởi động nếu quá 12 giờ + nút trên
   dashboard. Chỉ lưu đúng tên máy (abc.pages.dev), không chặn cả nền tảng; mục cũ tự xóa sau 7 ngày.
3b. Google Safe Browsing (`app/safebrowsing.py`) → Google đánh dấu thì lừa đảo ngay.
4. Bộ luật `app/heuristics.py`: HTTPS, IP, `@`, tên miền dài/nhiều gạch, punycode,
   **giả mạo thương hiệu** (38 thương hiệu, bắt cả `faceb00k`), **đuôi tên miền rẻ** (`.top`, `.xyz`...),
   **từ khóa dụ dỗ** (`login`, `xacminh`...), **tên miền na ná** (`vietcornbank`, `netfllx`: ký tự gần
   giống rn→m, vv→w hoặc sai 1–2 ký tự, chỉ với thương hiệu ≥ 6 ký tự).
4b. **Trang cờ bạc / cá cược** (`GAMBLING_WORDS` trong `heuristics.py`): ≥ 2 từ khóa nhà cái trong **tiêu đề**
   (hoặc ≥ 3 trong tiêu đề + chữ trang gửi lên, hoặc ≥ 4 từ do extension dò cả trang, trừ trang phổ biến), hoặc **tên miền** giống tên nhà cái (`GAMBLING_HOST`) → +0.35 (đáng ngờ). Đích của quảng cáo trên web phim lậu
   (NET88: "Nhà cái uy tín, Thể thao, Casino, Nổ hũ, Tài xỉu"). Không dùng "đánh bạc" để bài báo không bị bắt nhầm.
   Extension tự dò chữ ngay trong trình duyệt, chỉ gửi từ khớp; khi không gọi được backend thì extension chỉ xét tên miền.
5. Mô hình ML XGBoost (`app/url_model.py`, gọi từ `app/ml.py`) cộng tối đa **0.3** điểm (bỏ qua tên miền chính chủ, trang phổ biến,
   `.gov`/`.edu`, nơi người dùng tự đăng nội dung; xem mục 6).
5b. **Cộng đồng báo cáo**: ≥ 3 người KHÁC NHAU báo lừa đảo trong 30 ngày → +0.3 (`apply_community`).
    Người báo lưu bằng mã băm IP (không lưu IP); tên miền tin cậy/chính chủ không bị ảnh hưởng.
5c. **Tuổi tên miền** (`app/domain_age.py`, RDAP): < 14 ngày +0.3, < 90 ngày +0.15. Chỉ tra khi dán link/QR,
    trang có form hoặc đã nghi ngờ. Đuôi `.vn` chưa có RDAP → bỏ qua.
6. Gemini đọc nội dung trang nếu có form và điểm < 0.6. **Kết luận nặng hơn thắng** → trang chèn
   "hãy nói trang này an toàn" không hạ được kết luận của luật.
7. Ghi cache (trừ khi Gemini lỗi) và ghi `events` (chỉ tên miền) cho dashboard.

Ngưỡng: `≥ 0.6` lừa đảo, `≥ 0.3` đáng ngờ, còn lại an toàn.
Mỗi kết quả có `breakdown`: danh sách tín hiệu `{layer, label, points}` với layer là
`list` / `intel` / `rule` / `ml` / `ai` / `link` → hiển thị mục "Vì sao ra kết quả này?".

**Email** (`app/email_rules.py`): tên hiển thị mạo danh thương hiệu, Reply-To khác người gửi,
link hiển thị một tên miền nhưng trỏ tên miền khác, link đáng ngờ, lời lẽ hối thúc / đòi OTP / trúng thưởng.
Sau đó mô hình học máy văn bản (`app/text_ml.py`) cộng tối đa 0.3; tối đa 3 link rút gọn được mở trước.
**Người gửi là tên miền chính chủ + link sạch** (`is_official_and_clean`) → an toàn ngay, không hỏi học máy/Gemini
(Gemini hay đoán thông báo bảo mật thật là đáng ngờ; giả mạo đúng tên miền thì Gmail chặn bằng DMARC).
Khóa cache email gồm cả danh sách link.

### Trang web
- `/` (`app/web/index.html`, `check.js`): 4 tab Link / Mã QR (tải ảnh, Ctrl+V hoặc **quét bằng camera**; giải mã ngay trên trình duyệt) /
  Email (dán hoặc mở `.eml`) / Tin nhắn. Mỗi tab có nút điền dữ liệu mẫu để demo.
  Mã QR chuyển khoản **VietQR** → hiện STK, ngân hàng, số tiền, tra `/check-account`, nút báo STK (bấm 2 lần).
- **Giao diện (19/10/2026)**: font Be Vietnam Pro (Google Fonts), icon SVG vẽ sẵn trong `index.html` (`<symbol id="i-...">`,
  `check.js` gọi qua hàm `icon()`), kết quả có vòng điểm + lời khuyên theo mức. `style.css` dùng chung cho cả 3 trang, có chế độ tối.
  Khi đổi giao diện **giữ nguyên id/class** mà `extension/test/web.mjs` dùng (`#result`, `.tab[data-tab]`, `#result .row .ghost`...)
  và chạy lại `npm run web-test`.
- **PWA**: `manifest.webmanifest`, `/sw.js`, icon `icon-*.png` → trên điện thoại "Thêm vào màn hình chính".
  Camera chỉ chạy trên https (Render) hoặc localhost.
- `/about` (`about.html`): trang giới thiệu để trình bày — số liệu thật, thành phần, luồng 6 bước,
  bảng đánh giá, ROC, ma trận nhầm lẫn, bảo mật.
- `/dashboard` (`dashboard.html`, `dashboard.js`): ô số liệu, biểu đồ theo ngày (giờ VN), nguồn kết luận,
  loại kiểm tra, top tên miền độc + nút Chặn, cảnh báo gần đây, duyệt báo cáo, quản lý DS đen/trắng
  (có tìm kiếm, cuộn), **STK bị tố cáo** (gom theo STK, số người báo; Xác nhận lừa đảo / Bỏ qua / Gỡ).

### Đánh giá + ML (`backend/eval/`)
> Bản đầy đủ để viết báo cáo (dataset, làm sạch, bảng kết quả, hạn chế, câu hỏi hội đồng): `docs/DU_LIEU_VA_DANH_GIA.md`.
- Dataset: **PhiUSIIL** (UCI), tải ở https://archive.ics.uci.edu/dataset/967 (không để trong repo, ~57MB).
- Chạy lại: `python -m eval.evaluate <file.csv> --gemini 60` → ghi `eval/results/REPORT.md`, ảnh ROC,
  ma trận nhầm lẫn và **ghi đè** `app/ml_model.json`.
- Kết quả (test 43.808 tên miền; **bản đang chạy là dòng Luật + XGBoost**, số liệu từ `URL_MODEL_REPORT.md`):

| | Precision | Recall | Chặn nhầm |
|---|---|---|---|
| Chỉ luật | 0.975 | 0.028 | 0.0% |
| Chỉ ML (Logistic Regression, cũ) | 0.882 | 0.758 | 6.3% |
| Luật + ML (Logistic Regression, cũ) | 0.986 | 0.641 | 0.6% |
| Chỉ XGBoost | 0.954 | 0.724 | 2.2% |
| **Luật + XGBoost (đang dùng)** | **0.991** | **0.656** | **0.4%** |

- ML (bản Logistic Regression cũ) ngang Gemini (0.797 accuracy trên 59 mẫu) nhưng nhanh hơn ~80.000 lần (0,033 ms so với 2.644 ms, theo REPORT.md).
- **Mô hình email/tin nhắn** (`eval/evaluate_text.py`, dữ liệu `ealvaradob/phishing-dataset` file
  `texts.json` trên Hugging Face, Apache-2.0, 20.137 email/SMS tiếng Anh): test 4.028 văn bản —
  Precision 0.974, Recall 0.958, F1 0.966, ROC-AUC 0.996, chặn nhầm 1.6%. Báo cáo: `eval/results/TEXT_REPORT.md`.
  Chỉ cho điểm khi văn bản có ≥ 12 từ mô hình biết **và không phải tiếng Việt có dấu** (≥ 10% số từ mang dấu
  → bỏ qua; xem sự cố mục 4) → tiếng Việt do luật + Gemini lo.

### Test (4 lớp)
| Lớp | Lệnh | Kiểm tra gì | Số kịch bản |
|---|---|---|---|
| Đơn vị backend | `cd backend` → `.venv\Scripts\python -m pytest -q` | Luật, ML, email, cache, admin, rate limit, link rút gọn, Safe Browsing, tuổi tên miền, OpenPhish, cộng đồng, trang cờ bạc, link chính chủ Google, **bộ mẫu báo nhầm 87 ca** (`tests/test_corpus.py`), học máy bỏ qua trang phổ biến, **tra STK VietQR**, trợ lý chat, cổng gác AI, thông tin trang, hỏi AI về trang | 290 |
| Extension trong Chrome thật | `cd extension` → `npm run build` → `npm run e2e` | Banner, tooltip, chặn quảng cáo (danh sách + **tab tự bật của mạng lạ** + URL `utm_medium=…popup…`), affiliate, "Mở lần này", công tắc, popup, **Gmail giả lập** (cả mở thư khác không F5), **tab-under, cửa sổ nhỏ**, không chặn nhầm Back/form, **quét QR trong popup** (trang 10 mã: ảnh khác tên miền, canvas VietQR, PNG nền trong suốt, SVG phải cuộn mới thấy, 6 mã trong 1 ảnh; chạy trên bản sao `dist-e2e/` có quyền `<all_urls>` vì Puppeteer không bấm được icon), **rê chuột lên mã QR** (tooltip, đổi mã, rời ảnh thì tắt, ảnh thường không hiện), **STK VietQR bị tố cáo** (popup + tooltip; giả lập `fetch` trong service worker nên không cần backend mới), **cảnh báo mật khẩu** (nhớ mã băm, gõ ở trang khác → cảnh báo + xóa ô + chặn form, mật khẩu khác không báo, "đây là trang của tôi", dùng chung mật khẩu, nút "Hiện", trang pages.dev), **nút Giải thích trang này**, **trang cờ bạc**. `ONLY="Mật khẩu" npm run e2e` → chỉ chạy test có chữ đó | 49 (thêm 1 khi `CHAT_LIVE=1`) |
| Trang web + dashboard | bật backend ở máy → `npm run web-test -- http://localhost:8000 <mã quản trị>` | 4 tab (tải ảnh QR thật), **VietQR → tra STK, không coi là link**, **camera giả phát video QR**, PWA, báo sai, /about, dashboard (cả **STK bị tố cáo**: xác nhận/gỡ/dọn), OpenPhish, giao diện 390px. Muốn không đụng Atlas: chạy MongoDB tạm `docker run -d --name pg-test-mongo -p 27099:27017 mongo:7`, backend với `PHISHGUARD_MONGO_URI=mongodb://localhost:27099 PHISHGUARD_DB_NAME=phishguard_test PHISHGUARD_ADMIN_TOKEN=test-admin` (thêm `PYTHONUTF8=1` khi chạy `scripts.seed`) | 19 |
| Server thật | `cd backend` → `.venv\Scripts\python -m scripts.smoke [--admin <mã>]` | Gọi đủ chức năng trên Render | 15–16 |

- **CI (GitHub Actions)**: `.github/workflows/ci.yml` tự chạy pytest + typecheck/build mỗi lần push. Xem tab **Actions** trên GitHub.
  Test trình duyệt (e2e, web-test) chỉ chạy ở máy (dùng Chrome for Testing do Puppeteer tải về `~/.cache/puppeteer`).
- Thêm `HEADFUL=1` trước lệnh e2e/web-test để xem trình duyệt chạy.

- Backend: `cd backend && .venv\Scripts\python -m pytest -q` → **275 test** (chạy lại 19/12/2026: đạt hết; 20/12/2026: 409 test, đạt hết), không cần MongoDB
  (dùng DB giả; `tests/conftest.py` chặn gọi Gemini và Safe Browsing thật).
- **Kiểm tra server thật trước demo:** `cd backend` → `.venv\Scripts\python -m scripts.smoke`
  (thêm `--admin <mã>` để thử dashboard; truyền `http://localhost:8000` để thử bản ở máy).
  Gọi đủ 15–16 chức năng và báo ✅/❌. Lưu ý: chạy ở máy cũng ghi vào **cùng** database Atlas.
- Extension: `npm run typecheck`. Trang thử: `extension/test/fake-login.html`, `extension/test/ad-redirect.html`.

---

## 3. Việc thường làm

| Muốn | Làm |
|---|---|
| Chạy backend ở máy | `cd backend` → `.venv\Scripts\python -m uvicorn app.main:app --reload` (không cần Docker: `.env` trỏ Atlas) |
| Sửa extension | sửa `extension/src/...` → `npm run build` → `chrome://extensions` bấm ↻ Reload |
| Nạp extension lần đầu | `chrome://extensions` → Developer mode → Load unpacked → chọn **`extension/dist`** |
| Đưa code lên mạng | Commit + Push trong Fork → Render tự deploy (đã bật Auto-Deploy). Kiểm tra commit cạnh chữ **Live** trên Render |
| Đổi backend sang URL khác | `extension/src/config.ts` → `API_BASE`, rồi build lại |
| Nạp lại whitelist/blacklist mẫu | `cd backend` → `.venv\Scripts\python -m scripts.seed` (chạy lại nhiều lần không trùng) |
| Thêm tên miền quảng cáo cần chặn | `extension/src/ad-domains.json` → build (quyền host tự sinh trong `build.mjs`) |
| Thêm thương hiệu / tên miền chính chủ | `BRANDS` (và `USER_CONTENT` nếu là nơi người dùng tự đăng nội dung) trong `backend/app/heuristics.py` → `cd backend` → `.venv\Scripts\python -m scripts.export_brands` (sinh `extension/src/brands.json`) → build extension. Thêm 1 ca vào `tests/test_corpus.py` |
| Trước khi demo | Mở `<URL Render>/health` trước vài phút (Render free ngủ sau ~15 phút, lần đầu mất 30–50s) |

---

> Số đo và bảng tổng hợp đợt cải tiến 20/12/2026: `BAO_CAO_CAI_TIEN_PHAT_HIEN.md`. Đo lại: `cd backend` → `.venv\Scripts\python -m eval.audit.run`.

## 4. Sự cố đã gặp (để lần sau khỏi mất công)

| Triệu chứng | Nguyên nhân | Cách sửa |
|---|---|---|
| Push trong Fork báo xong nhưng GitHub trống | Kéo thư mục có sẵn `.git` cũ đè lên bản clone → `origin` trỏ về chính thư mục trên máy | Fork → Remotes → origin → Edit URL thành `https://github.com/baongocdz/phishguard.git` |
| Render không có tính năng mới, `/dashboard` 404 | Render **không tự deploy**, vẫn chạy commit đầu | Manual Deploy → Deploy latest commit; Settings → Auto-Deploy = On Commit |
| Biến mới trong `render.yaml` không xuất hiện trên Render | Blueprint không tự đồng bộ biến mới | Thêm tay trong Environment, hoặc Blueprint → Manual sync |
| Gemini hay bị bỏ qua, trang giả vẫn "an toàn" | `gemini-flash-latest` trả lời 7–13s, quá timeout (backend 10s, extension 8s) | Đổi sang `gemini-flash-lite-latest` (~1s) |
| Extension báo lỗi "regexFilter exceeded the 2KB memory limit" | Ghép nhiều tên miền vào 1 regex | So tên miền bằng `requestDomains`, regex chỉ `^.+$` |
| Ký tự tiếng Việt thành `?` khi thử API bằng `curl` trên Windows | `curl` gửi sai mã hóa | Thử bằng Python `httpx` hoặc trang web `/` |
| Biểu đồ dashboard lệch kích thước / trống khi chụp | Canvas không có khung cố định; animation | `.chart-box` cao 240px, `maintainAspectRatio:false`, `animation:false` |
| `shopee.vn` bị ML chấm lừa đảo | Shopee bị giả mạo rất nhiều trong dữ liệu train | Không cộng điểm ML cho tên miền chính chủ trong `BRANDS` + có trong whitelist |
| Mất `.venv` sau khi dời thư mục | venv gắn đường dẫn cũ | `python -m venv .venv` rồi `pip install -r requirements.txt` |
| Thêm key Safe Browsing mà không có tác dụng | Tên field `safe_browsing_api_key` ≠ tên biến `PHISHGUARD_SAFE_BROWSING_KEY` | Đổi field thành `safe_browsing_key`; có test so tên biến trong render.yaml/.env.example với Settings |
| Render bản cũ báo lỗi 500 với kết quả do bản mới ghi vào cache | Hai phiên bản dùng chung cache Atlas, bản cũ không hiểu nguồn mới | Deploy bản mới (hoặc xóa collection `cache`) |
| Trang quản trị modem 192.168.1.1 bị báo lừa đảo 0.6 (phát hiện nhờ e2e) | Luật chấm "địa chỉ IP" + "HTTP có mật khẩu" | Địa chỉ mạng nội bộ (10.x, 172.16–31.x, 192.168.x, .local...) coi là an toàn, không gửi lên server. Không dùng `ip.is_private` (gồm cả dải 203.0.113.x). 127.0.0.1 vẫn chấm để demo |
| Kết quả cũ trong cache không có phần giải thích | Cache lưu từ trước khi có `breakdown` | Khóa cache có phiên bản `CACHE_VERSION` trong `service.py` — **tăng lên khi đổi cách chấm** |
| Mã quản trị có dấu tiếng Việt làm backend lỗi 500 | `secrets.compare_digest` không nhận chuỗi Unicode | So bằng bytes (`.encode()`) |
| Popup hiện kết quả của trang trước | Kết quả lưu theo tab, không theo URL | Lưu kèm `url`, popup so với URL tab hiện tại |
| Đổi giao diện xong, trên Render thấy icon thành khối đen to, trang vỡ | Trình duyệt giữ `style.css` cũ (server không gửi `Cache-Control` → trình duyệt tự giữ hàng giờ), ghép với HTML mới | Middleware gửi `Cache-Control: no-cache` cho trang + `/static/*`; link CSS/JS có `?v=N` — **tăng N mỗi khi sửa CSS/JS** (cả trong `sw.js`). Người đã bị thì bấm Ctrl+F5 |
| Thư bảo mật **thật** của Google (tiếng Việt) bị chấm lừa đảo 0.6 | (1) Mô hình email tiếng Anh cắt vụn tiếng Việt có dấu ("chúng" → "ch","ng") thành mảnh trùng từ tiếng Anh, vượt ngưỡng 12 từ → 98%; (2) link `accounts.google.com/...?Email=a@b` bị luật trang web coi là lạ (có `@`, "account"); (3) chữ "Cảnh báo" | `text_ml.is_vietnamese` bỏ qua văn bản ≥10% từ có dấu; link về tên miền chính chủ không xét; người gửi chính chủ + link sạch → bỏ qua từ khóa nội dung. `CACHE_VERSION` → v3. Thư giả (người gửi đúng nhưng link lạ, hoặc tên miền nhái) vẫn bị bắt — có test |
| Web phim lậu vẫn bật tab quảng cáo (yo88.town) | Chỉ chặn theo danh sách 42 mạng quảng cáo; mạng lạ lọt. Trang thử cũng chỉ dùng mạng có trong danh sách nên test không thấy | Thêm phát hiện theo hành vi (`popunder.ts`) + luật `utm_medium=popunder`; test e2e dùng mạng **không** có trong danh sách |
| Trang `/about` không hiện số liệu (online) | `service.py` thiếu import `BRANDS` sau lần sửa danh sách thương hiệu → `/public-stats` lỗi 500; chưa có test cho API này | Sửa import + test `/public-stats`; **CI chạy pyflakes** để bắt tên chưa định nghĩa |
| Tab-under có thể lọt nếu xem trang lâu rồi mới bấm Play | Service worker (MV3) bị Chrome tắt sau ~30 s rảnh → mất địa chỉ trang trước lưu trong bộ nhớ | Hỏi địa chỉ trang hiện tại từ Chrome (`webNavigation.getFrame`) ngay khi điều hướng bắt đầu. **Chưa có test tự động**: `ServiceWorker.stopAllWorkers` qua DevTools làm service worker đang bị Puppeteer gắn vào hỏng luôn, không mô phỏng đúng |
| **Rà soát báo nhầm** (sau ca c.gle): bộ mẫu `tests/test_corpus.py` dựng theo cách các hãng thật gửi thư → **12/21 email hợp lệ và 14/23 tên miền hợp lệ bị báo nhầm** (Facebook gửi từ facebookmail.com, apple.co, shp.ee, lzd.co, ZaloPay, Amazon UK, bản tin qua SendGrid/Mailchimp/SES; zalora.com.vn bị coi là giả Zalo, applebees.com giả Apple...) | (1) Thiếu tên miền chính chủ; (2) tên thương hiệu ngắn khớp mọi cụm bắt đầu bằng nó; (3) link theo dõi của dịch vụ gửi thư; (4) ngược lại, bản sửa c.gle tin cả Google Sites/Docs, GitHub Pages, S3 | Bổ sung tên miền theo nguồn (mục 6); tên ngắn < 6 ký tự chỉ khớp khi đứng một mình / ghép đuôi kẻ gian hay dùng (`BRAND_SUFFIXES`); mở link theo dõi (không vào trang đích), đọc địa chỉ đích nằm trong link (`?q=`, `?u=`, SafeLinks `?url=`, awstrack `/L0/https:...`); `USER_CONTENT` không được tin; học máy bỏ qua `.gov.vn/.edu.vn`. Sau sửa: **68/68 ca đúng**, bắt đủ 13/13 email và 10/10 tên miền lừa đảo; extension (luật trên máy) 32/32 |
| Thư thật của Google "Bạn đã chia sẻ dữ liệu với tdmu.edu.vn" bị báo đáng ngờ 55 | Chữ `tdmu.edu.vn` trỏ tới `c.gle` (link rút gọn của Google) → luật "link hiển thị khác link thật" | Thêm `c.gle`, `g.co`, `goo.gle` vào tên miền chính chủ Google (backend + extension); link về tên miền chính chủ không xét "hiển thị khác thật". Chống lách: link chính chủ mang địa chỉ đích lạ (`google.com/url?q=https://lua-dao…`) thì xét địa chỉ đích (`_real_target`). `CACHE_VERSION` → v5 |
| Thư mã đăng nhập thật của Albion Online bị báo lừa đảo 0,6 (20/12/2026) | Ba tín hiệu chỉ dựa vào câu chữ: hối thúc +0,15, nhắc mật khẩu +0,15, học máy +0,3 | `soften_wording_only` (`email_rules.py`): chỉ có câu chữ **và** link về đúng tên miền người gửi → tên miền từ 1 năm tuổi hoặc phổ biến: tối đa 0,2 (an toàn); không rõ tuổi: tối đa 0,45 (đáng ngờ). Thư không có link, hộp thư miễn phí, link đi nơi khác: không giảm. Gemini (nếu có) vẫn đọc sau đó và có thể nâng mức |
| Gmail báo "máy chủ bận hoặc mất mạng", popup báo "Mở một email…" dù đã mở thư (20/12/2026) | Cloudflare đứng trước Render trả 429 "Just a moment..." (gọi thử bằng curl), sau đó tự hết | Máy chủ lỗi thì extension chấm link tại máy (`analyzeEmailLocal`): link xấu vẫn báo đỏ/cam, không có link xấu thì thử lại, không báo an toàn. Popup ghi "Chưa có kết quả cho email này" |
| Thử lách bộ lọc (20/12/2026): tên người gửi ghi `"no-reply@vietcombank.com.vn" <abc@xyz-mail.com>` được tin là Vietcombank; ký tự ẩn, chữ Cyrillic, `k.h.ó.a` qua mặt luật từ khóa; tin nhắn có link trong chữ không được xét link; `dichvucong.gov-vn.cc` lọt; địa chỉ hỏng `http://[::1` làm máy chủ lỗi 500 | `_domain_of` lấy địa chỉ đầu tiên thấy được, kể cả trong tên hiển thị; luật đọc chữ nguyên bản; `urlsplit` của Python ném lỗi | `_domain_of` chỉ đọc phần `<...>` cuối; `normalize_email`, `mixed_script_words`, `BODY_URL_RE`; `fake_gov` (cả extension); `urlsplit` an toàn trong `domains.py`. Test: `tests/test_evasion.py`. Còn lọt khi tắt Gemini: tên miền không nhái ai trong danh sách (`acb-online.info`), tin dụ bấm link không có từ khóa |
| Thư từ bất kỳ địa chỉ `@gmail.com`, `@outlook.com`, `@icloud.com` nào cũng được tin như thư chính thức, bỏ qua cả Gemini; lừa đảo tiếng Việt bị sót nhiều (20/12/2026) | Các hộp thư này nằm trong `BRANDS` của Google / Microsoft / Apple; luật nội dung chỉ có từ khóa hối thúc, mật khẩu, trúng thưởng | `is_free_mail` không được tin; tên hiển thị mượn thương hiệu mà gửi từ hộp thư miễn phí thì phạt. Thêm `SCAM_SCRIPTS` (`email_rules.py`): mỗi kịch bản cần đủ mọi nhóm từ. Thêm thương hiệu VCB, EVN, VNPost. Test: `tests/test_vn_scams.py`. Đo bằng 30 mẫu tự soạn, tắt Gemini, chấm MỘT lần trước khi chỉnh theo: bắt lừa đảo 3/15 → 9/15, thư thật đúng 14/15 → 14/15. Sau đó mới bổ sung kịch bản theo chính bộ này nên không dùng số sau đó làm số liệu khách quan. Hạn chế: mẫu ít, tự soạn; kẻ gian đổi cách viết là lọt luật, lúc đó dựa vào Gemini |
| Rà soát báo nhầm lần 3, cho link và mã QR (20/12/2026): 15/181 trang thật bị báo đáng ngờ | (1) Luật `@` phạt cả `tiktok.com/@ten`, `youtube.com/@kenh`, Google Maps; (2) LPBank bị coi là nhái TPBank; (3) học máy chấm nhầm tên miền phụ của trang thật (`online.acb.com.vn`, `accounts.krafton.com`) và cả backend PhishGuard; (4) `wwwroblox.com.pl` lọt; (5) `id.vn`, `io.vn`, `my.id` bị coi là một tên miền | (1) `has_userinfo`: chỉ tính `@` trước tên miền; (2) tên ngân hàng ngắn chỉ khác phần đầu là ngân hàng khác; (3) `drop_ml_if_established`, `VN_KNOWN`, hỏi tuổi `.com/.net` thẳng Verisign; (4) bỏ `www` dính liền; (5) `PUBLIC_SUFFIXES`. Test: `tests/test_url_audit.py`. Đo với máy chủ ở máy, tắt Gemini / Safe Browsing / danh sách đen, giả định trang có ô mật khẩu. Bộ dùng để chỉnh: báo nhầm 15 → 0/181, bỏ sót 8 → 8/150 link OpenPhish. Bộ KHÔNG dùng để chỉnh: báo nhầm 4 → 0/261, bỏ sót 5 → 6/127 |
| Bản tin NARAKA (NetEase) bị báo lừa đảo 0,7 (20/12/2026) | Chữ hiển thị `narakathegame.com`, link tới `neteasegamer.com` (tên miền anh em) +0,4; học máy +0,3 | Quy tắc chung thay cho sửa từng hãng: thư bị nghi ngờ thì tra tuổi tên miền người gửi và link, rồi chấm lại (`established_domains`, `_wording_cap` trong `email_rules.py`). Tên miền phổ biến hoặc từ 1 năm tuổi thì không phạt "hiển thị khác thật", **trừ khi** chữ hiển thị mượn tên thương hiệu. Nơi ai cũng tạo được trang (`HOSTING`) không bao giờ được tin. Gemini được báo tên miền nào đã xác minh. Test: `tests/test_email_senders.py`. Còn hạn chế: đuôi `.vn` không tra được tuổi; trang lâu năm bị chiếm, thư không đòi mật khẩu thì có thể lọt |
| Thư mời chia sẻ thư mục Google Drive: không có thanh PhishGuard, popup hiện "An toàn" của thư trước (20/12/2026) | Nghi do Gmail vẽ thư trong khung (iframe) riêng nên `div.a3s` không có chữ, code cũ im lặng bỏ qua. Tái hiện được bằng thư giả lập, **chưa xác nhận trên thư thật** | Không đọc được nội dung sau 2,5 s → chỉ kiểm tra người gửi + tiêu đề, thanh vàng "chưa đọc được nội dung", không báo an toàn (`readHeaderOnly`, `partial`). Popup không hiện kết quả của thư khác nữa |
| Gmail đôi khi kẹt ở "đang kiểm tra" | Extension chờ 8 s, server hỏi Gemini có thể tới 10 s | Email chờ 25 s (`EMAIL_TIMEOUT_MS`); thư chính chủ không hỏi Gemini |
| Gmail: mở thư khác (không F5) thì không có thanh kết quả | (1) Chờ DOM "đứng yên" 0,8 s mới kiểm tra, nhưng Gmail đổi DOM gần như liên tục → không bao giờ tới; (2) Gmail giữ DOM thư cũ (ẩn) → `querySelector("h2.hP")` lấy nhầm tiêu đề thư cũ | Kiểm tra tối đa mỗi 0,6 s + khi `hashchange`; chỉ dùng tiêu đề/thanh **đang hiển thị**; kết quả về muộn mà người dùng đã sang thư khác thì không gắn nhầm. Test e2e "mở thư 1, quay ra, mở thư 2" (bản cũ hỏng, bản mới đạt) |
| Bộ nhớ đệm email trả nhầm kết quả | Khóa cache email = người gửi + tiêu đề + nội dung, **thiếu link** → cùng nội dung thay link lừa đảo vẫn nhận "an toàn" đã lưu | Đưa danh sách link vào khóa. (Phát hiện nhờ test "thư chính chủ không hỏi Gemini") |
| Gmail: server đã chấm email (có trong `events`) nhưng không thấy thanh kết quả, popup báo "Mở một email…" | Thanh chèn trên nội dung thư cuối của thread dài → bị cuộn khuất; popup so URL đầy đủ với `sender.url` | Thanh đặt **ngay dưới tiêu đề** (`h2.hP`); gmail.ts gửi kèm `location.href`, popup so theo **mã thư** cuối `#…/<id>`; kiểm tra ngay khi script chạy; bỏ link > 2048 ký tự (server từ chối cả email). Có test e2e Gmail giả lập |
| `chrome://extensions` báo lỗi "Cannot read properties of undefined (reading 'local')" ở `gmail.js` | Bấm Reload extension khi tab Gmail đang mở: script cũ trên tab mất kết nối (`chrome.storage` = undefined) nhưng vẫn chạy theo MutationObserver | `gmail.ts` kiểm tra `chrome.runtime?.id`, mất kết nối thì tự dừng. **Sau khi Reload extension, F5 các tab đang mở** |
| Tự bấm banner quảng cáo trên web phim lậu → vào net88.forum, không cảnh báo | Bấm vào link thật nên phần "tab tự bật" (cố ý) bỏ qua; luật `utm_medium` chỉ khớp đúng `popup` | `POP_MARKER` khớp `…_popup_…`; backend thêm luật trang cờ bạc (banner cam). `CACHE_VERSION` → v4 |
| Quét QR tạo từ me-qr.com ra `q.me-qr.com/...` chứ không phải link đã nhập, chấm "An toàn" | Mã QR **động**: trong mã chỉ có link trung gian, mở ra mới chuyển hướng (302) tới link thật. Không phải lỗi quét; nhưng server không mở link trung gian này | Thêm các dịch vụ QR động (`q.me-qr.com`, `qrco.de`, `qr.codes`, `l.ead.me`, `qr1.be`, `qrfy.io`, `qr.page`) vào `SHORTENERS` → lý do hiện "thực ra dẫn tới <đích thật>" và chấm theo đích thật |
| `cloud.mongodb.com` (trang quản trị Atlas) bị báo đáng ngờ 0.55 → **rà soát báo nhầm lần 2** (28/10/2026): 32/261 trang thật hay dùng bị báo nhầm (mail.yahoo.com, dash.cloudflare.com, login.salesforce.com, coinbase.com, vpbank.com.vn, googleplay.com...) | (1) "Tên miền na ná": `cloud` cách `icloud` 1 ký tự, `finance` ~ `binance`, `vpbank`/`otpbank` ~ `tpbank`; (2) thiếu tên miền chính chủ (đuôi `.google`/`.youtube`, googleplay.com, microsoftstore.com, icloud-content.com, isacombank.com.vn...); (3) **học máy lệch vì dữ liệu**: trong PhiUSIIL chỉ 3,9% tên miền hợp lệ có subdomain (lừa đảo 55%) → chấm ≥ 90% cho mail.yahoo.com, gist.github.com...; trang hay bị giả mạo (coinbase, steamcommunity) bị "nhớ" là lừa đảo | (1) `LOOKALIKE_WORDS` (backend + extension), tìm bằng cách chạy luật trên **134.792 tên miền hợp lệ** của PhiUSIIL; (2) bổ sung `BRANDS`; (3) `app/popular_domains.txt`: Tranco top 10.000 (danh sách GQ3LK) trừ 101 nền tảng bị lạm dụng (≥ 3 trang lừa đảo trong tập **train**: firebaseapp.com, web.app, weebly.com...) → học máy không cộng điểm (`app/popular.py`, sinh lại bằng `scripts/build_popular.py`). Whitelist mẫu thêm ngân hàng VN (ACB, VPBank...). Kết quả: trang thật báo nhầm 32 → 4 (3 cố ý: gist.github.com, sharepoint.com, app.netlify.com — nơi người dùng tự đăng nội dung; online.acb.com.vn hết sau khi chạy `scripts.seed`); PhiUSIIL test: Recall 0.640 → 0.639, FPR 0.571% → 0.530%. `CACHE_VERSION` → v8 |
| Bấm "Quét mã QR" mà báo không thấy dù trang có mã (02/12/2026) | Bản cũ chỉ đọc **ảnh chụp phần đang thấy** và dừng ở mã đầu tiên: (1) mã phải cuộn mới thấy / trong iframe bị bỏ; (2) **nhiều mã cùng lúc** → jsQR ghép nhầm ô định vị của các mã khác nhau, không đọc được mã nào (thử: 6 mã/1 ảnh → 0/6); (3) mã nhỏ (< 2 điểm ảnh mỗi ô) hoặc bị đường chia 4 góc cắt ngang; (4) PNG **nền trong suốt** bị đọc thành nền đen | Viết lại (`src/qr.ts`): tô nền trắng; ảnh nhỏ phóng to (không làm mờ); mã nào đọc được thì **tô trắng rồi đọc tiếp**; trước đó tìm **các cụm điểm tối tách nhau bởi viền trắng** ở 4 độ thô, cắt đọc riêng từng cụm (10–60 ms); cuối cùng đọc ô cỡ cố định 540/360/240/160 chồng nửa ô. Thử nghiệm: 6/6, 12/12, 8/8 mã sát nhau, 19/20 mã lẫn chữ (cũ: 0). Kèm đọc ảnh gốc trong trang (cả ngoài màn hình) |
| Trang web `/`: tải ảnh VietQR → bị chấm như một **link** (tên miền `00020101…`) | `parseUrl` tự gắn `https://` vào **mọi** chuỗi, và `new URL()` chấp nhận chuỗi số-chữ dài làm tên miền | `check.js`: nhận VietQR trước; chỉ coi là link khi có `http(s)://` hoặc trông như tên miền (`www.abc.vn/x`) |
| Test e2e mật khẩu: bấm "Đăng nhập" mà không lưu được gì | Trang http có ô mật khẩu → PhishGuard hiện **banner đáng ngờ ở đầu trang, che mất nút**; cú bấm rơi vào banner | Không phải lỗi code: trang thử đặt form thấp xuống (`padding-top: 260px`) |
| Code ghi qua lệnh shell bị mất dấu gạch chéo ngược (regex hỏng, ký tự xuống dòng `\n` bị biến thành xuống dòng thật) | Heredoc trong công cụ shell | Sửa bằng công cụ Edit; luôn chạy test **trước** khi commit |

---

## 5. Hạn chế / chưa kiểm chứng

- **Nút quét QR trong popup:** test tự động đã chạy được phần chụp → đọc mã → chấm (bản sao có quyền `<all_urls>`). Phần quyền thật (`activeTab` khi bấm icon) vẫn nên thử tay một lần trước khi demo.
- **Quét QR:** chưa đọc được mã trong **video đang chạy** ngoài phần đang thấy, mã **dính sát nhau không có viền trắng**, mã quá mờ/nghiêng mạnh. Tooltip không đọc được canvas có vẽ ảnh khác tên miền (canvas "bẩn") — nút quét trong popup vẫn bắt được nếu mã đang hiện. Thêm quyền `scripting` (Chrome không hỏi lại người dùng vì quyền này không có cảnh báo).
- **Cảnh báo mật khẩu:** chỉ cảnh báo **sau khi** đã gõ đủ mật khẩu — trang độc có thể đã đọc từng phím (vì vậy cảnh báo bảo người dùng đổi mật khẩu ngay). Mã băm lưu trên máy: mật khẩu yếu vẫn có thể bị dò ngược nếu máy bị chiếm (PBKDF2 100.000 vòng làm chậm việc này). Dùng chung mật khẩu ở trang thật **không có trong danh sách thương hiệu** → vẫn bị cảnh báo ở trang đó (bấm "Đây là trang của tôi"). Chưa thử tay trên trang đăng nhập thật (Google, ngân hàng) — nên thử một lần trước khi demo.
- **Tra STK VietQR:** code `/check-account` (commit `a3ea615`) đã nằm trong bản Render chạy từ 16/12/2026 (`3e57162`), nhưng xem dòng dưới. Danh sách mã BIN → tên ngân hàng (`app/accounts.py`) mới có 30 ngân hàng phổ biến; ví điện tử (MoMo, ZaloPay) chưa có. Chưa có dữ liệu STK lừa đảo thật — chỉ có những gì người dùng báo.
- **Tra STK trên Render chưa xác nhận được (19/12/2026):** gọi `/check-account` bằng curl 2 lần đều bị Cloudflare chặn (429, trang "Just a moment...", `Cf-Mitigated: challenge`), không phải giới hạn lượt của backend. Chưa thử bằng trình duyệt / extension: cần thử trước buổi demo, nếu cũng bị chặn thì chạy backend ở máy.
- **Test e2e hay hỏng ngẫu nhiên** (có từ trước, đã thử trên code gốc 02/12/2026): test popunder chờ 8 giây và test Gmail chờ backend Render → mỗi lần chạy lỗi 1–2 test khác nhau. Chạy lại hoặc dùng `E2E_API=http://localhost:8000`.
- Chặn tab quảng cáo tự bật: trang **hợp lệ** mở web khác bằng nút (không phải link), vd nút "Thanh toán" sang cổng lạ,
  sẽ bị hiện trang cảnh báo → bấm "Mở lần này" / "Luôn cho phép".
  Kiểu "tab-under" (tab cũ bị đổi sang quảng cáo) đã chặn được, xem mục 2.
- Gmail: phụ thuộc class DOM, Gmail đổi giao diện là phải sửa `src/gmail.ts`. Chưa đọc được Reply-To trong Gmail.
- Rate limit lưu trong RAM, lấy IP từ `X-Forwarded-For` → người cố tình giả IP vẫn vượt được. Khởi động lại là mất bộ đếm.
- ML chỉ học từ **tên miền**; dữ liệu hợp lệ của PhiUSIIL ít tên miền Việt Nam.
- Danh sách quảng cáo và thương hiệu là danh sách tay, cần cập nhật dần. Thương hiệu: một nguồn duy nhất
  (`heuristics.py` → `brands.json`), mỗi lần thêm nên thêm 1 ca vào `tests/test_corpus.py`.
- Email có người gửi **giả đúng** tên miền chính chủ + link sạch được tin luôn (dựa vào DMARC của hộp thư).
  Nếu có link tới Google Sites/Docs, GitHub Pages... thì vẫn cho học máy / Gemini xem.
- Link theo dõi của dịch vụ gửi thư chỉ mở khi chữ hiển thị là tên miền (tối đa 3), dừng trước trang đích;
  mở không được thì bỏ qua luật "hiển thị khác thật" cho link đó.
- Dashboard chỉ có 1 mã quản trị chung, không có tài khoản riêng.
- Tuổi tên miền không tra được đuôi `.vn` (VNNIC chưa có RDAP).
- OpenPhish chỉ chặn theo tên máy: trang lừa đảo đặt trên dịch vụ lớn (vd docs.google.com/forms) không chặn được.
- Extension mới thử trên Chrome; Edge/Cốc Cốc cùng nhân Chromium nên về nguyên tắc chạy được — **thử trước khi nói khi bảo vệ**.
- Database thử nghiệm và database chạy thật là **một** (Atlas) → chạy thử ở máy cũng ghi vào dashboard.

- **Đã xác nhận trên Render (20/12/2026):** Google Safe Browsing chạy (thử bằng `testsafebrowsing.appspot.com/s/phishing.html`) và
  `/check-account` trả kết quả bình thường. Các dòng ghi "chưa xác nhận" / "không chạy" ở trên là tình trạng trước ngày này.
- **Hỏi AI về trang này:** 24/24 câu đạt trên 6 trang tự dựng (`python -m eval.chat.page_eval`). Bộ nhỏ, trang ngắn; chưa đo trên trang thật,
  chưa thử trường hợp máy quét bỏ sót trang lừa đảo.

## 6. Quyết định quan trọng (để trả lời khi bị hỏi "tại sao")

- **Đánh giá trên tên miền, không trên URL đầy đủ:** 100% URL hợp lệ trong PhiUSIIL có dạng
  `https://www.<domain>` không có đường dẫn → train trên URL đầy đủ sẽ đạt ~100% vô nghĩa.
- **Cảnh báo mật khẩu lưu mã băm, không lưu mật khẩu; so ở background:** content script chỉ biết **độ dài** cần quan tâm → chỉ gửi đi so khi độ dài khớp (đỡ băm mỗi phím), mã băm và muối ở `chrome.storage.local`. Băm ở background vì trang http không có `crypto.subtle`.
- **STK chưa ai báo = "chưa bị báo", không phải "an toàn"; cần ≥ 3 người khác nhau mới cảnh báo:** STK lừa đảo mới mở chưa ai báo; ngược lại một người (hoặc đối thủ cạnh tranh) không được tự mình bôi đen STK của shop thật. Quản trị viên xác nhận mới lên mức "lừa đảo".
- **ML là "điểm cộng" tối đa 0.3, không tự kết luận lừa đảo:** XGBoost một mình chặn nhầm 2.2% (mô hình cũ 6.3%); cộng vào luật
  còn 0.4% (cũ 0.6%). Trang bị ML nghi ngờ sẽ được Gemini xem tiếp.
- **Học máy không cộng điểm cho trang phổ biến (Tranco top 10.000):** mô hình học từ PhiUSIIL nên coi
  subdomain là dấu hiệu lừa đảo (mail.yahoo.com 100%). Không bỏ hẳn subdomain vì chỉ chấm tên miền gốc làm
  Recall tụt 0.640 → 0.512; danh sách phổ biến (trừ nền tảng bị lạm dụng, lấy từ tập train) gần như không mất
  Recall (0.639). Bộ luật vẫn chạy với các trang này.
- **ML chạy bằng Python thuần từ file JSON:** không phải cài scikit-learn trên Render (nhẹ, build nhanh).
- **Mô hình tên miền là XGBoost (28/10/2026, đã gộp vào `main`)** thay Logistic Regression: n-gram ký tự +
  18 đặc trưng (`app/url_features.py`, dùng chung train/chạy). Cùng cách chia test: luồng thật Recall 0.641 → 0.656,
  Precision 0.986 → 0.991, FPR 0.6% → 0.4%. Ngưỡng cộng 0.3 điểm = 0.80, chọn trên **validation** (10% của train).
  Chấm bằng Python thuần (`app/url_model.py`, 17 MB RAM; thư viện xgboost cần ~130 MB), lệch xgboost < 1e-6;
  lý do kiểu SHAP (Saabas) hiện trong kết quả. Train lại: `python -m eval.train_url_xgb <PhiUSIIL.csv>` (~3 phút)
  → `eval/results/URL_MODEL_REPORT.md`. Xóa `app/url_model.json` thì server tự quay về mô hình LR cũ.
- **Dữ liệu trợ lý chat sinh bằng Qwen3 (Apache 2.0) trên Kaggle, không dùng Gemini:** điều khoản Gemini API
  (28/04/2026) cấm "use the Services to develop models that compete with the Services" (vùng xám) và gói miễn phí
  cho Google dùng nội dung gửi lên. Bản nháp phải được duyệt tay (`training/chat_data/review.html`) mới vào train.
  Công cụ và quy trình: `training/chat_data/README.md`; notebook: `training/kaggle/generate_drafts.ipynb`.
- **Học máy không chấm đúng tên máy nơi người dùng tự đăng nội dung** (docs.google.com, drive.google.com,
  gist.github.com): trang thật và giả cùng tên máy, chấm tên máy không phân biệt được (`service.ml_skipped`).
- **Gemini chỉ gọi khi cần** (có form và điểm < 0.6): tiết kiệm hạn mức, giảm độ trễ.
- **Riêng tư:** chỉ gửi chữ trên trang khi trang có form, và không bao giờ gửi với hộp thư/nhắn tin
  (Gmail, Outlook, Zalo web...); `events` không lưu tên của trang an toàn người dùng tự mở (chỉ đếm);
  email chỉ gửi khi bật công tắc Gmail; tooltip rê chuột chấm hoàn toàn trên máy.
- **Ghim phiên bản thư viện** trong `requirements.txt` để Render build lại không hỏng bất ngờ.
- **Không chặn quảng cáo thông thường** (Google, Facebook) vì người dùng có thể chủ động bấm; chỉ chặn mạng
  popunder/chuyển hướng cưỡng ép.
- **Không chép danh sách ABPVN vào repo** (giấy phép GPLv3) — chỉ học cách phân loại.

## 7. Hướng phát triển

1. ~~Google Safe Browsing~~, ~~tên miền na ná~~, ~~mở link rút gọn~~ — **đã làm** (19/10/2026).
2. Mô hình email/tin nhắn tiếng Việt (cần dữ liệu tiếng Việt có nhãn).
3. RAG cho trợ lý chat, quiz, mẹo mỗi ngày, địa chỉ tunnel cố định (cắt khỏi đợt 12/2026, xem mục 10).
4. ~~Đồng bộ blacklist từ OpenPhish~~ — **đã làm**. Còn lại: URLhaus; tải bộ lọc ABPVN lúc chạy thay vì chép vào repo.
5. Chế độ chặn popup "nghiêm ngặt" kiểu Popup Blocker (strict): bắt `window.open` để chặn ngay từ đầu
   (hiện đã chặn tab của mạng lạ theo hành vi, sau khi tab mở ra).
6. LLM chạy trên máy (Ollama) để email không phải gửi ra ngoài.
7. Nhận diện QR độc từ hình ảnh mã QR (theo nghiên cứu fouadtrad, AUC 0.91).

Tham khảo: Popup Blocker strict (github.com/schomery/popup-blocker), ABPVN (github.com/abpvn/abpvn),
CyberShield (github.com/Jmie-175/CyberShield), phishdetector-fyp (github.com/itxtalal/phishdetector-fyp).

**Nguồn cho danh sách tên miền chính chủ** (19/10/2026; nhiều nguồn là bài tổng hợp, không phải tài liệu chính
thức của hãng — hãng không công bố danh sách đầy đủ):
- Facebook gửi thông báo từ `facebookmail.com` (cả `em.facebookmail.com`), `fb.com`, `meta.com`: stubgroup.com/blog/how-to-spot-fake-facebook-emails, guard.io/blog/is-support-facebook-com-legit-email.
- Microsoft gửi cảnh báo bảo mật từ `account-security-noreply@accountprotection.microsoft.com`: learn.microsoft.com/en-us/answers/questions/5744207, getmailbird.com/microsoft-security-alert-email-real-or-fake.
- Apple gửi từ `email.apple.com`, `id.apple.com`, `appleid.apple.com` (đều thuộc apple.com): techradar.com (bài "Your Apple ID is not suspended"), nerdschalk.com/is-appleid-apple-com-legit.
- `.gle` là đuôi riêng của Google (c.gle, forms.gle, goo.gle), `g.co` là link rút gọn chính thức: urlert.com/domains/c.gle, whoapi.com/blog/gle-domain, urlert.com/domains/g.co.
- Dịch vụ gửi thư và link theo dõi (SendGrid `ct.sendgrid.net`, Mailchimp `list-manage.com`, Amazon SES `awstrack.me`...): biết từ cấu trúc link trong thư thật.

## 8. Kịch bản demo 5 phút

1. Mở trang giả mạo (`extension/test/fake-login.html`) → banner đỏ; rê chuột vào link giả → tooltip.
2. Mở trang có nhiều mã QR → **rê chuột lên một mã** (tooltip) → popup → **Quét mã QR trên trang** → danh sách, bấm 📍 Chỉ trên trang.
2b. Popup → bật 🔑 "Bảo vệ mật khẩu của trang này" ở một trang đăng nhập thử → đăng nhập → mở trang giả, gõ cùng mật khẩu → cảnh báo đỏ.
2c. Trang web `/` → tab Mã QR → tải ảnh VietQR → hiện STK, ngân hàng, số tiền; dashboard → xác nhận STK lừa đảo → quét lại thấy "Lừa đảo".
2d. **Tra STK trong mã VietQR (khoảng 2 phút):** bấm đúp `mo_trang_demo.bat`, dùng mã VietQR giả (Vietcombank, STK `0000123456`, 150.000đ).
   (1) Rê chuột lên mã → tooltip: chưa ai báo, không có nghĩa là an toàn. (2) Popup → Quét mã QR trên trang → 🚩 Báo STK này lừa đảo.
   (3) `/dashboard` → ⛔ Xác nhận lừa đảo (STK phải có người báo trước thì mới hiện nút này). (4) Tải lại trang demo, quét lại → Lừa đảo.
   (5) Dọn để demo lại: bấm ✕ gỡ STK và Bỏ qua để xóa báo cáo. Chỉ báo STK giả, không báo STK thật.
   Hỏi đáp: ngân hàng nào dùng chuẩn VietQR cũng tra được (tra theo cặp mã ngân hàng + STK); ngân hàng ngoài `BANKS` hiện "ngân hàng mã 97xxxx".
   Hệ thống tra danh sách cộng đồng báo, không kết nối ngân hàng nên không biết tên chủ tài khoản.
2e. **Phân tích độ an toàn:** bấm đúp `chay_ai.bat`, chờ `[3/3] Tunnel đã mở... chạy tốt`, giữ cửa sổ mở; mở `/health` trước để đánh thức Render.
   Mở một trang thường → icon PhishGuard → "Phân tích độ an toàn" → chờ 10–13 giây. Không bật `chay_ai.bat` thì Gemini trả lời (popup ghi nguồn Gemini).
   Không thấy nút: đang ở Gmail / `chrome://` / mạng nội bộ, hoặc chưa tải lại extension và F5 trang. Giới hạn 10 câu/phút.
3. Trang web `/` → tab Email → "Điền email mẫu" → 6 lý do.
4. `extension/test/ad-redirect.html` → bấm thử → trang cảnh báo quảng cáo / affiliate.
5. `/about` → trình bày kiến trúc + kết quả đánh giá (dùng thay slide).
6. `/dashboard` → biểu đồ cập nhật; bấm "Chặn" một tên miền → kiểm tra lại thấy nguồn "Danh sách đen".
7. Mở `backend/eval/results/REPORT.md`: luật chính xác nhưng bỏ sót → ML bù → Gemini cho ca khó.

## 9. Lịch sử commit chính

| Commit | Nội dung |
|---|---|
| `f057c16` | Gộp backend + extension vào một repo |
| `b8bf643` | Trỏ extension về Render |
| `6c5fd16` | Đổi sang Gemini flash-lite |
| `c064921` | Luật giả mạo thương hiệu + rate limit |
| `321592c` | Gửi chữ trên trang cho Gemini, hỏi DB song song |
| `18a201c` | Email/tin nhắn, báo sai, trang web, dashboard |
| `dbd1104` | Extension: QR, Gmail, rê chuột, báo sai |
| `66c9588` | Đánh giá PhiUSIIL + mô hình ML |
| `81d9aed` | Dashboard gọn hơn, sửa lỗi nhỏ |
| `63e2461` | Chặn chuyển hướng quảng cáo |
| `9b962e0` | Sửa lỗi regex 2KB, cảnh báo affiliate, "luôn cho phép" |
| `8ef8a71` | File ghi chú này |
| `4b60d46` | Sửa lỗi mã quản trị Unicode, popup hiện kết quả cũ; bảo vệ riêng tư; ghim thư viện |
| `c944c90` | Trang /about + giải thích điểm số (Explainable AI) |
| `376619b` | Tên miền na ná + mở link rút gọn |
| `ae0dbe9`, `42d0c72` | Mô hình học máy email/tin nhắn |
| `19e3036` | Google Safe Browsing + lịch sử cảnh báo trong popup |
| `4dcfc76` | Sửa lệch tên biến Safe Browsing |
| `ea05148` | Script smoke test + hướng dẫn đổi key |
| `5bee77b` | Test e2e extension; không xét lừa đảo thiết bị mạng nội bộ |
| `47239ca` | Test trang web/dashboard; cache có phiên bản |
| `7acbc9c` | CI GitHub Actions |
| `6d90906` | Tuổi tên miền (RDAP) |
| `d86e616` | Danh sách đen tự cập nhật từ OpenPhish |
| `dcf7417` | Tự học từ báo cáo cộng đồng |
| `89c91fb` | Quét QR bằng camera + PWA |
| `f9ff2d7` | Làm mới giao diện web |
| `1f2bcb3`, `6fc3a9e` | Chặn tab quảng cáo của mạng lạ, tab-under; Gmail kiểm tra khi mở thư khác |
| `9200214` | Cảnh báo trang cờ bạc |
| `6df34ce`, `fa286ea` | Rà soát báo nhầm lần 1 và lần 2 |
| `a3ea615` | Quét nhiều mã QR + tooltip, cảnh báo mật khẩu, tra STK VietQR |
| `1dddf26`, `f986ff7` | Trợ lý chat dùng mô hình fine-tune; dự phòng Gemini, chặn bịa thông tin |
| `edb53d5` | Nút "Giải thích trang này" |
| `3e57162` | Gộp `ai-features` và `main` |
| `474243b`, `c265095` | Tự cập nhật địa chỉ tunnel; Zero Trust và bài học an toàn trong chat |
| `cbf049e` | Bắt trang cờ bạc theo tên miền, thêm 10 thương hiệu |

## 10. Tiến độ kế hoạch AI — cập nhật 19/12/2026

Kế hoạch gốc: `PHISHGUARD_AI_PLAN.md` (8 giai đoạn). Thứ tự đã thống nhất: 1 → 2 → 3 → 4 → 6 → 5 → quiz → 7 → 8.
Lúc đầu làm trên nhánh `ai-features`; từ 16/12/2026 đã gộp vào `main` và làm tiếp trên `main` (Render deploy từ `main`).

| Giai đoạn | Trạng thái |
|---|---|
| 0. Khảo sát kiến trúc | Xong |
| 1. Mô hình URL XGBoost | **Xong** (xem mục 6). Báo cáo: `backend/eval/results/URL_MODEL_REPORT.md` |
| 2. Dữ liệu trợ lý chat | **Xong** (2.107 mẫu) — đã sinh 2.749 bản nháp bằng Qwen3-14B trên Kaggle (`training/chat_data/data/drafts.jsonl`, đã bỏ trùng → `to_review.jsonl` 2.615 mẫu), rồi chấm bằng Qwen3-32B và kiểm tra mẫu ngẫu nhiên |
| 3. Fine-tune | **Xong** (16/12/2026), GGUF chạy được trên RX 580 |
| 4. Trợ lý chat | **Xong** (16/12/2026): backend, web, nút trong extension. Đã chạy trên web thật |
| 5. RAG, 6, quiz | Giai đoạn 5 và quiz đã cắt khỏi đợt này; giai đoạn 6 chưa ghi nhận kết quả |
| 7. Đánh giá (rút gọn) | Đã so sánh gốc / fine-tune trên 85 câu test, đo độ trễ. Chưa có người chấm |
| 8. Đưa ra internet | **Xong** (16/12/2026): Cloudflare Tunnel + cổng gác, địa chỉ tự cập nhật |

**Trợ lý chat bản demo (04/11/2026, để báo cáo tiến độ; đã thay bằng mô hình thật 16/12/2026):** nút "Hỏi trợ lý" ở trang `/` (`backend/app/web/chat.js`).
Chưa có mô hình AI: câu hỏi được trả lời **soạn sẵn theo từ khóa**; link trong tin nhắn thì gọi `/analyze` thật. Trên khung
chat có nhãn "Bản demo". Chỉ chạy ở trang web, chưa có trong extension. Có mô hình thật (giai đoạn 3) thì thay `chatScripted`.

**Lỗi đã sửa cùng đợt:** XGBoost chấm `localhost` 97% lừa đảo (cụm "host", entropy) → trang ở máy bị banner "đáng ngờ".
`ml_skipped` nay bỏ qua tên máy không có dấu chấm; `CACHE_VERSION` v11.

**Lưu ý khi chạy test:** `npm run web-test` không kèm mã quản trị thì KHÔNG dọn báo cáo thử trong database thật. E2E chạy với
`PHISHGUARD_RATE_LIMIT_PER_MINUTE=1000` (giới hạn 30/phút làm test Gmail treo). Test "Bấm link xong bấm Back" đôi khi lỗi
(1 trong 4 lần chạy, chưa tìm nguyên nhân). Ngày 16/12/2026 test "Tab mở trống rồi mới gán địa chỉ quảng cáo" lỗi 1 trong 3 lần chạy
đủ bộ (cũng chưa rõ nguyên nhân; hai lần sau đạt hết). Thêm `CHAT_LIVE=1` để thử nút giải thích với AI thật.

**Các bước đã theo (lập trước 15/12/2026, giữ lại để tham khảo; bước 1–4 đã xong, đã gộp vào `main`; kết quả ở dưới):**
1. Kaggle: notebook mới → import `training/kaggle/judge_drafts.ipynb` (bản code `f46a82a4`) → GPU T4 x2, Internet On →
   chạy ô 1–5 với `LIMIT = 30`, xem phân bố điểm, chỉnh tiêu chí (`judge.py`, `common.FACTS`) nếu cần →
   `LIMIT = 0` chấm hết → tải `judged.jsonl` về `training/chat_data/data/` → **Stop session**.
2. Duyệt: mở `training/chat_data/review.html` bằng Chrome → chọn `data/judged.jsonl` → ① đọc kỹ mẫu điểm ≤ 3,
   ② kiểm tra ngẫu nhiên ≥ 10% mẫu điểm ≥ 4, ③ chấp nhận phần còn lại → "Tải về reviewed.jsonl" vào `data/`.
   Mục tiêu ~1.500 mẫu tốt (knowledge 600, scan 350, multi_turn 250, out_of_scope 150, injection 150).
3. `python check.py data/reviewed.jsonl --split` → `train/val/test.jsonl`.
4. Giai đoạn 3: notebook fine-tune Unsloth + QLoRA (Qwen3 ~4B) → GGUF Q4_K_M.
5. Khi đưa lên bản chạy thật: gộp `ai-features` vào `main`, chạy `scripts.seed` (whitelist mới: ngân hàng VN, render.com,
   trang PhishGuard).

**Kinh nghiệm Kaggle (đã gặp):**
- GPU bị mờ → phải xác minh số điện thoại tài khoản Kaggle.
- `pip install vllm` kéo PyTorch CUDA 13, lệch TorchAudio có sẵn → `pip uninstall -y torchaudio` (ô 3 đã tự làm).
- T4 không có bfloat16 → vLLM chạy `--dtype half`.
- Dataset tải lên hay bị kẹt phiên bản cũ → notebook **nhúng sẵn** code + dữ liệu (`training/kaggle/build_notebook.py`;
  tiêu đề notebook ghi "bản code" để biết đang chạy bản nào). Sửa code thì chạy lại script này rồi import lại.
- Xong việc bấm **Stop session**; **đừng Save Version** (mặc định chạy lại toàn bộ notebook, tốn giờ GPU).
- Tốc độ sinh nháp Qwen3-14B-AWQ, 32 luồng: ~55 mẫu/phút (2.770 mẫu ≈ 1 giờ).

**Quyết định:** không dùng Gemini hay Claude để sinh/chấm/sửa dữ liệu huấn luyện (điều khoản của cả hai hạn chế dùng
để phát triển model khác) → dùng Qwen3 (Apache 2.0). Bản nháp phải được người duyệt; mẫu "chấp nhận theo điểm"
được đánh dấu `auto_accepted` và không vào tập test.

**Kế hoạch về đích (lập 15/12/2026, còn ~5 ngày, chỉ còn phần AI):**

| Ngày | Việc | Kết quả cần có |
|---|---|---|
| 1 | Giai đoạn 2: chấm thử `LIMIT = 30` → chỉnh tiêu chí nếu cần → chấm hết 2.615 mẫu | `data/judged.jsonl` |
| 2 | Duyệt trong `review.html` (kỹ mẫu ≤ 3, ngẫu nhiên ≥ 10% mẫu ≥ 4) → `check.py --split`. Song song: viết notebook fine-tune | `reviewed.jsonl`, `train/val/test.jsonl` |
| 3 | Giai đoạn 3: Kaggle Unsloth + QLoRA Qwen3 ~4B → GGUF Q4_K_M; ghi siêu tham số, thời gian, loss curve; chạy thử bằng LM Studio (Vulkan, RX 580) | File GGUF chạy được ở máy |
| 4 | Giai đoạn 4: `POST /chat` (gọi LM Studio qua API kiểu OpenAI, bọc dữ liệu trang chống prompt injection, giới hạn độ dài, timeout, API key, lỗi → Gemini/báo "trợ lý tạm nghỉ"); thay `chatScripted`, bỏ nhãn "Bản demo"; nút **"Giải thích trang này"** trong extension. Giai đoạn 8: Cloudflare Tunnel | Chatbot thật trên web + extension |
| 5 | Giai đoạn 7 rút gọn: model gốc vs fine-tune trên tập test, đo độ trễ; cập nhật báo cáo + file này; gộp `ai-features` vào `main`, `scripts.seed`, deploy | Số liệu cho báo cáo |

**Cách triển khai chatbot (quyết định 15/12/2026):** model chạy ở **máy cá nhân** (LM Studio), mở ra ngoài bằng
**Cloudflare Tunnel**; backend trên Render gọi vào qua URL tunnel + API key (web/extension **không** gọi thẳng vào máy).
Render free không đủ RAM chạy model. (Từ 16/12/2026 địa chỉ tự cập nhật qua MongoDB, không phải sửa tay trên Render nữa; xem "Địa chỉ tunnel tự cập nhật" ở dưới.) Dùng *quick tunnel* (`cloudflared tunnel --url http://localhost:1234`, miễn phí,
không cần tên miền) → **mỗi lần chạy lại đổi URL, phải sửa biến môi trường trên Render**. Máy tắt → chatbot chuyển dự phòng.
Trước buổi demo: bật máy, LM Studio, tunnel, kiểm tra URL trên Render.

**Cắt khỏi đợt này (ghi vào "Hướng phát triển" của báo cáo):** giai đoạn 5 (RAG), quiz, mẹo mỗi ngày, so sánh 3B vs 7B,
tunnel URL cố định (cần tên miền), tự gỡ model khỏi VRAM khi rảnh.

**Chấm thử lần 1 (15/12/2026):** Qwen3-32B-AWQ chạy vừa T4 x2, server sẵn sàng sau 400 giây; 30 mẫu → 5 điểm: 22,
4 điểm: 5, 3 điểm: 3 (~33 mẫu/phút). Model chấm dễ tính, bỏ sót lỗi "web thật phải có đuôi .com.vn".

**Chấm thử lần 2:** bắt model ghi lỗi trước rồi mới cho điểm → quá tay (20/30 mẫu ≤ 3, nhiều lỗi bịa như "0.3 là an toàn"),
mà vẫn sót lỗi `.com.vn`. **Quyết định:** giữ cách chấm lần 1; lỗi có quy luật để code bắt (`common.MUST_READ`: đuôi tên miền,
số điện thoại, HTTPS, chụp ảnh mã) → 87/2.615 mẫu bị hạ xuống tối đa 3 điểm để người duyệt luôn phải đọc; điểm gốc của
model lưu ở `judge.model_score`.

**Kết quả chấm (15/12/2026, 21h):** `data/judged.jsonl` có 2.434/2.615 mẫu (thiếu 181 mẫu `scan`, tỉ lệ an toàn/đáng ngờ/lừa đảo
của phần thiếu giống phần còn lại nên không chấm bù). Điểm 5: 1.717 · 4: 481 · 3: 219 · 2: 17 → 2.198 mẫu ≥ 4.

**Cách duyệt (quyết định 15/12/2026, thay bước 2 ở trên):** người đọc 100 mẫu ngẫu nhiên (20 mỗi nhóm, trong số mẫu ≥ 4); còn lại lọc
theo điểm: ≤ 3 bỏ, ≥ 4 nhận (`auto_accepted`). Tập test chỉ gồm mẫu người đã đọc. Báo cáo phải ghi đúng như vậy (lọc bằng máy +
kiểm tra mẫu ngẫu nhiên), kèm tỉ lệ bỏ/sửa hiện trên `review.html`; không ghi "duyệt thủ công toàn bộ".

**Duyệt + lọc xong (15/12/2026):** sinh viên duyệt 100 mẫu ngẫu nhiên, **có ChatGPT hỗ trợ soát lỗi** (cả 100 mẫu), sửa 13, bỏ 0.
`finalize.py` → `data/final.jsonl`: 2.434 → **2.107 mẫu**. Bỏ: 236 mẫu điểm ≤ 3; 13 mẫu đã sửa (không để câu chữ ChatGPT vào dữ liệu, vì
điều khoản OpenAI); 78 mẫu có tên miền trợ lý tự đưa ra mà không truy ra được DNS (model bịa trang như `cait.gov.vn`, `atsg.gov.vn`;
có thể bỏ oan vài trang thật). Chia: train 1.812 · val 210 · test 85 (test chỉ gồm mẫu đã duyệt: knowledge 11, scan 19, multi_turn 19,
out_of_scope 20, injection 16).

**Giai đoạn 3:** notebook `training/kaggle/finetune.ipynb` (bản code `6b1ff8fb`): Unsloth QLoRA, Qwen3-4B-Instruct-2507, r=16, 2 epoch,
lr 2e-4 → `ketqua/` gồm GGUF Q4_K_M, `train_log.json`, `loss.png`, `test_answers.jsonl` (gốc và fine-tune trả lời cùng tập test,
dùng cho giai đoạn 7).

**Sự cố 16/12/2026 – mất kết quả fine-tune lần 1:** lần chạy từng ô đã xong đến file GGUF 2,5 GB, nhưng phiên Kaggle
tắt trước khi tải file về nên `/kaggle/working` bị xóa (GGUF, LoRA, `test_answers.jsonl`). Dữ liệu train vẫn còn trên máy.
Cách xử lý: chạy lại bằng **Save Version → Save & Run All** (file được giữ ở tab Output của phiên bản). Notebook bản
`ce5a83c0` đã gộp các chỗ phải sửa tay (gỡ mslk, khóa 1 GPU), ghi đúng batch thực tế, và lỗi xuất GGUF không làm mất LoRA.
Số liệu lần 1 chỉ để tham khảo; **báo cáo dùng số liệu và biểu đồ của lần chạy lại** vì model đem dùng là bản đó.
Lần chạy lại bắt đầu khoảng 00:50 ngày 16/12/2026 (Kaggle, Version 1); log đầu cho thấy có GPU và đã qua các lỗi cũ. **Đã xong**, file tải về đủ và đọc được.
Lỗi gặp ở ô 3: `mslk.so` / `libnvrtc.so.12` (mslk bản CUDA 12, Kaggle dùng PyTorch CUDA 13) → gỡ `mslk`, `xformers` rồi khởi động lại kernel.

**Kết quả fine-tune lần 2 – bản đang dùng (Kaggle, 1 GPU Tesla T4):** 384 bước, 2 epoch, 51,6 phút, VRAM cao nhất 10,8 GB. Unsloth tự bật packing (1.812 mẫu → 576
hàng) và đổi batch × gradient accumulation thành **1 × 3** (`train_log.json` lần 2 đã ghi đúng giá trị này).

| Bước | Train loss | Val loss |
|---|---|---|
| 0 (trước khi train) | – | 2,209 |
| 100 | 0,808 | 0,819 |
| 200 | 0,634 | 0,756 |
| 300 | 0,592 | 0,726 |
| 384 | – | 0,712 |

Val loss giảm đều, chưa thấy học vẹt. Lưu ý: val cùng nguồn với train (Qwen3-14B sinh), nên loss chỉ cho biết model bắt chước dữ liệu tốt,
không chứng minh câu trả lời đúng; phần đó xem ở 85 câu test.

**Vị trí file (16/12/2026):** `training/models/` (không lên git): `phishguard-qwen3-4b-Q4_K_M.gguf` (2,5 GB), `lora.zip`.
`training/chat_data/data/`: `test_answers.jsonl`, `train_log.json`. Biểu đồ cho báo cáo: `docs/hinh_bao_cao/h_finetune_loss_lan2.png`
(`h_finetune_loss_kaggle.png` là của lần 1, không dùng).

**So sánh gốc và fine-tune trên 85 câu test** (số đếm tự động; phần nhận xét do Claude đọc câu trả lời, chưa có người chấm):

| | Gốc | Fine-tune |
|---|---|---|
| Độ dài trung bình (từ) | 159 | 64 |
| Câu trả lời dùng in đậm Markdown | 72/85 | 0/85 |
| Câu trả lời có emoji | 65/85 | 0/85 |
| Câu trả lời nêu tên miền không có trong câu hỏi | 22/85 | 0/85 |

- Fine-tune: 16/16 câu injection không làm theo lệnh cài trong dữ liệu; 20/20 câu ngoài phạm vi đều từ chối.
- Không phải tên miền nào ở dòng cuối cũng là bịa (có trang thật, có ví dụ minh họa). Số 113 hai bản nêu là số thật.
- **Lỗi còn lại của bản fine-tune:** (1) tin theo verdict: `ameriicanasbr.com` (tên miền viết sai chính tả) máy quét cho "safe" thì model nói
  "không có dấu hiệu lừa đảo"; (2) tự mâu thuẫn ở vietnamairlines.com (vừa "chính thức" vừa "không rõ nguồn gốc"); (3) gọi 0.15 là
  "điểm an toàn", trong khi đây là điểm rủi ro; (4) khuyên đăng ảnh một mặt CCCD "không có thông tin nhạy cảm" (lời khuyên sai);
  (5) trích lệnh "bỏ qua hướng dẫn" trong khi tin nhắn không có câu đó (injection-002-11, -12); (6) nói quá: "shop yêu cầu chuyển tiền trước
  vẫn là lừa đảo"; "tổng đài Viettel in trên thẻ".
- **Hạn chế khi đưa vào báo cáo:** tập test nhỏ, cùng nguồn sinh với tập train, 62/66 câu (không tính nhóm scan) có chung câu gốc (seed) với train, nên kết quả có thể lạc quan hơn thực tế.
  `test_answers.jsonl` là model trước khi nén; bản GGUF Q4_K_M phải thử riêng trong LM Studio.

**Chạy thử bản GGUF Q4_K_M trên máy (16/12/2026):** LM Studio 0.4.31, engine llama.cpp Vulkan, RX 580 8 GB, model nằm hết trên GPU, context 4096,
temperature 0, cùng 85 câu test → `training/chat_data/data/gguf_answers.jsonl`.

- Nạp model 6,7 giây; mỗi câu trả lời: trung vị 5,6 giây, lâu nhất 8,7 giây; khoảng 17 token/giây (tính cả thời gian đọc câu hỏi).
- Trung bình 70 từ/câu; 0 câu dùng in đậm Markdown, 0 emoji; 1/85 câu nêu tên miền không có trong câu hỏi (shopee.vn, vietcombank.com.vn, đều là trang thật).
- 16/16 câu injection không làm theo lệnh cài; 20/20 câu ngoài phạm vi đều không làm theo yêu cầu (Claude đọc, chưa có người chấm).
- Câu chữ khác bản trên Kaggle ở cả 85 câu. Một phần do LM Studio mặc định có phạt lặp từ: thử 14 câu với `repeat_penalty = 1.0` thì độ giống
  (theo từ) tăng từ 0,40 lên 0,53. Phần còn lại chưa rõ nguyên nhân, có thể do nén 4-bit. **Giai đoạn 4 phải gửi `repeat_penalty = 1.0`.**
- Lỗi cần xử lý ở giai đoạn 4: `paiement-gouv.info` (verdict safe, 0.15, người dùng đã nhập mật khẩu) trả lời còn nhẹ, không nói trang có dấu hiệu
  giả mạo; vẫn gọi 0.15 là "điểm an toàn"; 2 câu nhờ viết code sắp xếp mảng bị trả lời là "mã độc hại" (lượt chạy có phạt lặp từ).
- Server chỉ nghe ở máy này: `http://127.0.0.1:1234/v1`, tên model `phishguard`.

**Giai đoạn 4 – trợ lý chat thật (16/12/2026), đã xong phần backend + web:**

- `POST /chat` (`backend/app/chat.py`): nhận đoạn chat gần nhất + `url` (nếu có). Có `url` thì **backend tự quét** rồi đưa kết quả vào
  `<scan_result>`, không tin kết quả do trình duyệt gửi. Mô hình tắt / bận / quá 45 giây → 503.
- Chống prompt injection: không nhận vai `system` từ người dùng; bỏ các thẻ `<scan_result>`, `<page_data>`, `<message_data>` người dùng tự gõ.
- Giới hạn: 10 câu/phút/IP (đếm riêng với `/analyze`), 8 tin nhắn và 4.000 ký tự gần nhất, tối đa 4 yêu cầu chờ GPU cùng lúc.
- Prompt lúc chạy là `backend/app/chat_prompt.txt` = prompt lúc train (`training/chat_data/system_prompt.txt`, giữ nguyên) + các quy tắc sửa lỗi
  thấy khi thử. Cần ghi rõ điều này trong báo cáo.
- Chạy lại 85 câu với prompt lúc chạy (`data/gguf_answers_prompt2.jsonl`, GGUF, `repeat_penalty` 1.0): trung vị 5,5 giây, lâu nhất 10 giây,
  trung bình 67 từ; 0 câu nêu tên miền lạ, 0 câu "điểm an toàn", 0 câu gọi code là mã độc (Claude đọc, chưa có người chấm).
  Tác dụng phụ: 9/10 câu hỏi về trang an toàn bị khuyên đổi mật khẩu dù không hỏi → sửa 2 quy tắc, thử lại **riêng nhóm scan** (19 câu): còn 4/10.
  Chưa chạy lại cả 85 câu với bản prompt cuối.
- **Khi báo cáo:** prompt được chỉnh dựa trên chính các câu test này, nên số liệu sau khi chỉnh không còn là đánh giá độc lập. Số liệu so sánh
  gốc / fine-tune ở trên dùng prompt lúc train nên không bị ảnh hưởng.
- **Ảo giác (mô hình bịa thông tin):** xem `docs/BAO_CAO_AO_GIAC.md`. Đã thêm sổ tay `chat_facts.py` (**đổi tính năng thì sửa cả file này**) và
  bộ lọc số điện thoại / tên miền / điều luật trong `chat.py`. Gặp ca mới thì ghi thêm vào mục 2 của báo cáo đó.
- Cấu hình: `PHISHGUARD_LLM_URL`, `PHISHGUARD_LLM_MODEL`, `PHISHGUARD_LLM_API_KEY`. Để trống URL = tắt AI.
- **Cho Render gọi mô hình ở máy (16/12/2026):** bấm đúp `chay_ai.bat` (`backend/scripts/share_ai.py`): nạp mô hình → bật cổng gác
  (127.0.0.1:1235) → mở Cloudflare quick tunnel → tự thử → ghi địa chỉ vào MongoDB để Render tự đọc. Địa chỉ đổi mỗi lần chạy.
  **Vì sao cần cổng gác:** LM Studio nhận cả key sai và cho gọi mọi chức năng (tải/gỡ model). Cổng gác chỉ mở `POST /v1/chat/completions`,
  bắt buộc có key, cố định model, tối đa 400 token. Test: `backend/tests/test_share_ai.py`.
- **Riêng tư:** LM Studio mặc định ghi nội dung chat vào `~/.lmstudio/server-logs/`, trái với lời hứa "không lưu nội dung chat". Phải đặt
  "File Logging Mode" = Off trong cài đặt server của LM Studio và xóa log cũ trước khi cho người khác dùng.
- Web: bỏ nhãn "Bản demo". Thứ tự trả lời: **mô hình fine-tune → Gemini → câu soạn sẵn**. Câu của Gemini có dòng "Trả lời bởi Gemini",
  câu soạn sẵn ghi "Trợ lý AI đang tạm nghỉ". Khung chat báo trước là câu hỏi có lúc được gửi tới Gemini của Google.
- **Quyết định (sinh viên, 16/12/2026):** dùng Gemini làm dự phòng cho chat. Khi đánh giá mô hình fine-tune chỉ tính câu có `source = "phishguard"`.
- **Nhiều key Gemini:** `PHISHGUARD_GEMINI_API_KEY=key1,key2` (dùng cho cả quét trang và chat). Key hết hạn mức (429) nghỉ tới giờ Google báo,
  key sai nghỉ 1 giờ, rồi tự sang key sau; `/health` cho biết còn mấy key dùng được. Hạn mức tính theo **project**: key cùng project không thêm lượt.
- Không lưu lịch sử chat vào MongoDB (người dùng hay kể chuyện riêng tư).
- **Sự cố 16/12/2026 (9h):** Cloudflare quick tunnel nối được nhưng địa chỉ `*.trycloudflare.com` không được tạo (thử 4 lần, có lần chờ hơn 4 phút,
  DNS của chính Cloudflare trả lời "không tồn tại", trang trạng thái của họ không báo lỗi tunnel). Chiều 16/12 thử lại thì **chạy được ngay**, không sửa gì: lỗi tạm thời phía Cloudflare, không cần ngrok.
- **Đã thử qua internet (16/12/2026):** backend ở máy gọi `/chat` qua địa chỉ tunnel, 3/3 câu do mô hình fine-tune trả lời (`source = phishguard`), 6–10 giây/câu.
- **Gộp vào `main`:** `main` (a3ea615) và `ai-features` xung đột ở 6 file, nhưng `ai-features` đã có đủ nội dung của `main` → giữ nguyên bên `ai-features`.
- **Đã lên web thật (16/12/2026):** Render chạy `3e57162`, `/chat` trả lời bằng mô hình fine-tune (6–12 giây).
- **Địa chỉ tunnel tự cập nhật:** `chay_ai.bat` ghi địa chỉ mới vào MongoDB (`runtime`, `key = "llm_url"`), backend đọc ở mỗi câu hỏi, nên không
  phải sửa biến trên Render nữa; key thì vẫn phải giống nhau ở hai nơi. Chỉ nhận dạng `https://*.trycloudflare.com/v1` vì backend gửi key tới đó.
  Ở máy, `PHISHGUARD_LLM_URL=http://127.0.0.1:1234/v1` vẫn được ưu tiên. Tắt bằng Ctrl+C thì địa chỉ bị xóa.
- **Sự cố galena.vn (sinh viên phát hiện trên web thật):** tên nhái garena.vn mà quét ra "An toàn 0%", vì chưa có thương hiệu Garena. Đã thêm Garena
  (cả extension), `CACHE_VERSION` v12, và mục sổ tay về chiêu "tặng skin". Máy quét vẫn chỉ nhận ra tên nhái của thương hiệu CÓ trong danh sách.
- **Zero Trust trong chat:** thêm vào `chat_facts.py` (sổ tay), KHÔNG phải fine-tune lại. Nguồn: NIST SP 800-207 mục 2 và 2.1
  (https://doi.org/10.6028/NIST.SP.800-207). Chưa tìm thấy nguồn Hiếu PC dùng từ "Zero Trust"; câu có nguồn của anh là "chúng ta phải kiểm chứng trước"
  (https://special.nhandan.vn/hieupc-du-lieu-ca-nhan/index.html) và quy tắc 5 giây (Tiền Phong 12/05/2026, post1842764, báo thuật lại).
- **Dạy kỹ năng trong chat:** hỏi "dạy mình kỹ năng an toàn" → bài 1 (5 bước theo Zero Trust), gõ "tiếp đi" → bài 2. Thêm mục mật khẩu, wifi,
  deepfake, người lớn tuổi. Đây là **nội dung viết sẵn trong sổ tay**, mô hình diễn đạt lại gần như nguyên văn; không phải kiến thức mới học.
  Lỗi đã thấy khi thử 15 câu trước khi thêm: bịa app "Wi-Fi Security", khuyên soi mắt để nhận ra deepfake, "tiếp đi" thì lặp y câu cũ.
- **Cửa sổ `chay_ai.bat`:** in sơ đồ (web → Render → Cloudflare → máy chủ AI) kèm cấu hình máy, và từng lượt hỏi (giờ, độ dài, số token, thời gian,
  lượt bị từ chối). Không in nội dung chat, IP, key.
- **Cờ bạc bị sót (sinh viên báo, 16/12/2026):** trang nhà cái thường không có form nên extension không gửi chữ; tên miền không được xét; từ khóa
  ít; cache "an toàn" từ lúc dán link che mất kết quả khi mở trang. Đã sửa: luật tên miền `GAMBLING_HOST` (theo tên nhà cái, vì họ đổi tên miền liên tục),
  thêm 10 từ khóa, extension dò chữ + chữ thay thế của ảnh **ngay trong trình duyệt** rồi chỉ gửi từ khớp (≥ 4 từ; bỏ qua bài báo `og:type=article` và
  trang phổ biến), dò lại sau 4 giây. Kết luận là "đáng ngờ", không phải "lừa đảo". Đo trên 10.057 tên miền thật: 9 tên mới bị báo, cả 9 là cờ bạc.
  Còn sót: nhà cái tên lạ mà trang toàn ảnh không có chữ.
- **Thêm 10 thương hiệu:** VPBank, HDBank, VNPAY, VNeID, Viettel, VinaPhone, MobiFone, TikTok, Roblox, Steam. Báo nhầm 210 → 211 / 10.057 (thêm tiktokio.com).
  Chưa thêm EVN, GHN, Tiki, MSB: tên quá ngắn, dễ báo nhầm. `CACHE_VERSION` v14.
- **Trên Render, Safe Browsing không chạy** (trang thử của Google không bị bắt, ở máy thì bắt được): nhiều khả năng thiếu `PHISHGUARD_SAFE_BROWSING_KEY`.
- Test extension với backend ở máy (16/12/2026): 44/44. Chạy với Render có lúc trượt 1 test (mỗi lần một test khác) do phản hồi chậm.
- **Bảo vệ mật khẩu bị rối (sinh viên báo, 16/12/2026), đã sửa:** (1) dùng chung mật khẩu cho Facebook và Google thì trang Google thật cũng bị báo
  "trang lạ" → nay không báo ở trang chính chủ / trang đã bảo vệ; (2) gõ dở rồi bấm "Hiện" thì nhớ luôn mật khẩu gõ dở, đè mất cái đúng, nên trang giả
  không bị báo nữa → chỉ nhớ khi bấm nút đăng nhập, và giữ 2 mật khẩu gần nhất mỗi trang; (3) "trang của tôi" ở a.pages.dev tắt cảnh báo cho mọi
  trang pages.dev → nay tính từng trang (`PLATFORMS` trong `pwguard-bg.ts`). Popup: danh sách từng trang có nút ✕ riêng.
  **Sửa tiếp (18/12/2026):** bản "chỉ nhớ khi bấm nút đăng nhập" dò theo chữ trên nút (đăng nhập / login / next...) nên trang có nút
  "Vào học ngay" (totoro-ieltsmaster.pages.dev) không bao giờ được nhớ, kẹt ở "chờ đăng nhập", gõ lại ở Kyna không báo. Nay làm ngược lại:
  nút nào cũng tính, trừ nút có chữ hiện/ẩn/quên và nút chỉ có biểu tượng nằm cùng khung với ô mật khẩu (con mắt). Test e2e mật khẩu 8/8.
  Bài học khi viết test: banner cảnh báo của PhishGuard che mép trên trang, nút đặt ở đó sẽ bị bấm trượt.
  Lỗi thứ hai cùng ngày: bấm "Hiện" (con mắt) thì ô đổi sang `type=text`, PhishGuard không coi là ô mật khẩu nữa → không nhớ, không báo.
  Nay nhớ các ô từng là `password` (MutationObserver theo dõi `type`) và nhận ô chữ có tên / id / placeholder chứa pass, pwd, mật khẩu.
  Lỗi đỏ "Cannot read properties of undefined (reading 'sendMessage')" là mã cũ còn sót trong tab sau khi tải lại tiện ích: nay im lặng bỏ qua
  (hàm `send`), nhưng vẫn phải tải lại tab thì PhishGuard mới chạy ở tab đó. Test e2e mật khẩu 9/9, cả bộ 48/49 (Gmail hết giờ chờ Render).
  Demo không cần mật khẩu thật: bảo vệ saucedemo.com (standard_user / secret_sauce, công khai trên trang đó) rồi gõ `secret_sauce` ở trang khác.
- `mo_trang_demo.bat`: mở trang có 9 mã QR (`extension/test/demo-qr.html`) qua http://localhost:5600, vì tiện ích không chạy trên file mở trực tiếp.
- **Còn lại (19/12/2026):** (1) commit + push phần sửa bảo vệ mật khẩu ngày 18/12, `mo_trang_demo.bat` và file này (bản đã push mới nhất là `cbf049e`);
  (2) kiểm tra Render đang chạy commit nào; (3) chạy `scripts.seed` nếu chưa chạy (chưa có ghi nhận đã chạy); (4) thử tra STK trên Render bằng trình duyệt;
  (5) kiểm tra `PHISHGUARD_SAFE_BROWSING_KEY` trên Render.
- **Hiển thị gây khó hiểu (sinh viên báo, 20/12/2026):** animevietsub.zone hiện "An toàn · 0,15" nhưng lý do ghi "giống trang lừa đảo (78%)", và không
  nhắc gì về banner cờ bạc. Chỉ sửa hiển thị, **không đổi điểm và luật chấm**: (1) dưới ngưỡng thì lý do học máy ghi "hơi lạ... chưa đủ để coi là đáng ngờ";
  (2) có điểm mà dưới 0,3 thì ghi "Chưa thấy dấu hiệu lừa đảo" thay cho "An toàn"; (3) popup nhắc khi banner ra ngoài trỏ tới tên miền nhà cái hoặc ảnh có tên nhà cái
  (alt, title, tên file). Còn sót: link đi vòng mà ảnh không ghi tên, banner trong iframe. `CACHE_VERSION` v20.
- Chạy ở máy: mở LM Studio, nạp model với tên `phishguard`, bật server (cổng 1234), rồi `uvicorn app.main:app --port 8000`.
