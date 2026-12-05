# DETAIL DESIGN: CHỨC NĂNG QUÊN MẬT KHẨU (FORGOT PASSWORD)

| Thông tin tài liệu | Chi tiết |
| :--- | :--- |
| **Tên chức năng** | Yêu cầu đặt lại mật khẩu bằng Email |
| **Mã chức năng** | `AUTH_02` |
| **Người tạo** | Business Analyst |
| **Trạng thái** | Draft (cần xác nhận chính sách thu hồi phiên đăng nhập) |
| **Ngày cập nhật** | 14/11/2026 |

---

## 1. Mục tiêu & Phạm vi (Overview)

* **Mục tiêu:** Cho phép người dùng đặt lại mật khẩu khi không còn nhớ mật khẩu hiện tại.
* **Đối tượng sử dụng:** Người dùng chưa đăng nhập.
* **Nền tảng áp dụng:** Web App / Mobile App.
* **Trong phạm vi:** Yêu cầu gửi link đặt lại mật khẩu, xác thực token, đặt mật khẩu mới và xử lý token hết hạn/đã dùng.
* **Ngoài phạm vi:** Đổi mật khẩu khi đang đăng nhập; quản lý chính sách mật khẩu ngoài quy tắc tối thiểu của `AUTH_01`.

## 2. Luồng xử lý chính (Main Flow)

1. Người dùng chọn **Quên mật khẩu?** từ màn hình [AUTH_01](./design_auth_01.md).
2. Người dùng nhập Email và gửi yêu cầu đặt lại mật khẩu.
3. API trả thông báo chung như nhau dù Email không tồn tại, chưa đủ điều kiện, hoặc yêu cầu gửi thư bị giới hạn.
4. Nếu tài khoản đủ điều kiện, hệ thống gửi link có token đặt lại mật khẩu đến Email đã xác minh.
5. Người dùng mở link còn hiệu lực và nhập mật khẩu mới cùng mật khẩu xác nhận.
6. Client gửi token và mật khẩu mới lên API; Server kiểm tra token, cập nhật hash mật khẩu và thời điểm đổi mật khẩu.
7. Hệ thống vô hiệu hóa token; người dùng đăng nhập bằng mật khẩu mới qua `AUTH_01`.

## 3. Đặc tả giao diện & Trường dữ liệu (UI & Field Specifications)

| STT | Tên trường / Thành phần | Loại Control | Bắt buộc (Required) | Mô tả & Quy tắc hiển thị |
| :-: | :--- | :--- | :-: | :--- |
| 1 | **Email** | Textbox | Có | Trim khoảng trắng đầu/cuối; thông báo kết quả không xác nhận Email có tài khoản hay không. |
| 2 | **Gửi link đặt lại** | Primary Button | - | Disable trong lúc gửi; hiển thị trạng thái hoàn tất chung. |
| 3 | **Mật khẩu mới** | Password Input | Có | Ẩn ký tự; tối thiểu 8 ký tự theo `AUTH_01`; không trim hoặc đổi chữ hoa/thường. |
| 4 | **Xác nhận mật khẩu** | Password Input | Có | Phải khớp chính xác với Mật khẩu mới. |
| 5 | **Đặt lại mật khẩu** | Primary Button | - | Chỉ gửi khi dữ liệu hợp lệ; disable trong lúc xử lý. |

## 4. Quy tắc kiểm tra dữ liệu (Validation Rules)

| Trường | Điều kiện lỗi | Thông báo lỗi (Error Message) |
| :--- | :--- | :--- |
| **Email** | Bỏ trống | `Vui lòng nhập địa chỉ email.` |
| **Email** | Sai định dạng | `Địa chỉ email không đúng định dạng.` |
| **Mật khẩu mới** | Bỏ trống | `Vui lòng nhập mật khẩu.` |
| **Mật khẩu mới** | Độ dài < 8 ký tự | `Mật khẩu phải có ít nhất 8 ký tự.` |
| **Xác nhận mật khẩu** | Bỏ trống hoặc không khớp | `Mật khẩu xác nhận không khớp.` |

## 5. Quy tắc nghiệp vụ (Business Rules)

