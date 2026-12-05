# NOTE PHÂN TÍCH: COMMON 1 – Standard API Response & Pagination

| Mục | Nội dung |
| :--- | :--- |
| **Tài liệu phân tích** | `1_standard_api_response_pagination.md` |
| **Ngày phân tích** | 20/11/2026 |
| **Người tham dự** | _(điền)_ |

## 1. Tóm tắt
Định nghĩa `ApiResponse<T>` (`success, code, message, timestamp, data, errors`) và `PageResponse<T>` (offset-based, `page_no` bắt đầu từ 1, `total_elements`, `total_pages`, `last`).

## 2. Các điểm đã rõ
- Cấu trúc success/error thống nhất; `errors` dùng cho lỗi theo field; `@JsonInclude(NON_NULL)` nên `202` không có `data` vẫn hợp lệ.
- `PageResponse.from(Page)` đổi 0-based → 1-based.

## 3. Mâu thuẫn / thiếu sót phát hiện

| # | Mức | Vấn đề | Đề xuất |
| :-: | :-: | :--- | :--- |
| 1 | Cao | **Chỉ có offset pagination**, trong khi SOCIAL_02 yêu cầu feed dùng **cursor pagination "theo common doc 1"**. Common doc không có cursor response (`next_cursor`, `has_next`), và tin nhắn/thông báo cũng cần phân trang ổn định. | Thêm `CursorResponse<T>` (`content`, `next_cursor`, `has_more`) + quy ước tham số `cursor`, `limit`. Chọn loại phân trang cho từng API. |
| 2 | TB | **JSON dùng snake_case** (`page_no`, `access_token`) nhưng class Java camelCase (`pageNo`), không có `@JsonProperty` hay cấu hình `SNAKE_CASE` được nêu. | Ghi cấu hình Jackson `property-naming-strategy: SNAKE_CASE` vào tài liệu để dev không lệch. |
| 3 | TB | Thiếu quy ước **tham số request**: tên (`page_no`/`page_size`/`sort`), mặc định, **giới hạn tối đa `page_size`**, xử lý `page_no < 1`. | Bổ sung bảng tham số và max (vd 100). |
| 4 | Thấp | `message` mặc định `"Success"` (tiếng Anh) nhưng ví dụ 2.1 là "Operation completed successfully"; DD hiển thị tiếng Việt. Chưa nói client hiển thị theo `code` hay `message`. | Chốt: client map theo `code`, `message` chỉ để debug. |
| 5 | Thấp | `PageResponse.from` không hỗ trợ map entity → DTO (cần `page.map(...)`), dễ lộ entity ra response. | Ghi hướng dẫn luôn map sang DTO. |
| 6 | Thấp | Chưa nói về header/envelope cho request id, rate-limit (`Retry-After` với `429`/`423`). | Thêm `Retry-After` cho `AUTH_002/006`. |

## 4. Câu hỏi cần xác nhận
| # | Câu hỏi | Hỏi ai |
| :-: | :--- | :--- |
| Q1 | API nào dùng offset, API nào dùng cursor (feed, messages, notifications, search)? | Tech Lead |
| Q2 | Client hiển thị lỗi theo `code` hay `message`? | FE / BA |

## 5. Action items
| # | Việc | Owner | Hạn |
| :-: | :--- | :--- | :--- |
| A1 | Bổ sung `CursorResponse` và quy ước tham số | Tech Lead | _(điền)_ |
| A2 | Ghi cấu hình snake_case và `max page_size` | Dev | _(điền)_ |
