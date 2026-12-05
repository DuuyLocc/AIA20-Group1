# NOTE PHÂN TÍCH DD: AUTH_03 – Đăng ký tài khoản

| Mục | Nội dung |
| :--- | :--- |
| **Tài liệu phân tích** | `design_auth_03.md` (Draft, 14/11/2026) |
| **Ngày phân tích** | 20/11/2026 |
| **Người tham dự** | _(điền)_ |
| **Mức độ sẵn sàng dev** | Trung bình – thiếu field hồ sơ bắt buộc của SOCIAL_01 |

## 1. Tóm tắt
Ba API: `register`, `verify-email`, `resend-verification`; đều trả `202`/`200` chung để chống dò email. Tài khoản mới `PENDING_VERIFICATION`, link xác minh 24 giờ, tối đa 3 email xác minh/giờ/email, lưu thời điểm + phiên bản điều khoản.

## 2. Các điểm đã rõ
- Validation: email, mật khẩu ≥8, xác nhận khớp, bắt buộc đồng ý điều khoản.
- Chưa xác minh thì không đăng nhập, không có token (BR-04).
- Xác minh xong **không tự động đăng nhập** (6.2).
- Server tự lưu phiên bản điều khoản, không tin client (BR-03).
- Lỗi gửi email không kích hoạt tài khoản, chỉ ghi nhận để retry (BR-08).

## 3. Mâu thuẫn / thiếu sót phát hiện

| # | Mức | Vấn đề | Đề xuất |
| :-: | :-: | :--- | :--- |
| 1 | Cao | **Thiếu `display_name`**: SOCIAL_01 quy định `display_name` bắt buộc (1–80 ký tự) và SOCIAL_04 tìm kiếm theo tên hiển thị, nhưng form đăng ký không có trường này. Chưa rõ hồ sơ được tạo lúc nào. | Chọn: (a) thêm `display_name` vào form đăng ký, hoặc (b) onboarding sau lần đăng nhập đầu và chặn tính năng đến khi hoàn tất. |
| 2 | Cao | **Đăng ký lại với email đang `PENDING_VERIFICATION`**: không rõ mật khẩu nào được dùng (cũ hay mới), có gửi link mới không (BR-07 chỉ nói "resend", còn register thì sao?). | Chốt: giữ mật khẩu cũ, chỉ gửi lại link; hoặc cập nhật mật khẩu mới (kèm rủi ro chiếm email). |
| 3 | Cao | **Email đã `ACTIVE` đăng ký lại**: im lặng hoàn toàn. Chủ email thật không biết có người thử đăng ký. | Cân nhắc gửi email "email này đã có tài khoản, quên mật khẩu?" (vẫn giữ response chung). |
| 4 | TB | Không có rate limit theo IP / CAPTCHA cho `register` và `resend-verification` → spam tạo tài khoản, bom hộp thư người khác. | Bổ sung giới hạn IP + CAPTCHA. |
| 5 | TB | Không có **TTL dọn tài khoản chưa xác minh** → chiếm email vĩnh viễn (người thật đăng ký sau bị rơi vào nhánh "đã tồn tại"). | Đặt thời hạn (vd 7 ngày) xóa/giải phóng email. |
| 6 | TB | Không có độ dài tối đa mật khẩu (xem note AUTH_02, BCrypt 72 byte). | Thêm max length. |
| 7 | TB | Checkbox điều khoản không nêu link tới nội dung điều khoản; phiên bản điều khoản "đang có hiệu lực" lấy từ đâu (bảng cấu hình?). | Bổ sung link + nguồn dữ liệu phiên bản. |
| 8 | TB | Tuổi tối thiểu / xác nhận đủ tuổi chưa được đề cập (mạng xã hội thường có yêu cầu). | Hỏi PM/Legal. |
| 9 | Thấp | Email xác minh: nội dung, template, ngôn ngữ, link web vs deep link mobile chưa mô tả. | Bổ sung hoặc tham chiếu tài liệu email chung. |
| 10 | Thấp | Chưa có UI cho `AUTH_009` (link hết hạn → "Gửi lại link xác minh"). | Bổ sung UI state. |
| 11 | Thấp | Gõ nhầm email lúc đăng ký thì không có cách sửa (không có đổi email). | Ghi nhận ngoài phạm vi hoặc cho đăng ký lại sau TTL. |

## 4. Câu hỏi cần xác nhận
| # | Câu hỏi | Hỏi ai |
| :-: | :--- | :--- |
| Q1 | `display_name` nhập lúc đăng ký hay onboarding? | PM / BA |
| Q2 | Đăng ký lại khi đang chờ xác minh: xử lý mật khẩu và link thế nào? | BA / Security |
| Q3 | Thời hạn giữ tài khoản chưa xác minh? | PM |
| Q4 | Có yêu cầu độ tuổi tối thiểu? | PM / Legal |

## 5. Action items
| # | Việc | Owner | Hạn |
| :-: | :--- | :--- | :--- |
| A1 | Đồng bộ trường hồ sơ bắt buộc giữa AUTH_03 và SOCIAL_01 | BA | _(điền)_ |
| A2 | Đặc tả hành vi đăng ký lại cho từng trạng thái (Mới / PENDING / ACTIVE) dạng bảng | BA | _(điền)_ |
| A3 | Thêm giới hạn IP/CAPTCHA và TTL tài khoản chưa xác minh | BA + Security | _(điền)_ |

## 6. Gợi ý test case bổ sung
- Bảng 3 trạng thái email (mới / pending / active) → response giống hệt.
- Xác minh lần 2 cùng token; token của link cũ sau khi phát link mới.
- `terms_accepted=false` gọi thẳng API (bỏ qua client) → bị từ chối `REQ_400`.
- Email service lỗi → tài khoản vẫn `PENDING_VERIFICATION`, có job retry, log không chứa token.
