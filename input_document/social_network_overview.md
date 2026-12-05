# SOCIAL_00 - Social Network Product Overview

| Thông tin tài liệu | Chi tiết |
| :--- | :--- |
| **Tên sản phẩm** | Social Network |
| **Mã tài liệu** | `SOCIAL_00` |
| **Trạng thái** | Workshop sample - cần BA/PM xác nhận |
| **Mục tiêu** | Tạo mạng xã hội web/mobile để người dùng kết nối và chia sẻ nội dung |

> Đây là đặc tả mẫu tổng hợp để thử nghiệm ScanDocAgent, không phải chính sách
> đã được phê duyệt. Các giới hạn và hành vi chưa có trong tài liệu phải được
> hỏi lại, không được xem là yêu cầu production.

## 1. Phạm vi sản phẩm

Người dùng có thể tạo tài khoản, xác minh email, đăng nhập, quản lý hồ sơ, kết
nối bạn bè, đăng bài, tương tác với bài viết, nhắn tin và nhận thông báo. Các
quy tắc xác thực chi tiết nằm trong `AUTH_01`, `AUTH_02` và `AUTH_03`.

| Mã | Phân hệ | Đặc tả |
| --- | --- | --- |
| `AUTH_01` | Đăng nhập | [Login](./design_auth_01.md) |
| `AUTH_02` | Quên mật khẩu | [Forgot Password](./design_auth_02.md) |
| `AUTH_03` | Đăng ký | [Register](./design_auth_03.md) |
| `SOCIAL_01` | Hồ sơ, kết nối, quyền riêng tư | [Profile & Social Graph](./design_profile_social_graph.md) |
| `SOCIAL_02` | Bài viết, bảng tin, bình luận, reaction | [Social Feed](./design_social_feed.md) |
| `SOCIAL_03` | Tin nhắn và thông báo | [Messaging & Notifications](./design_messaging_notifications.md) |
| `SOCIAL_04` | Tìm kiếm, nhóm và báo cáo | [Search, Groups & Safety](./design_search_groups_safety.md) |
| `SOCIAL_COMMON_01` | Mô hình dữ liệu mẫu | [Shared Domain & Sample Data](../common_document/6_social_network_domain_model.md) |

## 2. Personas

- **Visitor:** chưa đăng nhập; có thể đăng ký, đăng nhập hoặc yêu cầu đặt lại mật khẩu.
- **Member:** người dùng đã xác minh email; có thể quản lý hồ sơ và dùng các tính năng theo quyền riêng tư.
- **Moderator:** xử lý báo cáo nội dung theo quy trình được đặc tả riêng; quyền moderator không được giả định cho Member.

## 3. Nguyên tắc chung

1. Tài khoản mới chỉ được sử dụng tính năng thành viên sau khi xác minh email theo `AUTH_03`.
2. Tài nguyên riêng tư phải được kiểm tra quyền ở server; ẩn nút trên UI không thay thế kiểm tra quyền.
3. Người dùng bị chặn không thể xem hồ sơ riêng tư, gửi lời mời kết nối hoặc nhắn tin cho người chặn.
4. Nội dung do người dùng tạo được truy vết về chủ sở hữu; chỉ chủ sở hữu hoặc vai trò được cấp quyền mới được chỉnh sửa/xóa.
5. Phân trang dùng quy ước response chung tại `common_document/1_standard_api_response_pagination.md`.
6. Validation và lỗi dùng các quy ước tại `common_document/2_global_exception_handling_error_codes.md` và `common_document/5_validation_logging_utilities.md`.

## 4. Ngoài phạm vi bản mẫu

Thanh toán/quảng cáo, livestream, gọi thoại/video, recommendation model, xác minh danh tính bằng giấy tờ, và quy trình khiếu nại nội dung chưa được mô tả. Agent phải nêu đây là thông tin chưa có thay vì tự tạo yêu cầu.
