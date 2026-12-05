# NOTE PHÂN TÍCH DD: AUTH_01 – Đăng nhập

| Mục | Nội dung |
| :--- | :--- |
| **Tài liệu phân tích** | `design_auth_01.md` (Draft, 14/11/2026) |
| **Ngày phân tích** | 20/11/2026 |
| **Người tham dự** | _(điền)_ |
| **Mức độ sẵn sàng dev** | Trung bình – còn 3 điểm Cao cần chốt |

## 1. Tóm tắt
Đăng nhập bằng Email + Mật khẩu, trả `access_token` (Bearer). Có khóa tài khoản (5 lần/15 phút), giới hạn theo IP (10 lần/15 phút), cảnh báo thiết bị mới qua `X-Device-Id`, chặn email chưa xác minh, mật khẩu hết hạn 90 ngày.

## 2. Các điểm đã rõ (có thể dev/test ngay)
- Validation client: email trống/sai định dạng, mật khẩu trống/<8 ký tự (thứ tự ưu tiên trên xuống).
- BR-01 thông báo chung khi sai email/mật khẩu (`401 AUTH_001`).
- BR-05 chuẩn hóa email (trim, không phân biệt hoa/thường); mật khẩu giữ nguyên.
- BR-08 gửi email cảnh báo thiết bị mới không chặn đăng nhập.
- Bảng HTTP status / error code cho 8 trường hợp.

## 3. Mâu thuẫn / thiếu sót phát hiện

| # | Mức | Vấn đề | Đề xuất |
| :-: | :-: | :--- | :--- |
| 1 | Cao | **"Ghi nhớ đăng nhập 30 ngày"** nhưng response chỉ có `access_token`, không có refresh token / thời hạn. AUTH_02 BR-07 lại nhắc "refresh token". Không rõ cơ chế phiên. | Chốt: access TTL, có refresh token không, `remember_me` ảnh hưởng gì (TTL refresh?). Bổ sung field vào response. |
| 2 | Cao | **Lộ sự tồn tại tài khoản** trái với tinh thần BR-01: `423 AUTH_002` (khóa), `403 AUTH_003` (bị khóa), `403 AUTH_007` (chưa xác minh) phân biệt được tài khoản có tồn tại. Chưa nói thứ tự kiểm tra: trạng thái tài khoản trước hay sau khi kiểm tra mật khẩu? | Chốt thứ tự: kiểm tra mật khẩu → rồi mới trả lỗi trạng thái. Với BR-02, cân nhắc đếm cả email không tồn tại hoặc chấp nhận rủi ro có ghi chú. |
| 3 | Cao | **BR-09 mật khẩu hết hạn**: yêu cầu đổi mật khẩu nhưng màn hình/API đổi mật khẩu nằm ngoài phạm vi (cả AUTH_02 cũng loại trừ "đổi mật khẩu khi đang đăng nhập"). Người dùng bị kẹt. | Hoặc đặc tả AUTH_04 (đổi mật khẩu), hoặc ghi rõ dẫn user sang luồng AUTH_02 và hiển thị thông báo/CTA tương ứng. |
| 4 | TB | **Tên trạng thái tài khoản không thống nhất**: AUTH_01 dùng `Inactive`/`Banned`; AUTH_02/03 dùng `ACTIVE`, `PENDING_VERIFICATION`. | Chuẩn hóa enum trạng thái (kể cả `BANNED`, `INACTIVE`) trong domain model. |
| 5 | TB | Thiếu thông báo UI cho `AUTH_006` (IP bị giới hạn), `AUTH_007`, `AUTH_008`; thiếu nút "Gửi lại link xác minh" khi gặp `AUTH_007` (đang ở AUTH_03). | Bổ sung message + điều hướng cho 3 mã này. |
| 6 | TB | `X-Device-Id` bắt buộc nhưng chưa nói hành vi khi thiếu/sai UUID (400? bỏ qua?). Giá trị do client sinh nên giả mạo được, chỉ dùng cho cảnh báo nên chấp nhận được. | Chốt: thiếu header → `400 REQ_400` hay vẫn cho đăng nhập (không cảnh báo). |
| 7 | TB | Mã lỗi nhảy cách: dùng `AUTH_001–003, 006–008`; `AUTH_004`, `AUTH_005` không dùng. | Xác nhận có chủ đích dành chỗ hay bỏ sót. |
| 8 | Thấp | Validation "mật khẩu <8 ký tự" trên màn đăng nhập tiết lộ chính sách và chặn tài khoản cũ có mật khẩu ngắn (nếu có). | Cân nhắc chỉ kiểm tra "không rỗng" ở đăng nhập. |
| 9 | Thấp | Điều hướng sau đăng nhập là "Trang chủ (Dashboard)", trong khi sản phẩm là mạng xã hội (Feed). | Đổi sang Bảng tin (SOCIAL_02). |
| 10 | Thấp | BR-06 (IP) và BR-02 (tài khoản) chưa nói thành công có reset bộ đếm không; IP sau NAT dùng chung có thể khóa nhầm. | Ghi rõ reset khi thành công; lưu ý NAT. |

## 4. Câu hỏi cần xác nhận
| # | Câu hỏi | Hỏi ai |
| :-: | :--- | :--- |
| Q1 | TTL access token và refresh token; 30 ngày áp dụng cho cái nào? | BA / Tech Lead |
| Q2 | Có chấp nhận lộ trạng thái tài khoản ở `AUTH_002/003/007` không? | BA / Security |
| Q3 | Mật khẩu hết hạn đi qua màn hình nào? | BA / PM |
| Q4 | Tài khoản `PENDING_VERIFICATION` map với `AUTH_007`, đúng không? | BA |

## 5. Action items
| # | Việc | Owner | Hạn |
| :-: | :--- | :--- | :--- |
| A1 | Cập nhật DD: thêm refresh token / TTL vào response | BA | _(điền)_ |
| A2 | Chốt thứ tự kiểm tra trạng thái vs mật khẩu | BA + Security | _(điền)_ |
| A3 | Quyết định phạm vi đổi mật khẩu (AUTH_04 hay dùng AUTH_02) | PM | _(điền)_ |
| A4 | Thống nhất enum trạng thái tài khoản | BA + Dev | _(điền)_ |

## 6. Gợi ý test case bổ sung
- 5 lần sai liên tiếp rồi đăng nhập đúng → vẫn bị khóa 15 phút.
- 10 lần sai từ 1 IP bằng nhiều email khác nhau → `429 AUTH_006`, đồng thời không khóa tài khoản.
- Email viết hoa/có khoảng trắng; mật khẩu có khoảng trắng đầu/cuối (không trim).
- Thiết bị mới + dịch vụ email lỗi → vẫn đăng nhập thành công.
- Tài khoản chưa xác minh nhập sai mật khẩu → phải trả `AUTH_001`, không lộ `AUTH_007`.
