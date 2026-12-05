# DETAIL DESIGN: CHỨC NĂNG ĐĂNG KÝ TÀI KHOẢN (REGISTER)

| Thông tin tài liệu | Chi tiết |
| :--- | :--- |
| **Tên chức năng** | Đăng ký tài khoản mới bằng Email & Mật khẩu |
| **Mã chức năng** | `AUTH_03` |
| **Người tạo** | Business Analyst |
| **Trạng thái** | Draft (Bản nháp) |
| **Ngày cập nhật** | 14/11/2026 |

---

## 1. Mục tiêu & Phạm vi (Overview)
* **Mục tiêu:** Cho phép người dùng tạo tài khoản mới bằng Email và Mật khẩu.
* **Đối tượng sử dụng:** Người dùng chưa có tài khoản hoặc chưa đăng nhập.
* **Nền tảng áp dụng:** Web App / Mobile App.
* **Phạm vi:** Đăng ký, xác minh quyền sở hữu Email và gửi lại link xác minh. Đăng nhập thực hiện theo [AUTH_01](./design_auth_01.md).

---

## 2. Luồng xử lý chính (Main Flow)
1. Người dùng mở màn hình **Đăng ký**.
2. Người dùng nhập **Email**, **Mật khẩu**, **Xác nhận mật khẩu** và đồng ý với **Điều khoản sử dụng & Chính sách quyền riêng tư**.
3. Client kiểm tra dữ liệu cơ bản rồi gửi yêu cầu đăng ký lên Server.
4. Server chuẩn hóa Email, kiểm tra dữ liệu và tạo tài khoản ở trạng thái `PENDING_VERIFICATION` nếu Email chưa được sử dụng.
5. Hệ thống gửi link xác minh đến Email. Client hiển thị thông báo chung rằng nếu có thể hoàn tất đăng ký, hướng dẫn xác minh sẽ được gửi đến Email đã nhập.
6. Người dùng mở link. Client gửi token đến API xác minh; nếu token hợp lệ, Server đánh dấu Email đã xác minh và chuyển tài khoản sang `ACTIVE`.
7. Người dùng đăng nhập bằng chức năng `AUTH_01`.

---

## 3. Đặc tả giao diện & Trường dữ liệu (UI & Field Specifications)

| STT | Tên trường / Thành phần | Loại Control | Bắt buộc (Required) | Mô tả & Quy tắc hiển thị |
| :-: | :--- | :--- | :-: | :--- |
| 1 | **Email** | Textbox | Có | - Placeholder: `Nhập địa chỉ email của bạn`<br>- Trim khoảng trắng đầu/cuối; so khớp không phân biệt chữ hoa/thường. |
| 2 | **Mật khẩu** | Password Input | Có | - Mặc định ẩn ký tự.<br>- Tối thiểu 8 ký tự, theo quy tắc của `AUTH_01`.<br>- Không tự động trim hoặc đổi chữ hoa/thường. |
| 3 | **Xác nhận mật khẩu** | Password Input | Có | Phải khớp chính xác với Mật khẩu. |
| 4 | **Đồng ý điều khoản** | Checkbox | Có | Mặc định không tích chọn; người dùng phải đồng ý Điều khoản sử dụng & Chính sách quyền riêng tư để tiếp tục. |
| 5 | **Đăng ký** | Primary Button | - | Disable khi đang gửi yêu cầu để tránh gửi lặp. |
| 6 | **Gửi lại link xác minh** | Text Link / Button | Không | Hiển thị ở màn hình hướng dẫn xác minh; gửi lại link nếu tài khoản đang chờ xác minh và chưa vượt giới hạn gửi. |

---

## 4. Quy tắc kiểm tra dữ liệu (Validation Rules)

| Trường | Điều kiện lỗi | Thông báo lỗi (Error Message) |
| :--- | :--- | :--- |
| **Email** | Bỏ trống | `Vui lòng nhập địa chỉ email.` |
| **Email** | Sai định dạng | `Địa chỉ email không đúng định dạng.` |
| **Mật khẩu** | Bỏ trống | `Vui lòng nhập mật khẩu.` |
| **Mật khẩu** | Độ dài < 8 ký tự | `Mật khẩu phải có ít nhất 8 ký tự.` |
| **Xác nhận mật khẩu** | Bỏ trống hoặc không khớp Mật khẩu | `Mật khẩu xác nhận không khớp.` |
| **Đồng ý điều khoản** | Chưa tích chọn | `Vui lòng đồng ý với điều khoản để tiếp tục.` |

---

## 5. Quy tắc nghiệp vụ (Business Rules)

