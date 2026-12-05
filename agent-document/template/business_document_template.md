# DETAIL DESIGN: [FUNCTION NAME] ([FUNCTION CODE])

| Thông tin tài liệu | Chi tiết |
| :--- | :--- |
| **Tên chức năng** | `[Tên chức năng]` |
| **Mã chức năng** | `[FUNCTION_CODE]` |
| **Người tạo** | `[Role or owner]` |
| **Trạng thái** | `[Draft / Review / Approved]` |
| **Ngày cập nhật** | `[DD/MM/YYYY]` |

---

## 1. Mục tiêu & Phạm vi (Overview)

* **Mục tiêu:** `[Kết quả nghiệp vụ cần đạt]`
* **Đối tượng sử dụng:** `[Nhóm người dùng]`
* **Nền tảng áp dụng:** `[Web / Mobile / API / Other]`
* **Trong phạm vi:** `[Nội dung được bao gồm]`
* **Ngoài phạm vi:** `[Nội dung không được bao gồm]`

---

## 2. Luồng xử lý chính (Main Flow)

1. `[Bước người dùng bắt đầu]`
2. `[Dữ liệu người dùng nhập hoặc thao tác]`
3. `[Kiểm tra phía Client]`
4. `[Yêu cầu gửi lên Server]`
5. `[Xử lý và kết quả thành công]`
6. `[Kết quả không thành công, nếu có]`

---

## 3. Đặc tả giao diện & Trường dữ liệu (UI & Field Specifications)

| STT | Tên trường / Thành phần | Loại Control | Bắt buộc (Required) | Mô tả & Quy tắc hiển thị |
| :-: | :--- | :--- | :-: | :--- |
| 1 | `[Field or component]` | `[Textbox / Button / Link / Other]` | `[Có / Không / -]` | `[Placeholder, default, behavior, navigation]` |

---

## 4. Quy tắc kiểm tra dữ liệu (Validation Rules)

| Trường | Điều kiện lỗi | Thông báo lỗi (Error Message) |
| :--- | :--- | :--- |
| `[Field]` | `[Invalid condition]` | `[Exact user-facing message]` |

---

## 5. Xử lý ngoại lệ & Quy tắc nghiệp vụ (Business Rules & Exception Handling)

* **BR-01 ([Rule name]):** `[Condition, required behavior, and user-facing result]`
* **BR-02 ([Rule name]):** `[Condition, required behavior, and user-facing result]`

---

## 6. Đặc tả API (API Specification)

* **Endpoint:** `[HTTP METHOD] /api/...`
* **Content-Type:** `application/json`
* **Headers:** `[Required headers, if any]`
* **Request Body (JSON):**
  ```json
  {
    "[field]": "[value]"
  }
  ```
* **Success Response:** `[HTTP status and response body]`
* **Error Responses:** `[HTTP status, error code, and condition]`

---

## 7. Tài liệu tham chiếu (References)

* `[Common document](../common_document/document_name.md)` — `[Rule or contract reused]`.
* `[Related feature](related_design.md)` — `[Related behavior]`.
