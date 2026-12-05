# NOTE PHÂN TÍCH: COMMON 2 – Global Exception Handling & Error Codes

| Mục | Nội dung |
| :--- | :--- |
| **Tài liệu phân tích** | `2_global_exception_handling_error_codes.md` |
| **Ngày phân tích** | 20/11/2026 |
| **Người tham dự** | _(điền)_ |
| **Mức độ sẵn sàng** | Đủ cho AUTH, **chưa đủ cho SOCIAL** |

## 1. Tóm tắt
`ErrorCode` enum (mã, message mặc định, HTTP status), `AppException`, và `GlobalExceptionHandler` xử lý 3 nhóm: `AppException`, `MethodArgumentNotValidException`, `Exception` (500).

## 2. Các điểm đã rõ
- Danh sách 15 mã: `SYS_500`, `REQ_400`, `REQ_401`, `AUTH_001–010`. **Giải đáp câu hỏi trước:** `AUTH_004 = TOKEN_EXPIRED`, `AUTH_005 = ACCESS_DENIED` (không dùng ở đăng nhập nhưng dùng cho các API cần xác thực).
- Mã khớp bảng trong AUTH_01/02/03 (001/002/003/006/007/008/009/010).

## 3. Mâu thuẫn / thiếu sót phát hiện

| # | Mức | Vấn đề | Đề xuất |
| :-: | :-: | :--- | :--- |
| 1 | Cao | **Handler `Exception.class` nuốt cả lỗi của framework thành `500`**: thiếu header `X-Device-Id` (`MissingRequestHeaderException`), JSON sai (`HttpMessageNotReadableException` → `REQ_401` được khai báo nhưng **không bao giờ được trả**), sai method `405`, sai content-type `415`, sai kiểu path/query (`MethodArgumentTypeMismatch`), `ConstraintViolationException`. Client sai đều thấy "hệ thống bận". | Thêm handler cho các exception trên (hoặc kế thừa `ResponseEntityExceptionHandler`) và map về `REQ_400/401`, `405`, `415`. |
| 2 | Cao | **Chưa có mã lỗi cho SOCIAL**: không có `NOT_FOUND` (404), `FORBIDDEN` cho tài nguyên, `CONFLICT` (409: lời mời trùng, đã là bạn, đã follow), mã cho block, nội dung `HIDDEN/DELETED`, vượt giới hạn media/độ dài, rate limit chung. | Bổ sung nhóm `SOC_xxx`/`RES_xxx`; quyết định dùng `404` thay `403` khi cần không lộ tài nguyên (block, riêng tư). |
| 3 | Cao | **Lỗi do filter Spring Security** (thiếu/hết hạn/sai JWT, `AccessDenied`) không đi qua `@RestControllerAdvice`; `AUTH_004/005` cần `AuthenticationEntryPoint` và `AccessDeniedHandler` trả `ApiResponse`, chưa được nêu. | Thêm hai handler vào Security config. Tách `AUTH_004` (hết hạn) với token sai chữ ký (dùng mã nào?). |
| 4 | TB | **Ngôn ngữ message**: enum toàn tiếng Anh; DD yêu cầu tiếng Việt (vd BR-01 "Email hoặc mật khẩu không chính xác…"). | Chốt: client tự dịch theo `code` (+ i18n), hoặc server dùng `MessageSource`. Sửa DD hoặc enum cho khớp. |
| 5 | TB | **Lỗi validation**: dùng `error.getField()` là tên property Java (`newPassword`) không phải tên JSON (`new_password`); `HashMap` chỉ giữ **một lỗi mỗi field**. Message mặc định của annotation cũng tiếng Anh. | Map sang snake_case, dùng `Map<String, List<String>>`, message theo bảng validation trong DD. |
| 6 | TB | **Validation chéo field** (`confirm_password` khớp `new_password`, `terms_accepted=true`) cần custom constraint; chưa có hướng dẫn hay code mẫu. | Bổ sung `@PasswordMatches` / validator mẫu. |
| 7 | TB | `423 LOCKED` và `403 AUTH_003/007` làm lộ tài khoản tồn tại (xem note AUTH_01 #2). | Quyết định chấp nhận rủi ro hay đổi sang phản hồi chung. |
| 8 | Thấp | Tiêu đề mô tả "BR-01 đến BR-04" nhưng thực tế bao phủ BR của cả 3 DD. | Cập nhật mô tả. |
| 9 | Thấp | `AppException(ErrorCode, customMessage)` cho phép ghi đè message – nguy cơ nhét dữ liệu nhạy cảm vào message trả về. | Quy định chỉ dùng message mặc định cho AUTH. |

## 4. Câu hỏi cần xác nhận
| # | Câu hỏi | Hỏi ai |
| :-: | :--- | :--- |
| Q1 | Danh sách mã lỗi cho SOCIAL (404/403/409/…)? | BA / Tech Lead |
| Q2 | Server hay client chịu trách nhiệm dịch message? | FE / BA |
| Q3 | Khi bị chặn/riêng tư trả `404` hay `403`? | BA / Security |

## 5. Action items
| # | Việc | Owner | Hạn |
| :-: | :--- | :--- | :--- |
| A1 | Mở rộng `GlobalExceptionHandler` (JSON sai, thiếu header, 405/415, ConstraintViolation) | Dev | _(điền)_ |
| A2 | Thiết kế bảng mã lỗi SOCIAL | BA + Dev | _(điền)_ |
| A3 | Thêm `AuthenticationEntryPoint` / `AccessDeniedHandler` | Dev | _(điền)_ |

## 6. Gợi ý test case bổ sung
- Gọi `login` thiếu `X-Device-Id` → phải là `4xx` có `REQ_400`, **không** là `500`.
- Gửi JSON hỏng → `REQ_401`; `GET` vào endpoint `POST` → `405`.
- Lỗi validation 2 rule trên cùng một field → trả cả hai.
- Token hết hạn → `AUTH_004` đúng cấu trúc `ApiResponse`.