* **BR-01 (Không tiết lộ tài khoản):** Với request hợp lệ, luôn trả cùng status và thông báo chung; không phân biệt Email không tồn tại, chưa xác minh, bị vô hiệu hóa hoặc đang bị giới hạn gửi.
* **BR-02 (Điều kiện gửi thư):** Chỉ gửi link cho tài khoản `ACTIVE` có Email đã xác minh. Không tự kích hoạt hoặc thay đổi trạng thái tài khoản khi yêu cầu đặt lại.
* **BR-03 (Token đặt lại):** Token phải ngẫu nhiên, dùng một lần, hết hạn sau **30 phút** và chỉ lưu hash ở Server. Khi phát hành token mới, token cũ mất hiệu lực. Không đưa token vào log.
* **BR-04 (Giới hạn gửi):** Tối đa **3 email đặt lại cho mỗi Email chuẩn hóa trong mỗi giờ**. Yêu cầu bị giới hạn vẫn nhận phản hồi chung như BR-01.
* **BR-05 (Mật khẩu):** Áp dụng tối thiểu 8 ký tự như `AUTH_01`; Server lưu hash BCrypt theo common security document. Không trim hoặc chuẩn hóa Mật khẩu.
* **BR-06 (Hoàn tất đặt lại):** Chỉ token hợp lệ mới được tiêu thụ; token được vô hiệu hóa sau khi đặt lại thành công. Cập nhật thời điểm đổi mật khẩu để áp dụng quy tắc hết hạn 90 ngày của `AUTH_01`.
* **BR-07 (Phiên đăng nhập):** Sau khi đổi mật khẩu thành công, cần vô hiệu hóa refresh token/phiên hiện có. Cơ chế thu hồi access JWT stateless phải được chốt ở thiết kế triển khai; không được tuyên bố token đã bị thu hồi nếu chưa có cơ chế hỗ trợ.
* **BR-08 (Token không hợp lệ):** Token sai, đã dùng hoặc hết hạn trả mã `AUTH_010`; không tiết lộ token có tồn tại hay thuộc tài khoản nào.

## 6. Đặc tả API (API Specification)

### 6.1 Yêu cầu đặt lại mật khẩu

* **Endpoint:** `POST /api/v1/auth/password/forgot`
* **Content-Type:** `application/json`
* **Request Body (JSON):**
  ```json
  {
    "email": "user@example.com"
  }
  ```
* **Response:** `202 Accepted` với cùng response cho mọi Email hợp lệ:
  ```json
  {
    "success": true,
    "code": "SUCCESS",
    "message": "If password reset can be completed, instructions will be sent to this email.",
    "timestamp": "2026-11-14T12:00:00Z"
  }
  ```

### 6.2 Đặt lại mật khẩu

* **Endpoint:** `POST /api/v1/auth/password/reset`
* **Content-Type:** `application/json`
* **Request Body (JSON):**
  ```json
  {
    "token": "<reset-token>",
    "new_password": "NewPassword123!",
    "confirm_password": "NewPassword123!"
  }
  ```
* **Response thành công:** `200 OK`; cập nhật mật khẩu và thời điểm đổi, vô hiệu hóa token, áp dụng chính sách phiên tại BR-07.
* **Response lỗi:** Token không hợp lệ/đã dùng/hết hạn trả `400 Bad Request` với `AUTH_010`; dữ liệu request không hợp lệ dùng `REQ_400`; lỗi hệ thống dùng `SYS_500`.

## 7. Tài liệu tham chiếu (References)

* [AUTH_01 - Đăng nhập](./design_auth_01.md) — Quy tắc độ dài mật khẩu và hết hạn mật khẩu.
* [Standard API Response & Pagination](../common_document/1_standard_api_response_pagination.md) — Cấu trúc response.
* [Global Exception Handling & Error Codes](../common_document/2_global_exception_handling_error_codes.md) — Mã `AUTH_010`, `REQ_400` và `SYS_500`.
* [Security, JWT & Session Management](../common_document/3_security_jwt_session_management.md) — Hash mật khẩu, xử lý token và bảo vệ phiên.
* [Custom Validation, Logging & Utilities](../common_document/5_validation_logging_utilities.md) — Chuẩn hóa Email, giữ nguyên mật khẩu và bảo vệ dữ liệu log.
