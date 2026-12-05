# NOTE PHÂN TÍCH: COMMON 6 – Social Network Domain Model & Sample Data (SOCIAL_COMMON_01)

| Mục | Nội dung |
| :--- | :--- |
| **Tài liệu phân tích** | `6_social_network_domain_model.md` (Workshop sample) |
| **Ngày phân tích** | 20/11/2026 |
| **Người tham dự** | _(điền)_ |

## 1. Tóm tắt
Mô tả entity dùng chung (User, Friendship/Follow/Block, Post/Comment/Reaction, Conversation/Message/Notification/Report), 6 quy tắc liên kết dữ liệu, dữ liệu mẫu (3 user, 1 friendship, 1 post) và 6 sample case.

## 2. Các điểm đã rõ
- `User.status`: `PENDING_VERIFICATION | ACTIVE | INACTIVE | BANNED` (**giải quyết** mâu thuẫn enum `Inactive/Banned` ở AUTH_01: chuẩn là chữ in hoa).
- Block lưu **có hướng** nhưng quy tắc cấm tương tác áp dụng **hai chiều** (nghiêng về kết luận cho vấn đề block ở SOCIAL_01).
- Quyền riêng tư hồ sơ **không** đổi visibility từng bài (khớp SOCIAL_02).
- Mật khẩu/token chỉ lưu hash; `email_normalized` không trả trong tìm kiếm.
- Tài liệu số 4 (BaseEntity) **có tồn tại**, nay đã được cung cấp.

## 3. Mâu thuẫn / thiếu sót phát hiện

| # | Mức | Vấn đề | Đề xuất |
| :-: | :-: | :--- | :--- |
| 1 | Cao | **Thiếu nhiều entity** mà các DD và common doc cần: `Group`, `GroupMember`, `JoinRequest`, `Media`, `Role`/Platform Moderator, `Device` (`X-Device-Id`), `VerificationToken`/`ResetToken` (hash), `TermsAcceptance` (phiên bản + thời điểm), `Session`/`RefreshToken`, `AuditLog`. | Bổ sung vào mô hình, hoặc ghi rõ ngoài phạm vi. |
| 2 | Cao | **`User` thiếu `bio`, `avatar_url`**; `display_name` bắt buộc nhưng không có luồng thu thập ở AUTH_03 (vẫn là vấn đề X1). `email_verified_at` và `status` trùng thông tin (`PENDING` ⇔ null) cần ràng buộc nhất quán. | Thêm field; nêu invariant giữa `status` và `email_verified_at`. |
| 3 | Cao | **Kiểu ID**: `user_id` UUID nhưng `BaseEntity.id` là `Long` (xem note Common 4). | Thống nhất. |
| 4 | TB | **Friendship mơ hồ**: "một quan hệ giữa hai `user_id`" nhưng dữ liệu mẫu dùng `requester_id/recipient_id` + `status`. Gộp lời mời và quan hệ bạn bè trong một bảng; cặp (A,B) và (B,A) phải là cùng một cặp (unique theo cặp không thứ tự). | Chọn: bảng `friend_request` + bảng `friendship` (cặp chuẩn hóa `min_id, max_id`). |
| 5 | TB | Mô hình `Post` chưa có `text`, `media_ids`, `group_id`; `Comment` chưa có `status` (ẩn), nội dung; `Reaction` chỉ trên post; `Message` thiếu nội dung/media; `Notification` thiếu `type`, `actor_id`, `resource_id`, `read_at` đã nêu ở SOCIAL_03. | Đồng bộ field với từng DD. |
| 6 | TB | **`SAMPLE-02` không thử nghiệm được như viết**: Chi ở `PENDING_VERIFICATION` không thể đăng nhập (AUTH_03 BR-04), nên không có token để "yêu cầu đăng post"; kết quả thực tế là `401`/`AUTH_007` ở bước đăng nhập, không phải từ chối nghiệp vụ ở API post. | Sửa kỳ vọng (đăng nhập bị `AUTH_007`) hoặc mô tả token giả lập để test quyền. |
| 7 | TB | **`SAMPLE-04`** "Từ chối" nhưng chưa có mã lỗi tương ứng (xem note Common 2 #2). Dữ liệu mẫu không có block, follow, nhóm, tin nhắn, moderator → các sample case 05/06 thiếu dữ liệu nền. | Thêm dữ liệu mẫu và mã lỗi mong đợi cho mỗi case. |
| 8 | Thấp | Quy tắc 3 chỉ nêu "DELETED" nhưng `HIDDEN` cũng không được hiển thị (SOCIAL_02). | Bổ sung `HIDDEN`. |
| 9 | Thấp | Phần References không liên kết `design_auth_02.md` và dùng đường dẫn `../input_document/` trong khi các DD dùng `../common_document/`. | Thống nhất đường dẫn, thêm AUTH_02. |
| 10 | Thấp | Chưa có sơ đồ ERD, index, ràng buộc duy nhất; chưa nêu quy tắc "không trỏ tới chính mình" ở mức CHECK constraint. | Thêm ERD + danh sách unique/check. |

## 4. Câu hỏi cần xác nhận
| # | Câu hỏi | Hỏi ai |
| :-: | :--- | :--- |
| Q1 | Block hai chiều chính thức? Response bị chặn trả `404` hay `403`? | BA / Security |
| Q2 | Mô hình lời mời/bạn bè tách bảng hay một bảng? | Tech Lead |
| Q3 | Các entity thiếu (nhóm, media, role, token, device, terms) do ai bổ sung? | BA |

## 5. Action items
| # | Việc | Owner | Hạn |
| :-: | :--- | :--- | :--- |
| A1 | Mở rộng domain model đủ entity + ERD | BA + Tech Lead | _(điền)_ |
| A2 | Sửa `SAMPLE-02`, bổ sung sample case cho block/follow/nhóm/DM/moderation | BA / QA | _(điền)_ |
| A3 | Chốt invariant `status` ↔ `email_verified_at` | BA | _(điền)_ |