* **BR-01 (Chuẩn hóa & duy nhất Email):** Server trim khoảng trắng đầu/cuối và chuẩn hóa Email không phân biệt chữ hoa/thường trước khi kiểm tra trùng lặp. Mật khẩu được giữ nguyên như người dùng nhập.
* **BR-02 (Mật khẩu):** Mật khẩu phải có ít nhất 8 ký tự và phần xác nhận phải khớp chính xác. Server lưu mật khẩu dưới dạng hash bằng cơ chế tại tài liệu Security; không lưu mật khẩu gốc.
* **BR-03 (Chấp thuận điều khoản):** Chỉ tạo tài khoản khi người dùng đồng ý. Server lưu thời điểm và phiên bản điều khoản đang có hiệu lực; không tin phiên bản điều khoản do client tự gửi.
* **BR-04 (Trạng thái tài khoản):** Tài khoản mới ở trạng thái `PENDING_VERIFICATION`; chưa được đăng nhập hoặc nhận access token. Chỉ chuyển sang `ACTIVE` sau khi xác minh Email thành công.
* **BR-05 (Link xác minh):** Token xác minh phải ngẫu nhiên, dùng một lần, hết hạn sau **24 giờ** và chỉ lưu hash token ở Server. Khi phát hành link mới, link cũ mất hiệu lực.
* **BR-06 (Không tiết lộ Email đã tồn tại):** Với dữ liệu hợp lệ, API luôn trả thông báo chung và cùng HTTP status dù Email mới, đã đăng ký hoặc đang chờ xác minh. Không gửi link mới cho tài khoản đã `ACTIVE`.
* **BR-07 (Gửi lại link):** Chỉ gửi link mới cho tài khoản đang `PENDING_VERIFICATION`; tối đa **3 email xác minh cho mỗi Email chuẩn hóa trong mỗi giờ**. Các trường hợp khác vẫn nhận cùng phản hồi chung.
* **BR-08 (Gửi Email lỗi):** Nếu dịch vụ Email lỗi, tài khoản vẫn giữ trạng thái `PENDING_VERIFICATION`; không tự kích hoạt tài khoản. Ghi nhận lỗi để retry, không ghi token xác minh vào log.
* **BR-09 (Xác minh không hợp lệ):** Token sai, đã dùng hoặc hết hạn không kích hoạt tài khoản; API trả mã `AUTH_009`.

---

## 6. Đặc tả API (API Specification - Tóm tắt cho Dev)

### 6.1 Đăng ký tài khoản
* **Endpoint:** `POST /api/v1/auth/register`
* **Content-Type:** `application/json`
* **Request Body (JSON):**
  ```json
  {
    "email": "user@example.com",
    "password": "Password123!",
    "confirm_password": "Password123!",
    "terms_accepted": true
  }
  ```
* **Response:** `202 Accepted`, dùng cùng response cho Email mới, Email đã tồn tại và Email đang chờ xác minh để tránh dò tìm tài khoản.
  ```json
  {
    "success": true,
    "code": "SUCCESS",
    "message": "If registration can be completed, verification instructions will be sent to this email.",
    "timestamp": "2026-11-14T12:00:00Z"
  }
  ```

### 6.2 Xác minh Email
* **Endpoint:** `POST /api/v1/auth/verify-email`
* **Content-Type:** `application/json`
* **Request Body (JSON):**
  ```json
  {
    "token": "<verification-token>"
  }
  ```
* **Response thành công:** `200 OK`; đánh dấu Email đã xác minh và chuyển tài khoản sang `ACTIVE`. Không tự động đăng nhập.
* **Response lỗi:** Token không hợp lệ, đã dùng hoặc hết hạn trả `400 Bad Request` với mã `AUTH_009`.

### 6.3 Gửi lại link xác minh
* **Endpoint:** `POST /api/v1/auth/resend-verification`
* **Content-Type:** `application/json`
* **Request Body (JSON):**
  ```json
  {
    "email": "user@example.com"
  }
  ```
* **Response:** `202 Accepted` với cùng thông báo chung như API đăng ký, bất kể Email có tồn tại hay đủ điều kiện gửi lại hay không.

---

## 7. Tài liệu tham chiếu (References)

* [Standard API Response & Pagination](../common_document/1_standard_api_response_pagination.md) — Cấu trúc response API thành công và lỗi.
* [Global Exception Handling & Error Codes](../common_document/2_global_exception_handling_error_codes.md) — Quy ước mã lỗi, gồm `REQ_400`, `SYS_500` và `AUTH_009`.
* [Security, JWT & Session Management](../common_document/3_security_jwt_session_management.md) — Hash mật khẩu, chuẩn hóa Email, xác minh Email và bảo vệ token.
* [Custom Validation, Logging & Utilities](../common_document/5_validation_logging_utilities.md) — Trim Email ở cấp field, giữ nguyên Mật khẩu và không ghi token vào log.
