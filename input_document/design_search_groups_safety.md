# DETAIL DESIGN: TÌM KIẾM, NHÓM VÀ AN TOÀN NỘI DUNG

| Thông tin tài liệu | Chi tiết |
| :--- | :--- |
| **Mã chức năng** | `SOCIAL_04` |
| **Đối tượng** | Member, Moderator |
| **Trạng thái** | Workshop sample - cần BA/PM xác nhận |

## 1. Tìm kiếm

- Member có thể tìm tài khoản theo tên hiển thị; kết quả phải tuân theo visibility và quan hệ block.
- Tìm kiếm không được trả email, số điện thoại hoặc dữ liệu đăng nhập.
- Bản mẫu chỉ quy định tìm kiếm tài khoản; tìm bài viết/hashtag chưa được xác nhận.

## 2. Nhóm cộng đồng (sample scope)

- Member có thể tạo nhóm với tên 3-80 ký tự, mô tả tối đa 1.000 ký tự và visibility `PUBLIC` hoặc `PRIVATE`.
- Người tạo là `OWNER`; Owner có thể thêm/xóa Moderator và đóng nhóm.
- Nhóm `PUBLIC` cho phép Member xem thông tin và bài viết của nhóm; tham gia nhóm vẫn cần hành động riêng.
- Nhóm `PRIVATE` chỉ cho thành viên xem nội dung; yêu cầu tham gia ở trạng thái `PENDING` cần được Owner/Moderator chấp nhận.
- Bài viết trong nhóm tuân thủ quyền của nhóm; thành viên bị chặn không được tương tác với người chặn.
- Nhóm không hỗ trợ thanh toán, sự kiện hoặc livestream trong bản mẫu.

## 3. Báo cáo nội dung

- Member có thể báo cáo một bài viết, bình luận hoặc tài khoản với `reason` thuộc `SPAM`, `HARASSMENT`, `VIOLENCE`, `OTHER`.
- Mỗi báo cáo có `report_id`, `reporter_id`, `target_type`, `target_id`, `reason`, `description` tùy chọn, `created_at` và `status`.
- Trạng thái xử lý: `OPEN`, `UNDER_REVIEW`, `ACTIONED`, `REJECTED`.
- Người gửi báo cáo không xem được danh tính người báo cáo khác hoặc ghi chú nội bộ của Moderator.
- Chỉ Moderator có quyền cập nhật trạng thái và ghi kết quả xử lý.
- Việc gửi báo cáo không tự động xóa/ẩn nội dung.

## 4. Quyền và an toàn

- Quyền Moderator phải được kiểm tra ở server; không dựa vào role gửi từ client.
- Mọi request đọc/sửa tài nguyên phải kiểm tra quyền riêng tư và block.
- Không log mật khẩu, JWT, token xác minh, nội dung riêng tư hoặc thông tin bí mật.
- Dữ liệu mock trong tài liệu domain là dữ liệu tổng hợp, không đại diện người dùng thật.

## 5. API mẫu

| Method | Endpoint | Mục đích |
| --- | --- | --- |
| `GET` | `/api/v1/search/users?q={query}` | Tìm tài khoản |
| `POST` | `/api/v1/groups` | Tạo nhóm |
| `POST` | `/api/v1/groups/{groupId}/join-requests` | Yêu cầu tham gia |
| `PATCH` | `/api/v1/groups/{groupId}/join-requests/{requestId}` | Duyệt/từ chối |
| `POST` | `/api/v1/reports` | Gửi báo cáo |
| `PATCH` | `/api/v1/moderation/reports/{reportId}` | Moderator xử lý |

## 6. Điểm cần xác nhận

- Bộ lọc tìm kiếm cần bao gồm email hay số điện thoại không? Bản mẫu mặc định không trả các trường này.
- Nhóm private có hiển thị tên nhóm trong tìm kiếm không?
- SLA xử lý báo cáo, mức chế tài, quy trình khiếu nại và kháng nghị chưa được đặc tả.

## References

- [Product overview](./social_network_overview.md)
- [Profile, social graph and privacy](./design_profile_social_graph.md)
- [Social feed](./design_social_feed.md)
- [Shared domain model](../common_document/6_social_network_domain_model.md)
- [Global exceptions and error codes](../common_document/2_global_exception_handling_error_codes.md)
- [Security and sessions](../common_document/3_security_jwt_session_management.md)
