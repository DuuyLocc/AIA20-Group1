# NOTE PHÂN TÍCH DD: AUTH_02 – Quên mật khẩu

| Mục | Nội dung |
| :--- | :--- |
| **Tài liệu phân tích** | `design_auth_02.md` (Draft, cần xác nhận chính sách thu hồi phiên) |
| **Ngày phân tích** | 20/11/2026 |
| **Người tham dự** | _(điền)_ |
| **Mức độ sẵn sàng dev** | Trung bình – BR-07 chưa chốt, chặn việc hoàn thiện API reset |

## 1. Tóm tắt
Hai API: `POST /auth/password/forgot` (luôn `202` chung) và `POST /auth/password/reset` (token + mật khẩu mới). Token ngẫu nhiên, một lần, hết hạn 30 phút, lưu hash. Giới hạn 3 email/giờ/email. Chỉ gửi cho tài khoản `ACTIVE` đã xác minh.

## 2. Các điểm đã rõ
- Chống dò tài khoản: cùng status/message cho mọi email hợp lệ (BR-01).
- Token: 30 phút, dùng một lần, token mới vô hiệu token cũ, không log token (BR-03).
- Mật khẩu mới: ≥8 ký tự, không trim, BCrypt (BR-05); cập nhật thời điểm đổi để reset đồng hồ 90 ngày (BR-06).
- Token sai/đã dùng/hết hạn → `400 AUTH_010` (BR-08).

## 3. Mâu thuẫn / thiếu sót phát hiện

| # | Mức | Vấn đề | Đề xuất |
| :-: | :-: | :--- | :--- |
| 1 | Cao | **BR-07 thu hồi phiên chưa chốt**: sau khi reset, access JWT stateless vẫn dùng được tới khi hết hạn. Đây là mục đích bảo mật chính của reset (kẻ chiếm tài khoản vẫn còn phiên). | Chốt cơ chế: TTL access ngắn + thu hồi refresh token, hoặc `token_version`/denylist theo user. Ghi rõ vào DD. |
| 2 | Cao | **Không rõ reset có gỡ khóa tài khoản (AUTH_01 BR-02) không**, và có gỡ giới hạn IP không. | Chốt: reset thành công xóa bộ đếm sai mật khẩu và trạng thái tạm khóa. |
| 3 | Cao | **Không có độ dài tối đa mật khẩu** (ở cả AUTH_01/02/03). BCrypt chỉ dùng 72 byte đầu → mật khẩu dài bị cắt ngầm; còn nguy cơ DoS với chuỗi rất dài. | Đặt max (vd 64–128 ký tự, tính theo byte UTF-8) và thêm thông báo lỗi. |
| 4 | TB | Chỉ giới hạn theo email, **không giới hạn theo IP** cho `forgot` → có thể spam nhiều email khác nhau, và bị dùng gửi thư hàng loạt. | Thêm giới hạn IP / CAPTCHA. |
| 5 | TB | **Không có email thông báo "mật khẩu của bạn vừa được đổi"** sau reset. | Bổ sung email cảnh báo (best practice). |
| 6 | TB | Định dạng link chưa rõ: URL web, deep link mobile, tham số token đặt ở query/fragment (rò qua Referer/log). | Chốt format link; ưu tiên fragment hoặc đổi token sang POST ngay khi vào trang. |
| 7 | TB | Chưa nói có cấm dùng lại mật khẩu cũ khi đặt mới không. | Chốt (có thể "không áp dụng" ở bản mẫu). |
| 8 | TB | Chưa có màn hình/trạng thái cho: link hết hạn (CTA "Yêu cầu link mới"), đặt lại thành công (điều hướng về AUTH_01). | Bổ sung UI state. |
| 9 | Thấp | Response mẫu `message` bằng tiếng Anh trong khi UI tiếng Việt – chưa nêu cơ chế i18n (client map theo `code`?). | Chốt client tự hiển thị theo `code`. |
| 10 | Thấp | Chống timing attack: nhánh gửi email thật chậm hơn nhánh không gửi → lộ tài khoản. | Gửi email bất đồng bộ qua queue. |
| 11 | Thấp | Counter 3/giờ của AUTH_02 và AUTH_03 (resend) là riêng hay chung? | Ghi rõ là riêng. |

## 4. Câu hỏi cần xác nhận
| # | Câu hỏi | Hỏi ai |
| :-: | :--- | :--- |
| Q1 | Cơ chế thu hồi access JWT sau reset? | Tech Lead / Security |
| Q2 | Reset có mở khóa tài khoản đang bị tạm khóa? | BA |
| Q3 | Độ dài tối đa mật khẩu và chính sách độ phức tạp (nếu có)? | BA / Security |
| Q4 | Người dùng mật khẩu hết hạn (AUTH_01 BR-09) đi qua luồng này? | PM |

## 5. Action items
| # | Việc | Owner | Hạn |
| :-: | :--- | :--- | :--- |
| A1 | Chốt BR-07 và cập nhật status DD từ "cần xác nhận" | Tech Lead + BA | _(điền)_ |
| A2 | Thêm max length mật khẩu vào cả 3 DD AUTH | BA | _(điền)_ |
| A3 | Bổ sung email thông báo đổi mật khẩu và giới hạn IP | BA | _(điền)_ |

## 6. Gợi ý test case bổ sung
- Gọi `forgot` với email không tồn tại / chưa xác minh / bị khóa → response y hệt (kể cả thời gian xấp xỉ).
- Yêu cầu 4 lần trong 1 giờ → lần 4 không gửi mail nhưng vẫn `202`.
- Dùng token lần 2; dùng token cũ sau khi có token mới; token sau 30 phút → đều `AUTH_010`.
- Reset xong rồi dùng refresh token cũ → bị từ chối.
