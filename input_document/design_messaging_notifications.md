# DETAIL DESIGN: TIN NHẮN VÀ THÔNG BÁO

| Thông tin tài liệu | Chi tiết |
| :--- | :--- |
| **Mã chức năng** | `SOCIAL_03` |
| **Đối tượng** | Member |
| **Trạng thái** | Workshop sample - cần BA/PM xác nhận |

## 1. Tin nhắn trực tiếp

- Member có thể bắt đầu hội thoại trực tiếp với bạn bè; không cho phép gửi tin nhắn nếu một bên chặn bên còn lại.
- Mỗi tin nhắn thuộc một hội thoại và có `sender_id`, `message_id`, `created_at`.
- Text tối đa 4.000 ký tự; tin nhắn phải có text hoặc media đã upload.
- Gửi thành công tạo trạng thái `SENT`; người nhận mở hội thoại thì đánh dấu các tin nhắn đến là `READ`.
- Chỉ thành viên hội thoại được đọc/gửi tin nhắn.
- Xóa hội thoại khỏi danh sách của một người không xóa nội dung khỏi lịch sử của người còn lại.
- Bản mẫu chưa hỗ trợ nhóm chat, mã hóa đầu-cuối, thu hồi tin đã gửi hoặc chỉnh sửa tin nhắn.

## 2. Thông báo

Các sự kiện mẫu phát thông báo trong ứng dụng:

- Có lời mời kết bạn mới hoặc lời mời được chấp nhận.
- Có người reaction hoặc bình luận vào bài viết của người dùng.
- Có tin nhắn chưa đọc.

Quy tắc:

- Người nhận chỉ đọc được thông báo của chính họ.
- Thông báo lưu `notification_id`, `recipient_id`, `type`, `actor_id` (nếu có),
  `resource_id`, `created_at`, `read_at`.
- Có thể đánh dấu một thông báo đã đọc hoặc đánh dấu tất cả là đã đọc.
- Hủy liên kết tới tài nguyên đã xóa không được tiết lộ tài nguyên cho người không có quyền.
- Gửi notification push/email ngoài app chưa thuộc phạm vi mẫu.

## 3. API mẫu

| Method | Endpoint | Mục đích |
| --- | --- | --- |
| `GET` | `/api/v1/me/conversations` | Danh sách hội thoại của user |
| `GET` | `/api/v1/conversations/{conversationId}/messages` | Đọc tin nhắn có phân trang |
| `POST` | `/api/v1/conversations/{conversationId}/messages` | Gửi tin |
| `GET` | `/api/v1/me/notifications` | Danh sách thông báo |
| `PATCH` | `/api/v1/me/notifications/{notificationId}` | Đánh dấu đã đọc |
| `POST` | `/api/v1/me/notifications/read-all` | Đánh dấu tất cả đã đọc |

## 4. Điểm cần xác nhận

- Tin nhắn có hỗ trợ file, ảnh/video hoặc chỉ text trong MVP?
- Có cho phép nhắn tin trước khi hai bên kết bạn không?
- Thời hạn lưu tin nhắn/thông báo và hành vi xóa tài khoản chưa được đặc tả.

## References

- [Product overview](./social_network_overview.md)
- [Profile, social graph and privacy](./design_profile_social_graph.md)
- [Shared domain model](../common_document/6_social_network_domain_model.md)
- [API response and pagination](../common_document/1_standard_api_response_pagination.md)
- [Security and sessions](../common_document/3_security_jwt_session_management.md)
