# NOTE PHÂN TÍCH DD: SOCIAL_04 – Tìm kiếm, Nhóm, An toàn nội dung

| Mục | Nội dung |
| :--- | :--- |
| **Tài liệu phân tích** | `design_search_groups_safety.md` (Workshop sample) |
| **Ngày phân tích** | 20/11/2026 |
| **Người tham dự** | _(điền)_ |
| **Mức độ sẵn sàng dev** | Thấp – nhóm và moderation thiếu nhiều API và trạng thái |

## 1. Tóm tắt
Tìm tài khoản theo tên hiển thị; nhóm `PUBLIC/PRIVATE` có Owner/Moderator và yêu cầu tham gia; báo cáo bài viết/bình luận/tài khoản với 4 lý do và 4 trạng thái xử lý. 6 API mẫu.

## 2. Các điểm đã rõ
- Tìm kiếm tuân theo visibility + block, không trả email/số điện thoại/dữ liệu đăng nhập.
- Nhóm: tên 3–80, mô tả ≤1000; Owner thêm/xóa Moderator, đóng nhóm; nhóm private cần duyệt tham gia.
- Báo cáo không tự xóa/ẩn nội dung; chỉ Moderator đổi trạng thái; quyền kiểm tra ở server.

## 3. Mâu thuẫn / thiếu sót phát hiện

| # | Mức | Vấn đề | Đề xuất |
| :-: | :-: | :--- | :--- |
| 1 | Cao | **Trùng thuật ngữ "Moderator"**: nhóm (do Owner bổ nhiệm) và hệ thống (xử lý báo cáo). Không rõ Moderator nhóm có xử lý báo cáo trong nhóm không. | Tách `GROUP_MODERATOR` và `PLATFORM_MODERATOR`; nêu rõ phạm vi quyền của từng loại. |
| 2 | Cao | **Báo cáo xử lý xong thì sao?** `ACTIONED` không gắn với hành động cụ thể (ẩn bài, khóa tài khoản, cảnh cáo). SOCIAL_02 có `HIDDEN` nhưng không có API tạo. Không có API **danh sách hàng đợi báo cáo** cho moderator. | Định nghĩa các hành động chế tài + API; thêm `GET /moderation/reports`; ghi audit log. |
| 3 | Cao | **Không thể báo cáo tin nhắn và nhóm** (target chỉ gồm bài viết, bình luận, tài khoản) trong khi quấy rối (`HARASSMENT`) thường xảy ra ở DM. | Mở rộng `target_type` hoặc ghi rõ ngoài phạm vi. |
| 4 | TB | **Nhóm `PUBLIC` tham gia thế nào**: "cần hành động riêng" nhưng chỉ có API `join-requests` (cho duyệt). Public tự duyệt hay vẫn chờ? | Chốt: public join tức thì (`POST /members`) hay qua request. |
| 5 | TB | Thiếu API/quy tắc nhóm: xem/sửa nhóm, rời nhóm, xóa thành viên, bổ nhiệm/gỡ Moderator (mô tả có nhưng chưa có endpoint), chuyển quyền Owner khi Owner rời, đăng bài trong nhóm, đóng nhóm xử lý bài cũ. | Bổ sung hoặc ghi chưa có. |
| 6 | TB | Cụm "thành viên bị chặn không được tương tác với người chặn" trong nhóm chung chưa rõ: ẩn bài? chặn bình luận? có thể vẫn cùng nhóm? | Chốt cùng SOCIAL_01 (ma trận block). |
| 7 | TB | **Tìm kiếm tiếng Việt**: có phân biệt dấu không ("Nguyen" tìm ra "Nguyễn"?), độ dài tối thiểu, phân trang, xếp hạng, giới hạn tần suất. | Bổ sung quy tắc tìm kiếm (không dấu, không phân biệt hoa/thường). |
| 8 | TB | Báo cáo: trùng báo cáo của cùng người trên cùng đối tượng, báo cáo chính mình, quy tắc chuyển trạng thái hợp lệ (ví dụ `REJECTED` → `OPEN`?), có thông báo kết quả cho người báo cáo không. | Bổ sung state machine và quy tắc. |
| 9 | Thấp | Câu "người gửi báo cáo không xem được danh tính người báo cáo khác" khó hiểu; thường là **đối tượng bị báo cáo không thấy danh tính người báo cáo**. | Làm rõ ý và đối tượng áp dụng. |
| 10 | Thấp | Tên nhóm có duy nhất không; nhóm private có hiện tên trong tìm kiếm (câu hỏi mở). | Giữ trong danh sách xác nhận. |

## 4. Câu hỏi cần xác nhận
| # | Câu hỏi | Hỏi ai |
| :-: | :--- | :--- |
| Q1 | Moderator nhóm có quyền xử lý báo cáo trong nhóm? | PM / BA |
| Q2 | Các hành động chế tài moderator và SLA xử lý? (SLA đã có trong DD) | PM |
| Q3 | Nhóm public tham gia tự động hay chờ duyệt? | PM |
| Q4 | Có báo cáo được tin nhắn và nhóm? | PM / Legal |
| Q5 | Tìm kiếm có hỗ trợ không dấu? | BA |

## 5. Action items
| # | Việc | Owner | Hạn |
| :-: | :--- | :--- | :--- |
| A1 | Vẽ state machine báo cáo + bảng hành động chế tài | BA | _(điền)_ |
| A2 | Bổ sung API nhóm và API hàng đợi moderation | BA + Dev | _(điền)_ |
| A3 | Đặc tả quy tắc tìm kiếm tiếng Việt | BA | _(điền)_ |

## 6. Gợi ý test case bổ sung
- Tìm theo tên: người chặn mình, người chặn họ, hồ sơ `PRIVATE` → hành vi đúng quy tắc, không lộ email/SĐT trong response.
- Member thường gọi `PATCH /moderation/reports/{id}` kèm role giả trong body/header → bị từ chối (kiểm tra ở server).
- Hai yêu cầu tham gia nhóm private cùng lúc cho một user → chỉ một `PENDING`.
- Báo cáo cùng một bài hai lần bởi cùng một người.
