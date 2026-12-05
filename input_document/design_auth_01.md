# DETAIL DESIGN: CHỨC NĂNG ĐĂNG NHẬP (LOGIN)

| Thông tin tài liệu | Chi tiết |
| :--- | :--- |
| **Tên chức năng** | Đăng nhập hệ thống bằng Email & Mật khẩu |
| **Mã chức năng** | `AUTH_01` |
| **Người tạo** | Business Analyst |
| **Trạng thái** | Draft (Bản nháp) |
| **Ngày cập nhật** | 14/11/2026 |

---

## 1. Mục tiêu & Phạm vi (Overview)
* **Mục tiêu:** Cho phép người dùng đã có tài khoản đăng nhập vào hệ thống để sử dụng các tính năng dành cho thành viên.
* **Đối tượng sử dụng:** Tất cả người dùng (End-user) chưa đăng nhập.
* **Nền tảng áp dụng:** Web App / Mobile App.

---

## 2. Luồng xử lý chính (Main Flow)
1. Người dùng truy cập màn hình **Đăng nhập**.
2. Người dùng nhập **Email** và **Mật khẩu**.
3. Người dùng nhấn nút **Đăng nhập**.
4. Hệ thống kiểm tra định dạng dữ liệu (Client-side validation).
5. Hệ thống gửi thông tin xác thực lên Server (API).
6. Server kiểm tra thông tin:
   * **Nếu hợp lệ:** Trả về `Access Token`, hệ thống lưu phiên đăng nhập và điều hướng người dùng vào **Trang chủ (Dashboard)**.
   * **Nếu không hợp lệ:** Trả về mã lỗi, hệ thống hiển thị thông báo lỗi tương ứng trên màn hình.

---

## 3. Đặc tả giao diện & Trường dữ liệu (UI & Field Specifications)

| STT | Tên trường / Thành phần | Loại Control | Bắt buộc (Required) | Mô tả & Quy tắc hiển thị |
| :-: | :--- | :--- | :-: | :--- |
| 1 | **Email** | Textbox | Có | - Placeholder: `Nhập địa chỉ email của bạn`<br>- Tự động trim khoảng trắng đầu/cuối. |
| 2 | **Mật khẩu** | Password Input | Có | - Placeholder: `Nhập mật khẩu`<br>- Mặc định ẩn ký tự dưới dạng dấu chấm (`••••••`).<br>- Có icon "Con mắt" bên phải để bật/tắt chế độ xem mật khẩu. |
| 3 | **Ghi nhớ đăng nhập** | Checkbox | Không | - Mặc định: Không tích chọn (`Unchecked`).<br>- Nếu tích chọn: Lưu phiên đăng nhập trong 30 ngày. |
| 4 | **Quên mật khẩu?** | Text Link | Không | - Khi click: Điều hướng sang màn hình `Quên mật khẩu (AUTH_02)`. |
| 5 | **Đăng ký tài khoản** | Text Link | Không | - Khi click: Điều hướng sang màn hình `Đăng ký tài khoản (AUTH_03)`. |
| 6 | **Đăng nhập** | Primary Button | - | - Trạng thái mặc định: Enable.<br>- Khi đang gọi API: Disable button và hiển thị icon Loading để tránh user click nhiều lần (double-click). |

---

## 4. Quy tắc kiểm tra dữ liệu (Validation Rules)

Hệ thống thực hiện kiểm tra theo thứ tự ưu tiên từ trên xuống dưới ngay khi người dùng nhấn nút **Đăng nhập**:

| Trường | Điều kiện lỗi | Thông báo lỗi (Error Message) |
| :--- | :--- | :--- |
| **Email** | Bỏ trống | `Vui lòng nhập địa chỉ email.` |
| **Email** | Sai định dạng email (thiếu `@`, thiếu tên miền...) | `Địa chỉ email không đúng định dạng.` |
| **Mật khẩu** | Bỏ trống | `Vui lòng nhập mật khẩu.` |
| **Mật khẩu** | Độ dài < 8 ký tự | `Mật khẩu phải có ít nhất 8 ký tự.` |

---

## 5. Xử lý ngoại lệ & Quy tắc nghiệp vụ (Business Rules & Exception Handling)

