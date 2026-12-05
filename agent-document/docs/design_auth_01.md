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
| 5 | **Đăng nhập** | Primary Button | - | - Trạng thái mặc định: Enable.<br>- Khi đang gọi API: Disable button và hiển thị icon Loading để tránh user click nhiều lần (double-click). |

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
* **BR-02 (Khóa tài khoản tạm thời):** Nếu người dùng nhập sai mật khẩu quá **5 lần liên tiếp**, tài khoản sẽ bị tạm khóa trong **15 phút**. Hiển thị thông báo: *"Bạn đã nhập sai quá nhiều lần. Vui lòng thử lại sau 15 phút."*
* **BR-03 (Tài khoản bị vô hiệu hóa):** Nếu tài khoản có trạng thái `Inactive` hoặc `Banned` $\rightarrow$ Hiển thị thông báo: *"Tài khoản của bạn đã bị khóa. Vui lòng liên hệ bộ phận CSKH."*
* **BR-04 (Lỗi kết nối mạng/Server):** Nếu API timeout hoặc lỗi 500 $\rightarrow$ Hiển thị Toast message: *"Hệ thống đang bận, vui lòng thử lại sau."*

---

## 6. Đặc tả API (API Specification - Tóm tắt cho Dev)

* **Endpoint:** `POST /api/v1/auth/login`
* **Request Body (JSON):**
  ```json
  {
    "email": "user@example.com",
    "password": "Password123!",
    "remember_me": true
  }

  