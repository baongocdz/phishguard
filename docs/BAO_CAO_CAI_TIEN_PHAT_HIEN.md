# Rà soát và cải tiến khả năng phát hiện lừa đảo (20/12/2026)

Tài liệu nguồn cho báo cáo: vấn đề, cách sửa, số đo, hạn chế. Chi tiết từng sự cố ở mục 4 của `GHI_CHU_DU_AN.md`.

## 1. Tóm tắt

- Dùng thử thực tế cho thấy email hợp lệ (Albion Online, NetEase) bị kết luận lừa đảo. Từ đó rà lại cả ba nguồn: link / trang web, mã QR (link trong mã đi cùng luồng chấm với link) và email / tin nhắn.
- Trang thật bị báo nhầm giảm ở cả ba bộ trang thông dụng và ngẫu nhiên; khả năng bắt link lừa đảo không giảm.
- Trên 15 mẫu email / tin nhắn lừa đảo chấm trước khi chỉnh theo, số mẫu bắt được tăng từ 3 lên 9.
- Phát hiện và sửa hai lỗ hổng nghiêm trọng: tin mọi địa chỉ `@gmail.com`, và tin địa chỉ giả ghi trong tên người gửi.

## 2. Vấn đề và cách sửa

### 2.1. Báo nhầm

| Vấn đề | Nguyên nhân | Cách sửa |
|---|---|---|
| Thư mã đăng nhập, bản tin thật bị báo lừa đảo | Cộng điểm chỉ từ câu chữ (từ khóa + học máy) | Tra tuổi tên miền người gửi và link; nếu đều lâu năm hoặc phổ biến thì giới hạn điểm do câu chữ |
| Chữ hiển thị khác link thật trong bản tin | Hãng dùng tên miền "anh em" hoặc tên miền đếm lượt bấm | Bỏ qua khi đích là tên miền lâu năm, trừ khi chữ hiển thị mượn tên thương hiệu |
| `tiktok.com/@ten`, Google Maps bị báo | Phạt mọi ký tự `@` trong địa chỉ | Chỉ phạt `@` đứng trước tên miền |
| `accounts.krafton.com`, `online.acb.com.vn` bị báo | Học máy chỉ nhìn tên máy chủ | Bỏ điểm học máy khi tên miền gốc từ 1 năm tuổi và tên miền phụ là từ đơn giản; thêm danh sách dịch vụ lớn ở Việt Nam |
| LPBank bị coi là nhái TPBank | So gần giống theo từng ký tự | Tên ngân hàng ngắn chỉ khác phần đầu là ngân hàng khác |

### 2.2. Bỏ sót và cách kẻ gian lách

| Vấn đề | Cách sửa |
|---|---|
| Thư từ `@gmail.com`, `@outlook.com`, `@icloud.com` được tin như thư chính thức | Hộp thư miễn phí không bao giờ được tin sẵn |
| Tên người gửi ghi `"no-reply@vietcombank.com.vn"`, địa chỉ thật là nơi khác | Chỉ đọc địa chỉ thật; tên giả bị cộng điểm |
| Lừa đảo tiếng Việt (giả công an, việc nhẹ lương cao, người thân cấp cứu...) | 11 kịch bản; mỗi kịch bản phải đủ mọi nhóm từ mới tính |
| Ký tự ẩn, chữ Cyrillic giống Latinh, `k.h.ó.a` | Gỡ lớp che trước khi đọc |
| Link nằm trong chữ của tin nhắn | Tự tách link ra để kiểm tra |
| `dichvucong.gov-vn.cc` giả trang nhà nước | Tên cơ quan hoặc chữ "gov" mà không có đuôi `.gov` thật thì cộng điểm |
| `id.vn`, `io.vn`, `my.id` bị coi là một tên miền | Thêm danh sách đuôi công cộng |

### 2.3. Độ ổn định và giải thích

- Địa chỉ hỏng (`http://[::1`) từng làm máy chủ lỗi 500, nay vẫn trả kết quả.
- Máy chủ bị chặn hoặc mất mạng: extension tự chấm link trong Gmail bằng luật trên máy.
- Thư Gmail không đọc được nội dung: báo "chưa đọc được", không báo "An toàn".
- Cảnh báo trích đúng từ bị phát hiện và có mục "Đã kiểm tra" (người gửi, tuổi tên miền, link dẫn tới đâu).

## 3. Kết quả đo

**Điều kiện:** chạy ở máy; tắt Gemini, Google Safe Browsing, danh sách đen / trắng và cache; chỉ đọc địa chỉ, không mở trang. "Báo nhầm" là trang thật bị xếp đáng ngờ hoặc lừa đảo. "Bỏ sót" là link lừa đảo được xếp an toàn. Bản cũ là commit trước ngày 20/12/2026.

### 3.1. Link và mã QR

