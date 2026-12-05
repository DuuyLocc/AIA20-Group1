# NOTE PHÂN TÍCH: COMMON 5 – Validation, Logging & Utilities

| Mục | Nội dung |
| :--- | :--- |
| **Tài liệu phân tích** | `5_validation_logging_utilities.md` |
| **Ngày phân tích** | 20/11/2026 |
| **Người tham dự** | _(điền)_ |

## 1. Tóm tắt
`StringTrimDeserializer` (chỉ áp cho field email), `LoggingAspect` đo thời gian mọi `@RestController`, `MaskingUtils.maskEmail`, và quy tắc mức log TRACE/DEBUG/INFO/WARN/ERROR.

## 2. Các điểm đã rõ
- Không trim toàn cục; mật khẩu và token giữ nguyên.
- Trim ở field; chuẩn hóa hoa/thường làm riêng trước khi tra cứu.
- Cảnh báo API chậm > 2 giây; không log `password`, `access_token`.

## 3. Mâu thuẫn / thiếu sót phát hiện

| # | Mức | Vấn đề | Đề xuất |
| :-: | :-: | :--- | :--- |
| 1 | TB | **Aspect log `ERROR` cho mọi exception** (kể cả `AppException`, lỗi validation), mâu thuẫn quy tắc "WARN cho lỗi nghiệp vụ do client" và log trùng với `GlobalExceptionHandler`. Alert theo ERROR sẽ báo giả. | Bắt `AppException` riêng (log WARN hoặc bỏ qua), chỉ ERROR cho lỗi hệ thống; tránh log hai lần. |
| 2 | TB | **Log `ex.getMessage()`** có thể chứa PII (email, SQL param). Không có request/correlation ID (MDC) nên khó truy vết; không gắn `user_id`. | Thêm MDC (`request_id`, `user_id`), che message nhạy cảm. |
| 3 | TB | **Lombok `@Data` trên request DTO** sinh `toString()` chứa `password`/`token` → lộ nếu ai log object. | Quy định `@ToString.Exclude` cho field nhạy cảm, hoặc dùng `record` + masking. |
| 4 | TB | `MaskingUtils` chỉ che email; mô tả nhắc số điện thoại nhưng chưa có; không che IP, `X-Device-Id`, token. `split("@")` sai với chuỗi nhiều `@`. | Bổ sung `maskPhone`, `maskIp`, dùng `lastIndexOf('@')`. |
| 5 | TB | **Chuẩn hóa Unicode tiếng Việt**: tên/bio/tìm kiếm có thể ở dạng NFC hoặc NFD → "Nguyễn" khác nhau về byte, tìm kiếm và trùng lặp sai. Đếm "ký tự" (80, 500, 4000, 5000) theo UTF-16 hay code point (emoji = 2 đơn vị)? | Chuẩn hóa NFC khi nhận input; đếm theo code point; bỏ dấu cho tìm kiếm. |
| 6 | TB | **Chưa có chính sách XSS / sanitize** cho `bio`, bài viết, bình luận, tin nhắn, tên nhóm, URL avatar (đã chỉ nhận URL hệ thống). | Quy định lưu thô + encode khi hiển thị, hoặc sanitize server-side; kiểm tra ký tự điều khiển. |
| 7 | Thấp | Trim bằng `String.trim()` chỉ bỏ ký tự ASCII ≤ U+0020; nên dùng `strip()` cho khoảng trắng Unicode. Trim query param `q` (tìm kiếm) không được đề cập. | Dùng `strip()`; mở rộng cho param. |
| 8 | Thấp | Thiếu tiện ích dùng chung cho: validate UUID/path param, giới hạn phân trang, validate upload (loại/dung lượng), rate limiter. | Bổ sung hoặc ghi chưa có. |
| 9 | Thấp | Chưa có quy định lưu giữ log (retention) và truy cập log chứa dữ liệu cá nhân. | Hỏi Security/Legal. |

## 4. Câu hỏi cần xác nhận
| # | Câu hỏi | Hỏi ai |
| :-: | :--- | :--- |
| Q1 | Giới hạn độ dài tính theo code point hay UTF-16? | BA / Dev |
| Q2 | Chuẩn hóa NFC/bỏ dấu cho tìm kiếm tên? | BA |
| Q3 | Chính sách sanitize nội dung người dùng? | Security |

## 5. Action items
| # | Việc | Owner | Hạn |
| :-: | :--- | :--- | :--- |
| A1 | Sửa `LoggingAspect` (mức log, MDC) | Dev | _(điền)_ |
| A2 | Quy ước `@ToString.Exclude` cho DTO nhạy cảm | Dev | _(điền)_ |
| A3 | Thêm tiện ích NFC + đếm code point + sanitize | Dev + Security | _(điền)_ |
