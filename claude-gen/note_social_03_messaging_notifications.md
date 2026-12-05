# NOTE PHÂN TÍCH DD: SOCIAL_03 – Tin nhắn & Thông báo

| Mục | Nội dung |
| :--- | :--- |
| **Tài liệu phân tích** | `design_messaging_notifications.md` (Workshop sample) |
| **Ngày phân tích** | 20/11/2026 |
| **Người tham dự** | _(điền)_ |
| **Mức độ sẵn sàng dev** | Thấp – chưa có API tạo hội thoại, nhiều câu hỏi mở nền tảng |

## 1. Tóm tắt
Tin nhắn trực tiếp 1-1 (text ≤4000, có thể kèm media), trạng thái `SENT`/`READ`, xóa hội thoại chỉ một phía. Thông báo trong app cho: lời mời kết bạn, reaction/bình luận, tin nhắn chưa đọc. 6 API mẫu.

## 2. Các điểm đã rõ
- Chỉ thành viên hội thoại mới đọc/gửi; block chặn gửi tin.
- Thông báo chỉ người nhận đọc được; có đánh dấu một/tất cả đã đọc.
- Ngoài phạm vi: nhóm chat, mã hóa đầu-cuối, thu hồi/sửa tin, push/email thông báo.

## 3. Mâu thuẫn / thiếu sót phát hiện

| # | Mức | Vấn đề | Đề xuất |
| :-: | :-: | :--- | :--- |
| 1 | Cao | **Không có API tạo hội thoại**: "Member có thể bắt đầu hội thoại" nhưng chỉ có GET danh sách, GET tin, POST gửi tin vào `conversationId` có sẵn. | Thêm `POST /conversations` (hoặc tự tạo khi gửi tin lần đầu tới `userId`). Đảm bảo idempotent: một cặp user một hội thoại. |
| 2 | Cao | **Đánh dấu `READ` là tác dụng phụ của việc mở hội thoại** nhưng không có API tương ứng; nếu gắn vào `GET messages` thì GET không còn an toàn/idempotent và prefetch sẽ đánh dấu nhầm. | Thêm `POST/PATCH .../read` rõ ràng. |
| 3 | Cao | **Điều kiện nhắn tin**: mô tả "với bạn bè" nhưng câu hỏi mở lại hỏi "nhắn trước khi kết bạn?". Chưa nói gì khi **hủy kết bạn** sau khi đã có hội thoại. | Chốt điều kiện bắt đầu và điều kiện duy trì hội thoại. |
| 4 | TB | Thông báo "có tin nhắn chưa đọc" khác bản chất so với badge unread của hội thoại; nếu mỗi tin một thông báo sẽ ồn. Chưa có quy tắc gom nhóm. | Chốt: dùng unread count ở hội thoại, hay thông báo gom theo hội thoại. |
| 5 | TB | **Thiếu loại thông báo**: follow mới, duyệt/yêu cầu tham gia nhóm, kết quả báo cáo, bình luận bị ẩn, bài bị ẩn bởi moderator. | Rà soát danh sách sự kiện với SOCIAL_01/02/04. |
| 6 | TB | Thiếu API: tạo/hiển thị **số lượng chưa đọc** (badge), xóa hội thoại (đã mô tả hành vi, chưa có endpoint), xóa thông báo. | Bổ sung. |
| 7 | TB | **Cơ chế realtime** (WebSocket/SSE/polling) không đề cập; ảnh hưởng thiết kế kỹ thuật và NFR. | Chốt phương án MVP (polling đủ không?). |
| 8 | TB | Block giữa chừng: lịch sử hội thoại còn hiển thị không; thông báo chưa đọc từ người vừa bị chặn có còn không. | Chốt cùng SOCIAL_01. |
| 9 | Thấp | Câu "Hủy liên kết tới tài nguyên đã xóa không được tiết lộ tài nguyên…" diễn đạt khó hiểu. | Viết lại: thông báo trỏ tới tài nguyên đã xóa/mất quyền thì hiển thị trạng thái "không còn khả dụng", không lộ nội dung. |
| 10 | Thấp | Tin nhắn không có giới hạn tần suất; không báo cáo tin nhắn được (xem note SOCIAL_04). | Thêm rate limit; cân nhắc báo cáo DM. |

## 4. Câu hỏi cần xác nhận
| # | Câu hỏi | Hỏi ai |
| :-: | :--- | :--- |
| Q1 | MVP có hỗ trợ media/file trong tin nhắn? (đã có trong DD) | PM |
| Q2 | Có nhắn trước khi kết bạn? (đã có trong DD) | PM |
| Q3 | Hội thoại còn tiếp tục khi hủy kết bạn? | PM / BA |
| Q4 | Cơ chế realtime của MVP? | Tech Lead |
| Q5 | Thời hạn lưu và xử lý khi xóa tài khoản (đã có trong DD) | PM / Legal |

## 5. Action items
| # | Việc | Owner | Hạn |
| :-: | :--- | :--- | :--- |
| A1 | Thiết kế API tạo hội thoại và API đánh dấu đã đọc | BA + Dev | _(điền)_ |
| A2 | Lập danh sách đầy đủ sự kiện thông báo | BA | _(điền)_ |
| A3 | Chốt unread badge: thông báo hay đếm hội thoại | PM | _(điền)_ |

## 6. Gợi ý test case bổ sung
- Gửi tin có cả text rỗng và không media → từ chối; text đúng 4000 ký tự → thành công, 4001 → lỗi.
- Người ngoài hội thoại gọi `GET messages` → không có quyền (không lộ sự tồn tại).
- A xóa hội thoại khỏi danh sách; B gửi tin mới → cuộc hội thoại của A hiện lại hay không (cần chốt).
- Đánh dấu tất cả đã đọc không ảnh hưởng thông báo của người khác.