| Bộ dữ liệu | Số mẫu | Bản cũ | Bản mới |
|---|---|---|---|
| Trang thật, dùng để chỉnh | 181 | báo nhầm 15 (8,3%) | 0 |
| Trang thật, không dùng để chỉnh | 261 | báo nhầm 4 (1,5%) | 0 |
| Trang ngẫu nhiên, Tranco hạng 10.000 đến 200.000 | 300 | báo nhầm 14 (4,7%) | 7 đến 10 (2,3 đến 3,3%) |
| Tên miền `.vn` ngẫu nhiên trong Tranco | 200 | báo nhầm 7 (3,5%) | 7 (3,5%) |
| Link lừa đảo OpenPhish, chỉ có địa chỉ | 277 | bỏ sót 27 (9,7%) | 23 đến 24 (khoảng 8,5%) |
| Link lừa đảo OpenPhish, giả định có ô mật khẩu | 277 | bỏ sót 13 (4,7%) | 12 đến 13 (khoảng 4,5%) |

- Bản mới dao động vài mẫu giữa các lần chạy, vì dịch vụ tra tuổi tên miền (RDAP) đôi lúc không trả lời.
- Hai bộ ngẫu nhiên được lấy **sau** khi đã khóa luật. Sau khi đo chỉ sửa một điểm: thêm `bidv.vn` vào danh sách chính chủ (bộ `.vn` còn 6).
- Trong số trang Tranco bị cảnh báo có ít nhất 2 trang cờ bạc (`unicorncasino.link`, `sunwin.report`), là cảnh báo đúng chủ đích. Tranco xếp hạng theo độ phổ biến, không bảo đảm trang an toàn.
- 277 link OpenPhish đã được dùng để kiểm tra trong lúc sửa, nên **không phải** bộ kiểm thử độc lập.

### 3.2. Email và tin nhắn (mẫu tự soạn)

| Bộ dữ liệu | | Bản cũ | Bản mới |
|---|---|---|---|
| Chấm trước khi chỉnh theo (30 mẫu) | Bắt được lừa đảo | 3/15 | **9/15** |
| | Thư thật chấm đúng | 13/15 | **14/15** |
| Dùng để chỉnh (29 mẫu) | Bắt được lừa đảo | 4/13 | 13/13 |
| | Thư thật chấm đúng | 10/16 | 16/16 |

Sau lần chấm đầu, luật được bổ sung theo chính 30 mẫu này nên nay đạt 14/15 và 15/15. **Không dùng hai số đó làm kết quả khách quan.**

### 3.3. Kiểm thử phần mềm

| Lớp | Kết quả |
|---|---|
| Backend (pytest) | 409 đạt hết (trước đó 290) |
| Extension trong Chrome | 54 đạt hết |
| Trang web | 13 đạt hết; phần dashboard chưa chạy lại vì cần MongoDB tạm |

## 4. Hạn chế

1. Tên miền không nhái thương hiệu nào trong danh sách (ví dụ `acb-online.info`) vẫn có thể lọt khi tắt Gemini.
2. Tin nhắn dụ bấm link không chứa từ khóa vẫn có thể lọt; đổi cách viết có thể né kịch bản.
3. Đuôi `.vn` không tra được tuổi qua RDAP, nên báo nhầm ở nhóm này chưa giảm.
4. Tên miền lâu năm bị chiếm quyền được chấm nhẹ hơn khi thư không đòi thông tin nhạy cảm.
5. Khi mất máy chủ, luật trên extension chỉ cảnh báo 69/277 link OpenPhish (khoảng 25%).
6. Bộ email nhỏ và do nhóm tự soạn, chưa đại diện cho thư thật. Chưa đo hiệu quả khi bật Gemini.

## 5. Câu hỏi có thể gặp khi bảo vệ

**Vì sao không để học máy quyết định?** Mô hình chỉ nhìn tên máy chủ nên nhầm cả trang đăng nhập thật. Vì vậy học máy chỉ cộng tối đa 0,3 điểm, và được đối chiếu với tuổi tên miền.

**Vì sao không tin luôn tên miền lâu năm?** Tên miền cũ có thể bị chiếm. Hệ thống chỉ giảm phần điểm do câu chữ hoặc học máy; mạo danh thương hiệu, link lạ vẫn bị phạt. Nơi ai cũng tạo được trang (Weebly, GitHub Pages) không được tin.

**Sao biết không chỉnh cho khớp dữ liệu?** Có bộ không dùng để chỉnh và hai bộ ngẫu nhiên lấy sau khi khóa luật. Báo nhầm trên hai bộ ngẫu nhiên vẫn còn 2 đến 3,5%, và được báo cáo đúng như vậy.

## 6. Chạy lại phép đo

```
cd backend
.venv\Scripts\python -m eval.audit.run
```

Dữ liệu ở `backend/eval/audit/`. Link lừa đảo được lưu dạng `hxxp` để không bấm nhầm. **Không mở các link này.**
