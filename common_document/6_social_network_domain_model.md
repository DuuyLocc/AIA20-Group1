# COMMON MODULE: SOCIAL NETWORK DOMAIN MODEL AND SAMPLE DATA

| Document Info | Details |
| --- | --- |
| **Module** | `com.project.social.domain` |
| **Purpose** | Chia sẻ entity, trạng thái và dữ liệu tổng hợp cho workshop chatbot |
| **Status** | Workshop sample - cần BA/PM xác nhận |

> Tất cả tên, email và nội dung bên dưới là dữ liệu giả lập. Đây là ví dụ cho
> workshop, không phải dữ liệu người dùng hoặc quyết định production.

## 1. Entity dùng chung

### User

| Field | Type | Ghi chú |
| --- | --- | --- |
| `user_id` | UUID | Khóa định danh |
| `email_normalized` | string | Dùng cho xác thực; không trả về trong kết quả tìm kiếm |
| `display_name` | string | Tên hiển thị |
| `status` | enum | `PENDING_VERIFICATION`, `ACTIVE`, `INACTIVE`, `BANNED` |
| `profile_visibility` | enum | `PUBLIC`, `FRIENDS`, `PRIVATE` |
| `email_verified_at` | datetime/null | Có giá trị sau xác minh |
| `created_at` | datetime | UTC |

Thông tin mật khẩu chỉ lưu dưới dạng hash theo `common_document/3_security_jwt_session_management.md`.
Token xác minh/reset chỉ lưu hash, không lưu token gốc hoặc ghi token vào log.

### Friendship / Follow / Block

- Friendship dùng một quan hệ giữa hai `user_id`; trạng thái lời mời dùng các giá trị trong `SOCIAL_01`.
- Follow là quan hệ có hướng `follower_id -> followed_id`.
- Block là quan hệ có hướng `blocker_id -> blocked_id`; các quy tắc cấm tương tác được áp dụng hai chiều như `SOCIAL_01`.
- Các quan hệ không được trỏ tới chính cùng một người dùng.

### Post / Comment / Reaction

- `Post` thuộc một `author_id`, có `visibility`, `status`, `created_at`, `updated_at`.
- `Comment` thuộc một `post_id` và `author_id`.
- `Reaction` liên kết `user_id` với `post_id`; mỗi cặp chỉ có một reaction hiện hành.
- Quyền đọc/sửa áp dụng theo `SOCIAL_02` và quan hệ người dùng trong `SOCIAL_01`.

### Conversation / Message / Notification / Report

- `Conversation` có danh sách thành viên; chỉ thành viên mới truy cập.
- `Message` có `conversation_id`, `sender_id`, `created_at`, trạng thái đọc.
- `Notification` có một `recipient_id`; người nhận mới được đọc.
- `Report` có người gửi, loại đối tượng, lý do và trạng thái moderation; chỉ Moderator được xử lý.
- Chi tiết nghiệp vụ nằm trong `SOCIAL_03` và `SOCIAL_04`.

## 2. Quy tắc liên kết dữ liệu

1. Tài khoản ở `PENDING_VERIFICATION` chưa được cấp quyền thành viên; xem `AUTH_03`.
2. `user_id` của mọi nội dung phải tồn tại và tham chiếu đúng chủ sở hữu.
3. Nội dung `DELETED` không xuất hiện trong feed hoặc tìm kiếm công khai.
4. Quan hệ block được kiểm tra trước khi đọc nội dung giới hạn, gửi lời mời hoặc nhắn tin.
5. Trạng thái privacy của profile không tự thay đổi visibility của từng post.
6. Error response, validation và audit theo các common module 1, 2, 3, 4 và 5.

## 3. Bộ dữ liệu tổng hợp mẫu

```json
{
  "users": [
    {
      "user_id": "00000000-0000-4000-8000-000000000101",
      "email_normalized": "an@example.invalid",
      "display_name": "An Nguyen",
      "status": "ACTIVE",
      "profile_visibility": "FRIENDS"
    },
    {
      "user_id": "00000000-0000-4000-8000-000000000102",
      "email_normalized": "binh@example.invalid",
      "display_name": "Binh Tran",
      "status": "ACTIVE",
      "profile_visibility": "PUBLIC"
    },
    {
      "user_id": "00000000-0000-4000-8000-000000000103",
      "email_normalized": "chi@example.invalid",
      "display_name": "Chi Le",
      "status": "PENDING_VERIFICATION",
      "profile_visibility": "PRIVATE"
    }
  ],
  "friendships": [
    {
      "request_id": "00000000-0000-4000-8000-000000000201",
      "requester_id": "00000000-0000-4000-8000-000000000101",
      "recipient_id": "00000000-0000-4000-8000-000000000102",
      "status": "ACCEPTED"
    }
  ],
  "posts": [
    {
      "post_id": "00000000-0000-4000-8000-000000000301",
      "author_id": "00000000-0000-4000-8000-000000000101",
      "text": "Bài viết mẫu chỉ dành cho bạn bè.",
      "visibility": "FRIENDS",
      "status": "ACTIVE"
    }
  ]
}
```

Email dùng miền `.invalid` dành cho ví dụ; không gửi email hoặc gọi dịch vụ thật từ bộ dữ liệu này.

## 4. Sample cases

| Case | Dữ liệu/điều kiện | Kết quả mong đợi theo đặc tả mẫu |
| --- | --- | --- |
| `SAMPLE-01` | An và Binh là bạn bè; An đăng post `FRIENDS` | Binh xem được post |
| `SAMPLE-02` | Chi đang `PENDING_VERIFICATION` yêu cầu đăng post | Từ chối vì chưa là Member đã xác minh |
| `SAMPLE-03` | User không phải bạn bè đọc post `FRIENDS` của An | Không trả nội dung post |
| `SAMPLE-04` | An block Binh rồi Binh gửi friend request | Từ chối; không tạo quan hệ `PENDING` |
| `SAMPLE-05` | Thành viên không thuộc conversation đọc messages | Từ chối truy cập |
| `SAMPLE-06` | Member gửi report cho post | Tạo report `OPEN`; không tự ẩn post |

## References

- [Product overview](../input_document/social_network_overview.md)
- [Authentication: login](../input_document/design_auth_01.md)
- [Authentication: registration](../input_document/design_auth_03.md)
- [Profile and social graph](../input_document/design_profile_social_graph.md)
- [Social feed](../input_document/design_social_feed.md)
- [Messaging and notifications](../input_document/design_messaging_notifications.md)
- [Search, groups and safety](../input_document/design_search_groups_safety.md)
- [Security and sessions](./3_security_jwt_session_management.md)