* **BR-01 (Sai thông tin xác thực):** Nếu Email không tồn tại trong hệ thống HOẶC Mật khẩu không khớp với Email $\rightarrow$ Hiển thị thông báo chung: *"Email hoặc mật khẩu không chính xác. Vui lòng thử lại."* (Không thông báo cụ thể sai email hay sai pass để đảm bảo bảo mật).
* **BR-02 (Khóa tài khoản tạm thời):** Nếu người dùng nhập sai mật khẩu **5 lần liên tiếp**, tài khoản sẽ bị tạm khóa trong **15 phút**. Hiển thị thông báo: *"Bạn đã nhập sai quá nhiều lần. Vui lòng thử lại sau 15 phút."*
* **BR-03 (Tài khoản bị vô hiệu hóa):** Nếu tài khoản có trạng thái `Inactive` hoặc `Banned` $\rightarrow$ Hiển thị thông báo: *"Tài khoản của bạn đã bị khóa. Vui lòng liên hệ bộ phận CSKH."*
* **BR-04 (Lỗi kết nối mạng/Server):** Nếu API timeout hoặc lỗi 500 $\rightarrow$ Hiển thị Toast message: *"Hệ thống đang bận, vui lòng thử lại sau."*
* **BR-05 (Chuẩn hóa Email):** Server loại bỏ khoảng trắng đầu/cuối và so khớp Email không phân biệt chữ hoa/thường. Mật khẩu được giữ nguyên như người dùng nhập, không tự động trim.
* **BR-06 (Giới hạn đăng nhập theo IP):** Nếu một IP có **10 lần xác thực thất bại trong 15 phút**, hệ thống từ chối các yêu cầu đăng nhập tiếp theo từ IP đó trong thời gian còn lại của cửa sổ 15 phút. Giới hạn này độc lập với khóa tài khoản theo BR-02.
* **BR-07 (Email chưa xác minh):** Sau khi thông tin đăng nhập hợp lệ, nếu Email chưa được xác minh thì từ chối đăng nhập và yêu cầu người dùng xác minh Email.
* **BR-08 (Đăng nhập từ thiết bị mới):** Client gửi `X-Device-Id` là UUID ngẫu nhiên ổn định cho mỗi browser/app installation. Sau khi đăng nhập thành công từ thiết bị chưa ghi nhận, hệ thống gửi email cảnh báo đến địa chỉ Email đã đăng ký. Cảnh báo không chặn đăng nhập; nếu gửi email lỗi, đăng nhập vẫn thành công và hệ thống ghi nhận lỗi để xử lý lại. Không dùng fingerprint hoặc vị trí địa lý để nhận diện thiết bị.
* **BR-09 (Mật khẩu hết hạn):** Mật khẩu hết hạn sau **90 ngày** kể từ lần đổi gần nhất. Nếu hết hạn, hệ thống không cấp quyền truy cập thông thường và yêu cầu người dùng đổi mật khẩu trước khi tiếp tục. Màn hình/API đổi mật khẩu nằm ngoài phạm vi `AUTH_01` và cần được đặc tả riêng nếu chưa có.

---

## 6. Đặc tả API (API Specification - Tóm tắt cho Dev)

* **Endpoint:** `POST /api/v1/auth/login`
* **Content-Type:** `application/json`
* **Header bắt buộc:** `X-Device-Id: <UUID>` — ID ngẫu nhiên ổn định của browser/app installation, dùng cho BR-08.
* **Request Body (JSON):**
  ```json
  {
    "email": "user@example.com",
    "password": "Password123!",
    "remember_me": true
  }
  ```
* **Response thành công (`200 OK`):**
  ```json
  {
    "success": true,
    "code": "SUCCESS",
    "message": "Success",
    "timestamp": "2026-11-14T12:00:00Z",
    "data": {
      "access_token": "<jwt>",
      "token_type": "Bearer"
    }
  }
  ```
* **Response lỗi:** Trả về theo cấu trúc `ApiResponse` chuẩn; mã lỗi và HTTP status cho các trường hợp đăng nhập:

  | Trường hợp | HTTP Status | Error Code |
  | :--- | :-: | :--- |
  | Email hoặc mật khẩu không chính xác (BR-01) | 401 | `AUTH_001` |
  | Tài khoản tạm khóa (BR-02) | 423 | `AUTH_002` |
  | Tài khoản bị vô hiệu hóa (BR-03) | 403 | `AUTH_003` |
  | Lỗi hệ thống (BR-04) | 500 | `SYS_500` |
  | Dữ liệu request không hợp lệ | 400 | `REQ_400` |
  | IP vượt giới hạn đăng nhập (BR-06) | 429 | `AUTH_006` |
  | Email chưa xác minh (BR-07) | 403 | `AUTH_007` |
  | Mật khẩu hết hạn (BR-09) | 403 | `AUTH_008` |

---

## 7. Tài liệu tham chiếu (References)

* [Standard API Response & Pagination](../common_document/1_standard_api_response_pagination.md) — Cấu trúc response API thành công, lỗi và phân trang.
* [Global Exception Handling & Error Codes](../common_document/2_global_exception_handling_error_codes.md) — Quy ước xử lý ngoại lệ và mã lỗi cho các trường hợp xác thực và validation.
* [Security, JWT & Session Management](../common_document/3_security_jwt_session_management.md) — Hash mật khẩu, JWT, kiểm soát đăng nhập theo tài khoản/IP, xác minh Email, thiết bị mới và hạn dùng mật khẩu.
* [Custom Validation, Logging & Utilities](../common_document/5_validation_logging_utilities.md) — Quy ước validation, chuẩn hóa Email mà không làm thay đổi mật khẩu, logging và tiện ích dùng chung.
* [AUTH_02 - Quên mật khẩu](./design_auth_02.md) — Chức năng được liên kết từ trường **Quên mật khẩu?** ở Mục 3.

  