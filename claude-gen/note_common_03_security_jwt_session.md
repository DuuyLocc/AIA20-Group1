# NOTE PHÂN TÍCH: COMMON 3 – Security, JWT & Session Management

| Mục | Nội dung |
| :--- | :--- |
| **Tài liệu phân tích** | `3_security_jwt_session_management.md` |
| **Ngày phân tích** | 20/11/2026 |
| **Người tham dự** | _(điền)_ |
| **Mức độ sẵn sàng** | Trung bình – lõi JWT thiếu so với các DD |

## 1. Tóm tắt
JWT HS256 (JJWT), `rememberMe` = access token sống **30 ngày** (mặc định 24h), BCrypt strength 12, khóa tài khoản và giới hạn IP bằng Redis, 10 quy tắc bảo mật bắt buộc cho AUTH_01/02/03.

## 2. Các điểm đã rõ
- Hash BCrypt 12; chuẩn hóa email; giữ nguyên mật khẩu.
- Key `login:fail:{normalizedEmail}` TTL 15 phút, ≥5 → `AUTH_002`; IP đếm riêng, ≥10 → `AUTH_006`; chỉ tin IP từ kết nối trực tiếp hoặc proxy tin cậy.
- Kiểm tra mật khẩu **trước** khi trả `AUTH_007` (khớp BR-07; giải quyết một phần vấn đề lộ tài khoản).
- Token xác minh/reset: ngẫu nhiên, một lần, chỉ lưu hash, token mới vô hiệu token cũ, không log.

## 3. Mâu thuẫn / thiếu sót phát hiện

| # | Mức | Vấn đề | Đề xuất |
| :-: | :-: | :--- | :--- |
| 1 | Cao | **Không có refresh token ở bất cứ đâu.** `JwtTokenProvider` chỉ phát một access token; "remember me" chỉ kéo dài TTL access lên 30 ngày. Nhưng Rule 10 và AUTH_02 BR-07 nói "vô hiệu hóa refresh-token sessions". Hệ quả: JWT stateless sống 30 ngày **không thu hồi được** khi đổi/reset mật khẩu, người dùng bị khóa/ban, hoặc đăng xuất. Mặc định 24h cũng dài. | Chọn một: (a) access ngắn (15–30 phút) + refresh token lưu DB/Redis (có thể thu hồi), (b) thêm `token_version`/denylist theo `jti` kiểm tra mỗi request. Thêm API refresh/logout. |
| 2 | Cao | **Không kiểm tra trạng thái tài khoản mỗi request**: filter chỉ `validateToken`; user `BANNED`/`INACTIVE`/mật khẩu hết hạn vẫn dùng token cũ. | Filter tra cache trạng thái hoặc dùng `token_version`. |
| 3 | Cao | **Mật khẩu hết hạn (Rule 7)**: "không cấp token thường, phải đổi mật khẩu" nhưng không có token phạm vi hẹp hay API đổi mật khẩu. (Vẫn là lỗ hổng của AUTH_01 BR-09.) | Định nghĩa token `scope=password_change` hoặc dẫn sang luồng AUTH_02. |
| 4 | TB | **Cửa sổ khóa có thể sai**: key TTL tính từ lần sai đầu; nếu sai lần 1 ở phút 0 và lần 5 ở phút 14 thì chỉ khóa còn 1 phút. Lần thứ 5 đã trả `AUTH_002` (nghĩa là mật khẩu đúng ở lần 5 cũng bị khóa?). DD nói "5 lần liên tiếp" nhưng cơ chế là đếm trong cửa sổ, xóa khi thành công. | Chốt: đến lần 5 thì set key khóa riêng TTL 15 phút từ lúc khóa; lần 5 vẫn trả `AUTH_001`, các lần sau mới `AUTH_002`. |
| 5 | TB | **Redis "optional"** ở phần Tech Stack nhưng Rule 2/3 bắt buộc dùng Redis. Redis down thì mở (fail-open) hay đóng? Chưa nêu; đếm có tính email không tồn tại không (nên có). | Chốt Redis bắt buộc + chiến lược lỗi + đếm cả email không tồn tại. |
| 6 | TB | **`subject` = email** (`getCurrentUserEmail` dùng `authentication.getName()`): JWT đọc được nội dung (PII), đổi email sẽ vô hiệu; domain dùng `user_id` UUID. `SecurityUtils` không có `getCurrentUserId()`. | Dùng `user_id` làm `sub`, thêm `getCurrentUserId()`. |
| 7 | TB | **Thiếu hẳn**: nơi lưu token phía web (localStorage → XSS / cookie HttpOnly → CSRF), CORS, security headers, logout, cơ chế **phân quyền tài nguyên** (kiểm tra owner/visibility/block ở server: policy service hay `@PreAuthorize`), mô hình role cho Platform Moderator. | Bổ sung mục Authorization + Role model. |
| 8 | TB | **Thiết bị mới (Rule 6)**: chưa có bảng lưu `device_id`, thời hạn nhớ, số lượng tối đa; `X-Device-Id` thiếu thì sao. | Thêm entity `UserDevice`; chốt hành vi thiếu header. |
| 9 | TB | **BCrypt cắt 72 byte** và không có max length mật khẩu (vẫn mở). Secret key Base64: không yêu cầu độ dài tối thiểu 256-bit hay xoay khóa; thuật toán không khai báo tường minh. | Thêm max length (tính byte), validate độ dài key khi khởi động, nêu `HS256` tường minh. |
| 10 | Thấp | Rule 9/10: thiếu **giới hạn theo IP** và CAPTCHA cho register/resend/forgot; không yêu cầu gửi mail bất đồng bộ để tránh timing leak. | Bổ sung. |
| 11 | Thấp | `validateToken` log WARN mọi token sai → dễ bị làm ngập log. | Hạ DEBUG hoặc rate-limit log. |

## 4. Câu hỏi cần xác nhận
| # | Câu hỏi | Hỏi ai |
| :-: | :--- | :--- |
| Q1 | Dùng refresh token hay `token_version`/denylist? TTL access và refresh? | Tech Lead / Security |
| Q2 | Fail-open hay fail-closed khi Redis lỗi? | Tech Lead |
| Q3 | Token lưu ở đâu trên web/mobile? | FE / Security |
| Q4 | Cách cấp và kiểm tra quyền Platform Moderator? | PM / Tech Lead |

## 5. Action items
| # | Việc | Owner | Hạn |
| :-: | :--- | :--- | :--- |
| A1 | Thiết kế lại phiên: access ngắn + refresh/revocation, cập nhật AUTH_01/02 | Tech Lead + BA | _(điền)_ |
| A2 | Viết quy tắc lock theo cơ chế khóa riêng | Dev + BA | _(điền)_ |
| A3 | Thêm mục Authorization (policy owner/visibility/block) và Role model | Tech Lead | _(điền)_ |
| A4 | Đổi `sub` sang `user_id`, thêm `jti`/`token_version` | Dev | _(điền)_ |
