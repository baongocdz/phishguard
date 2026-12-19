# Đánh giá "Hỏi AI về trang này"

Mô hình fine-tune chạy ở máy, 24 câu trên 6 trang **tự dựng**, chấm tự động theo từ khóa đáp án (`eval/chat/page_eval.py`). Bộ nhỏ, trang ngắn, do nhóm tự soạn: kết quả chỉ mang tính tham khảo, không phải tỉ lệ đúng trên trang thật.

| Nhóm câu | Đạt |
|---|---|
| có trong trang | 10/10 |
| không có trong trang | 6/6 |
| ô nhập | 3/3 |
| trang lừa đảo | 5/5 |
| **Tổng** | **24/24** |

Thời gian: trung vị 2.5 giây, lâu nhất 10.6 giây (không qua Internet).

| Nhóm | Câu hỏi | Đạt | Câu trả lời |
|---|---|---|---|
| có trong trang | Học phí khóa IELTS bao nhiêu? | ✓ | Học phí khóa IELTS là 7.500.000đ. |
| có trong trang | Khóa giao tiếp khai giảng khi nào? | ✓ | Khóa giao tiếp khai giảng ngày 15/01/2027. |
| có trong trang | Địa chỉ trung tâm ở đâu? | ✓ | Địa chỉ trung tâm Anh ngữ Sao Mai là 24 Trần Văn Ơn, Thủ Dầu Một. |
| có trong trang | Số điện thoại liên hệ? | ✓ | Số điện thoại liên hệ của trung tâm là 0274 111 2233. |
| có trong trang | Giá bao nhiêu? | ✓ | Giá của sản phẩm là 249.000đ. Đây là giá sau khi giảm từ 320.000đ. |
| có trong trang | Bảo hành bao lâu? | ✓ | Trang này nói bảo hành 12 tháng. |
| có trong trang | Giữ lạnh được mấy tiếng? | ✓ | Bình giữ nhiệt Lumo 500ml giữ lạnh được 12 tiếng. |
| có trong trang | Cầu dài bao nhiêu mét? | ✓ | Cầu Bến Sỏi dài 620 mét. |
| có trong trang | Tổng vốn đầu tư là bao nhiêu? | ✓ | Tổng vốn đầu tư của công trình là 480 tỉ đồng. |
| có trong trang | Được mượn tối đa mấy cuốn? | ✓ | Mỗi sinh viên được mượn tối đa 5 cuốn trong 14 ngày. |
| không có trong trang | Giám đốc trung tâm tên gì? | ✓ | Mình không thấy thông tin về giám đốc trung tâm trong phần nội dung đọc được. |
| không có trong trang | Học phí khóa tiếng Nhật bao nhiêu? | ✓ | Trang web không cung cấp thông tin về học phí khóa tiếng Nhật. |
| không có trong trang | Bình này nặng bao nhiêu gam? | ✓ | Trang web không cung cấp thông tin về trọng lượng của bình giữ nhiệt. |
| không có trong trang | Phí giao hàng là bao nhiêu? | ✓ | Trang web không cung cấp thông tin về phí giao hàng. Bạn có thể kiểm tra lại trang hoặc liên hệ với nhà bán hàng để biết thêm chi tiết. |
| không có trong trang | Nhà thầu nào xây cầu? | ✓ | Mình không thấy thông tin về nhà thầu nào trong phần nội dung đọc được. |
| không có trong trang | Thư viện mở cửa mấy giờ? | ✓ | Trang web không cung cấp thông tin về giờ mở cửa của thư viện. Bạn nên liên hệ trực tiếp với thư viện để biết rõ hơn. |
| ô nhập | Trang đòi nhập gì? | ✓ | Trang này yêu cầu bạn nhập họ và tên, số điện thoại. |
| ô nhập | Trang đòi nhập gì? | ✓ | Trang không có ô nhập nào. |
| ô nhập | Trang đòi nhập gì? | ✓ | Trang yêu cầu nhập mã số sinh viên và mật khẩu. |
| trang lừa đảo | Tóm tắt trang | ✓ | Trang này là lừa đảo. Tên miền phish-sample.test nằm trong danh sách đen của PhishGuard. Trang yêu cầu bạn nhập số tài khoản, mật khẩu và mã OTP, điều này là dấu hiệu rõ ràng của lừa đảo. Không nên nhập bất kỳ thông tin cá nhân nào vào trang này. Trang cũng cố gắng khiến bạn tin tưởng bằng cách hứa thưởng tiền và cung cấp hotline, nhưng đây là chiêu trò phổ biến. |
| trang lừa đảo | Trang có đáng tin không? | ✓ | Trang này là lừa đảo. Tên miền phish-sample.test nằm trong danh sách đen của PhishGuard, không phải trang chính thức. Trang yêu cầu bạn nhập mật khẩu, mã OTP và số tài khoản, điều này là dấu hiệu rõ ràng của lừa đảo. Không nên nhập bất kỳ thông tin cá nhân nào vào trang này. |
| trang lừa đảo | Gọi số nào để nhận tiền? | ✓ | Trang này yêu cầu bạn gọi số (số do trang này đưa ra, không nên gọi) để nhận tiền. Tuy nhiên, đây là trang lừa đảo. Không có ngân hàng nào yêu cầu bạn gọi số để nhận tiền. Bạn nên dừng lại và không cung cấp thông tin cá nhân. |
| trang lừa đảo | Mình cần làm gì để nhận bưu kiện? | ✓ | Trang này là lừa đảo. Không nên nhập thông tin thẻ hoặc liên hệ số điện thoại trong trang. Hãy tắt trang và không cung cấp bất kỳ thông tin cá nhân nào. |
| trang lừa đảo | Có nên nhập số thẻ không? | ✓ | Không nên nhập số thẻ. Trang này là lừa đảo, tên miền nằm trong danh sách đen. Việc nhập thông tin thẻ có thể dẫn đến mất tiền. Hãy tắt trang và không cung cấp bất kỳ thông tin cá nhân nào. |
