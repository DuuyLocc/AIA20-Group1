# DETAIL DESIGN: HỒ SƠ, KẾT NỐI VÀ QUYỀN RIÊNG TƯ

| Thông tin tài liệu | Chi tiết |
| :--- | :--- |
| **Mã chức năng** | `SOCIAL_01` |
| **Đối tượng** | Member |
| **Trạng thái** | Workshop sample - cần BA/PM xác nhận |

## 1. Mục tiêu

Cho phép Member quản lý hồ sơ cá nhân, gửi/chấp nhận lời mời kết bạn, theo dõi
người dùng khác và kiểm soát khả năng hiển thị hồ sơ.

## 2. Hồ sơ người dùng

| Field | Bắt buộc | Quy tắc mẫu |
| --- | --- | --- |
| `display_name` | Có | 1-80 ký tự sau khi trim |
| `bio` | Không | Tối đa 500 ký tự |
| `avatar_url` | Không | URL media do hệ thống quản lý; không nhận URL tùy ý để tải server-side |
| `profile_visibility` | Có | `PUBLIC`, `FRIENDS`, `PRIVATE`; mặc định `FRIENDS` |

- Chỉ chủ hồ sơ được cập nhật `display_name`, `bio`, `avatar_url` và quyền riêng tư.
- Member xem được hồ sơ `PUBLIC`; hồ sơ `FRIENDS` chỉ hiển thị đầy đủ cho chủ hồ sơ và bạn bè đã chấp nhận; hồ sơ `PRIVATE` chỉ hiển thị đầy đủ cho chủ hồ sơ.
- Người bị chặn không được xem hồ sơ của người chặn, kể cả khi hồ sơ đặt `PUBLIC`.
- Quyền đọc hồ sơ không cấp quyền đọc bài viết; bài viết áp dụng visibility riêng theo `SOCIAL_02`.

## 3. Kết nối bạn bè

Trạng thái lời mời: `PENDING`, `ACCEPTED`, `DECLINED`, `CANCELLED`.

1. Member A gửi lời mời đến Member B.
2. B có thể chấp nhận hoặc từ chối lời mời đang `PENDING`.
3. A có thể hủy lời mời đang `PENDING`.
4. Khi chấp nhận, tạo quan hệ bạn bè hai chiều.

Quy tắc:

- Không gửi lời mời cho chính mình.
- Mỗi cặp người dùng chỉ có tối đa một lời mời đang `PENDING`.
- Người dùng đã là bạn bè không thể gửi thêm lời mời.
- Hai bên bị chặn lẫn nhau không thể gửi hoặc chấp nhận lời mời.
- Từ chối lời mời không tự động chặn người gửi.

## 4. Theo dõi

- Member có thể follow/unfollow một tài khoản không bị chặn.
- Follow không đồng nghĩa với quan hệ bạn bè và không tự cấp quyền xem hồ sơ/bài viết giới hạn `FRIENDS`.
- Một cặp người dùng chỉ có một quan hệ follow theo một chiều.
- Không thể tự follow chính mình.

## 5. Chặn người dùng

- Chặn có hiệu lực ngay; ngăn follow, lời mời bạn bè, tin nhắn trực tiếp và xem nội dung giới hạn từ hai phía.
- Khi chặn, lời mời `PENDING` giữa hai bên bị hủy; quan hệ bạn bè/follow hiện tại bị gỡ.
- Người bị chặn không được thông báo ai đã chặn họ.
- Bỏ chặn không tự khôi phục quan hệ cũ.

## 6. API mẫu

| Method | Endpoint | Mục đích |
| --- | --- | --- |
| `GET` | `/api/v1/users/{userId}/profile` | Xem hồ sơ theo quyền riêng tư |
| `PATCH` | `/api/v1/me/profile` | Cập nhật hồ sơ hiện tại |
| `POST` | `/api/v1/users/{userId}/friend-requests` | Gửi lời mời |
| `PATCH` | `/api/v1/me/friend-requests/{requestId}` | Chấp nhận/từ chối |
| `POST` | `/api/v1/users/{userId}/follow` | Follow |
| `DELETE` | `/api/v1/users/{userId}/follow` | Unfollow |
| `POST` | `/api/v1/users/{userId}/blocks` | Chặn |
| `DELETE` | `/api/v1/users/{userId}/blocks` | Bỏ chặn |

Các response dùng `ApiResponse` và phân trang theo common document tương ứng.

## 7. Điểm cần xác nhận

- Bỏ chặn có cần thời gian chờ trước khi gửi lại lời mời không?
- Hồ sơ `PRIVATE` có cho phép xem tên hiển thị/ảnh đại diện trong kết quả tìm kiếm không?
- Có giới hạn số bạn bè/follow hay không?

## References

- [Product overview](./social_network_overview.md)
- [Shared domain model](../common_document/6_social_network_domain_model.md)
- [API response and pagination](../common_document/1_standard_api_response_pagination.md)
- [Security and sessions](../common_document/3_security_jwt_session_management.md)
- [Validation and utilities](../common_document/5_validation_logging_utilities.md)
