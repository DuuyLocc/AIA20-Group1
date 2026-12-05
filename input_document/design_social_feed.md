# DETAIL DESIGN: BÀI VIẾT VÀ BẢNG TIN

| Thông tin tài liệu | Chi tiết |
| :--- | :--- |
| **Mã chức năng** | `SOCIAL_02` |
| **Đối tượng** | Member |
| **Trạng thái** | Workshop sample - cần BA/PM xác nhận |

## 1. Mục tiêu

Member tạo bài viết, xem bảng tin, bình luận và reaction. Nội dung và hành động
phải tuân thủ quyền sở hữu, privacy, block và trạng thái moderation.

## 2. Tạo và quản lý bài viết

| Field | Quy tắc mẫu |
| --- | --- |
| `text` | Bắt buộc có text hoặc media; text tối đa 5.000 ký tự |
| `visibility` | `PUBLIC`, `FRIENDS`, `ONLY_ME`; mặc định `FRIENDS` |
| `media_ids` | Tối đa 4 media đã upload; media phải thuộc người tạo |
| `status` | `ACTIVE`, `HIDDEN`, `DELETED` |

- Chỉ chủ sở hữu được sửa/xóa bài của mình.
- Xóa là soft delete; bài `DELETED` không xuất hiện trong feed và không thể tương tác.
- Bài bị `HIDDEN` bởi moderation không hiển thị công khai cho tới khi được xử lý.
- Chủ sở hữu có thể đổi visibility; hệ thống áp dụng ngay với các request đọc tiếp theo.

## 3. Bảng tin

- Feed chỉ chứa bài `ACTIVE` mà người xem được phép đọc.
- `PUBLIC`: mọi người dùng đã đăng nhập có thể xem.
- `FRIENDS`: chủ bài và bạn bè có quan hệ `ACCEPTED` xem được.
- `ONLY_ME`: chỉ chủ bài xem được.
- Bài của tài khoản bị chặn hoặc nội dung bị xóa/ẩn không xuất hiện trong feed.
- Mặc định sắp xếp theo `created_at` giảm dần; khi thời điểm trùng nhau dùng `post_id` giảm dần làm tie-breaker.
- Dùng cursor pagination; response tuân theo `common_document/1_standard_api_response_pagination.md`.

## 4. Bình luận và reaction

- Bình luận thuộc một bài viết; nội dung bắt buộc, tối đa 2.000 ký tự.
- Chủ bình luận có thể sửa/xóa bình luận của mình; chủ bài có thể ẩn bình luận trên bài của họ.
- Reaction mẫu: `LIKE`, `LOVE`, `HAHA`, `SAD`, `ANGRY`.
- Mỗi user có tối đa một reaction hiện hành trên một bài; chọn reaction mới sẽ thay reaction cũ.
- Người không có quyền xem bài không được đọc, bình luận hoặc reaction bài đó.
- Bản mẫu chưa định nghĩa reply lồng nhiều cấp, mention, pin comment hoặc đồng kiểm duyệt.

## 5. API mẫu

| Method | Endpoint | Mục đích |
| --- | --- | --- |
| `POST` | `/api/v1/posts` | Tạo bài |
| `GET` | `/api/v1/feed` | Lấy feed có phân trang |
| `GET` | `/api/v1/posts/{postId}` | Xem bài theo quyền |
| `PATCH` | `/api/v1/posts/{postId}` | Sửa bài của mình |
| `DELETE` | `/api/v1/posts/{postId}` | Xóa mềm bài |
| `POST` | `/api/v1/posts/{postId}/comments` | Bình luận |
| `PUT` | `/api/v1/posts/{postId}/reaction` | Tạo/thay reaction |
| `DELETE` | `/api/v1/posts/{postId}/reaction` | Gỡ reaction |

## 6. Điểm cần xác nhận

- Có cho khách chưa đăng nhập xem bài `PUBLIC` không?
- Feed có ranking/recommendation hay chỉ sắp xếp thời gian trong phiên bản đầu?
- Bài có hỗ trợ draft, scheduled post hoặc giới hạn kích thước text khác nhau theo loại tài khoản không?

## References

- [Product overview](./social_network_overview.md)
- [Profile, social graph and privacy](./design_profile_social_graph.md)
- [Shared domain model](../common_document/6_social_network_domain_model.md)
- [API response and pagination](../common_document/1_standard_api_response_pagination.md)
- [Validation and utilities](../common_document/5_validation_logging_utilities.md)
