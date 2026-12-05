# NOTE PHÂN TÍCH: COMMON 4 – Base Entity & JPA Auditing

| Mục | Nội dung |
| :--- | :--- |
| **Tài liệu phân tích** | `4_base_entity_jpa_auditing.md` |
| **Ngày phân tích** | 20/11/2026 |
| **Người tham dự** | _(điền)_ |

## 1. Tóm tắt
`BaseEntity` (`Long id` IDENTITY, `created_at/updated_at`, `created_by/updated_by`, `is_deleted`), auditor lấy từ email người đăng nhập hoặc `"SYSTEM"`, hướng dẫn soft delete bằng `@SQLDelete` + `@SQLRestriction`.

## 2. Các điểm đã rõ
- Mọi entity kế thừa `BaseEntity`; `Instant` (UTC) cho thời gian.
- Soft delete tự lọc bản ghi đã xóa ở truy vấn thường.
- Luồng chưa đăng nhập (đăng ký, xác minh, reset) ghi `created_by = SYSTEM`.

## 3. Mâu thuẫn / thiếu sót phát hiện

| # | Mức | Vấn đề | Đề xuất |
| :-: | :-: | :--- | :--- |
| 1 | Cao | **Kiểu ID mâu thuẫn**: `BaseEntity.id` là `Long` IDENTITY, còn domain model (doc 6) và API dùng `user_id`, `post_id`… kiểu **UUID**. | Chốt: UUID làm khóa công khai (cột riêng `public_id`) hoặc đổi toàn bộ sang UUID. Tránh lộ ID tuần tự (dễ dò tài nguyên). |
| 2 | TB | **Hai cơ chế xóa song song**: `is_deleted` (soft delete kỹ thuật) và `status = DELETED/HIDDEN` (nghiệp vụ, SOCIAL_02). Chưa nói khi nào dùng cái nào; bài `HIDDEN` bởi moderator không được dùng `is_deleted`. | Quy định: `status` cho nghiệp vụ hiển thị, `is_deleted` chỉ cho xóa kỹ thuật/ẩn khỏi mọi truy vấn. |
| 3 | TB | **Soft delete vs ràng buộc duy nhất**: unique `email_normalized`, một lời mời `PENDING` mỗi cặp, một follow mỗi cặp, một reaction mỗi (user, post). Bản ghi soft-delete vẫn giữ khóa → không đăng ký/follow lại được, hoặc buộc bỏ unique. | Dùng partial unique index (`WHERE is_deleted = false`) hoặc hard delete cho bảng quan hệ (follow, reaction). |
| 4 | TB | **Không có `@Version`** (optimistic lock) → race: hai lời mời chéo A↔B, hai request tham gia nhóm, reaction đồng thời. | Thêm `@Version` hoặc dựa vào unique index + xử lý `409`. |
| 5 | TB | **`created_by` = email** (tối đa 100 ký tự, email có thể dài hơn 100; email có thể đổi; PII trong mọi bảng). | Lưu `user_id` thay vì email; tăng/đổi kiểu cột. |
| 6 | TB | `@SQLDelete` chỉ có tác dụng với `delete()` của JPA; truy vấn native/bulk update bỏ qua `@SQLRestriction`; xóa tài khoản theo quyền riêng tư dữ liệu (GDPR/PDPA) cần **xóa/ẩn danh thật**, không chỉ soft delete. | Ghi chính sách xóa/ẩn danh PII; lưu ý khi viết query native. |
| 7 | Thấp | `BaseEntity` thiếu `serialVersionUID`; `updated_at` nullable nhưng `@LastModifiedDate` vẫn set khi tạo. | Ghi rõ hành vi. |
| 8 | Thấp | Auditing chỉ ghi "ai tạo/sửa gần nhất", **không phải audit log hành động** (moderation, đổi quyền, đổi visibility). | Thêm bảng `audit_log` cho hành động moderator/admin. |

## 4. Câu hỏi cần xác nhận
| # | Câu hỏi | Hỏi ai |
| :-: | :--- | :--- |
| Q1 | Khóa chính `Long` hay UUID? | Tech Lead |
| Q2 | Bảng quan hệ (follow, reaction, block) soft hay hard delete? | Tech Lead / BA |
| Q3 | Chính sách xóa tài khoản và ẩn danh dữ liệu? | PM / Legal |

## 5. Action items
| # | Việc | Owner | Hạn |
| :-: | :--- | :--- | :--- |
| A1 | Thống nhất kiểu ID với domain model | Tech Lead | _(điền)_ |
| A2 | Quy tắc `status` vs `is_deleted` + partial unique index | Dev + BA | _(điền)_ |
| A3 | Đổi `created_by/updated_by` sang `user_id` | Dev | _(điền)_ |
