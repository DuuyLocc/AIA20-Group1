# NOTE TỔNG HỢP LIÊN TÀI LIỆU – Social Network DD (AUTH + SOCIAL)

| Mục | Nội dung |
| :--- | :--- |
| **Phạm vi** | 8 tài liệu: `AUTH_01/02/03`, `SOCIAL_00–04` |
| **Ngày phân tích** | 20/11/2026 |
| **Người tham dự** | _(điền)_ |

## 1. Bức tranh chung
- **AUTH_01–03** chi tiết, có API và mã lỗi; còn các lỗ hổng về phiên (refresh token), thu hồi phiên, độ dài tối đa mật khẩu, và anti-abuse theo IP.
- **SOCIAL_01–04** ở mức "workshop sample": quy tắc nghiệp vụ tốt nhưng **API chưa đầy đủ**, nhiều chỗ chưa có state machine, đa số câu hỏi mở nằm ở đây.
- 6 common document đã được cung cấp; kết quả đối chiếu ở **mục 6** bên dưới.

## 2. Vấn đề xuyên suốt (nên giải quyết trước khi dev)

| # | Mức | Vấn đề | Tài liệu liên quan |
| :-: | :-: | :--- | :--- |
| X1 | Cao | **`display_name` bắt buộc nhưng không được thu thập** lúc đăng ký / chưa có luồng tạo hồ sơ | AUTH_03, SOCIAL_01, SOCIAL_04 |
| X2 | Cao | **Ma trận hiệu lực của block** chưa thống nhất (một hay hai chiều; ảnh hưởng đến hồ sơ, feed, DM, nhóm, tìm kiếm, thông báo; response `404` vs `403`) | SOCIAL_01/02/03/04 |
| X3 | Cao | **"Moderator" hai nghĩa** (platform vs nhóm); chưa có luồng cấp quyền; hành động moderation (`HIDDEN`, `ACTIONED`) không nối được với nhau | SOCIAL_00/02/04 |
| X4 | Cao | **Nguồn dữ liệu của feed** chưa được định nghĩa; bài trong nhóm không có chỗ trong mô hình bài viết | SOCIAL_02/04 |
| X5 | Cao | **Phiên/token**: remember-me 30 ngày, refresh token, thu hồi sau reset mật khẩu; thông tin phân tán 3 DD | AUTH_01/02 |
| X6 | TB | **Thiếu API upload media** dù avatar, bài viết, tin nhắn đều dùng `media_ids` / `avatar_url`; chưa có quy tắc loại/dung lượng/quét virus | SOCIAL_01/02/03 |
| X7 | TB | **API chưa đủ** cho: bình luận, hội thoại, danh sách bạn/follow/block, nhóm, hàng đợi moderation, unread count | SOCIAL_01–04 |
| X8 | TB | **Enum trạng thái tài khoản** không đồng nhất (`Inactive/Banned` vs `ACTIVE/PENDING_VERIFICATION`) | AUTH_01/02/03 |
| X9 | TB | **Anti-abuse theo IP/CAPTCHA** chỉ có ở đăng nhập; thiếu ở đăng ký, quên mật khẩu, gửi lại xác minh, nhắn tin, đăng bài | AUTH_02/03, SOCIAL_02/03 |
| X10 | TB | **Thiếu NFR & dữ liệu cá nhân**: lưu trữ, xóa tài khoản, độ tuổi, realtime, hiệu năng | SOCIAL_00/03 |
| X11 | Thấp | ~~Mã lỗi `AUTH_004/005` bỏ trống~~ (đã giải: `TOKEN_EXPIRED`, `ACCESS_DENIED`); còn lại: chuẩn hóa i18n (message API tiếng Anh, UI tiếng Việt) | AUTH_01/02/03, Common 2 |

## 3. Danh sách câu hỏi mở đã có sẵn trong DD (tổng hợp)
| Tài liệu | Câu hỏi mở gốc |
| :--- | :--- |
| SOCIAL_01 | Cooldown sau bỏ chặn; hồ sơ `PRIVATE` trong tìm kiếm; giới hạn số bạn/follow |
| SOCIAL_02 | Guest xem `PUBLIC`; feed ranking; draft/scheduled/giới hạn text theo loại tài khoản |
| SOCIAL_03 | Media trong tin nhắn; nhắn trước khi kết bạn; thời hạn lưu/xóa tài khoản |
| SOCIAL_04 | Filter email/SĐT; nhóm private trong tìm kiếm; SLA, chế tài, kháng nghị |
| AUTH_02 | Cơ chế thu hồi phiên sau reset |

## 4. Gợi ý thứ tự làm việc
1. **Họp chốt nhanh X1–X5** (PM + BA + Tech Lead + Security).
2. Lấy đủ 5 common document, rà lại mã lỗi và JWT.
3. BA bổ sung API và state machine còn thiếu (X6–X7).
4. Chuẩn hóa glossary + enum (X8) rồi mới viết test case chi tiết.

## 5. Danh sách file note
| File | Tài liệu gốc |
| :--- | :--- |
| `note_auth_01_login.md` | `design_auth_01.md` |
| `note_auth_02_forgot_password.md` | `design_auth_02.md` |
| `note_auth_03_register.md` | `design_auth_03.md` |
| `note_social_00_overview.md` | `social_network_overview.md` |
| `note_social_01_profile_social_graph.md` | `design_profile_social_graph.md` |
| `note_social_02_feed.md` | `design_social_feed.md` |
| `note_social_03_messaging_notifications.md` | `design_messaging_notifications.md` |
| `note_social_04_search_groups_safety.md` | `design_search_groups_safety.md` |
| `note_common_01_api_response_pagination.md` | `1_standard_api_response_pagination.md` |
| `note_common_02_exception_error_codes.md` | `2_global_exception_handling_error_codes.md` |
| `note_common_03_security_jwt_session.md` | `3_security_jwt_session_management.md` |
| `note_common_04_base_entity_jpa_auditing.md` | `4_base_entity_jpa_auditing.md` |
| `note_common_05_validation_logging_utils.md` | `5_validation_logging_utilities.md` |
| `note_common_06_social_domain_model.md` | `6_social_network_domain_model.md` |

## 6. Cập nhật sau khi đối chiếu 6 common document

### 6.1 Đã được giải đáp
- Mã `AUTH_004`, `AUTH_005` có nghĩa (hết hạn phiên, không đủ quyền).
- Enum trạng thái tài khoản chuẩn: `PENDING_VERIFICATION | ACTIVE | INACTIVE | BANNED` (X8 giải quyết, cần sửa chữ `Inactive/Banned` ở AUTH_01).
- Block lưu có hướng, cấm tương tác hai chiều (X2 nghiêng về hai chiều; vẫn cần chốt response `404` vs `403` và ma trận chi tiết).
- Kiểm tra mật khẩu trước khi trả `AUTH_007` đã có ở Rule 5.

### 6.2 Vấn đề mới (C-series)

| # | Mức | Vấn đề | Tài liệu |
| :-: | :-: | :--- | :--- |
| C1 | Cao | **Không có refresh token**: `remember_me` = JWT 30 ngày, không thu hồi được khi reset mật khẩu / ban / logout; DD và Rule 10 giả định có refresh token. Nâng mức của X5. | Common 3, AUTH_01/02 |
| C2 | Cao | **Chỉ có offset pagination**, feed yêu cầu cursor pagination "theo common doc 1". | Common 1, SOCIAL_02 |
| C3 | Cao | **Exception handler bắt `Exception` → `500`** cho JSON sai, thiếu `X-Device-Id`, 405/415; `REQ_401` không bao giờ được trả. | Common 2 |
| C4 | Cao | **Chưa có mã lỗi cho SOCIAL** (404/403/409, block, nội dung ẩn, vượt giới hạn). | Common 2, SOCIAL_01–04 |
| C5 | Cao | **ID `Long` (BaseEntity) vs UUID (domain model/API)**; `created_by` lưu email. | Common 4, Common 6 |
| C6 | TB | **Cơ chế khóa tài khoản** tính TTL từ lần sai đầu; lần sai thứ 5 đã trả `AUTH_002`; Redis vừa "optional" vừa bắt buộc; chưa nói fail-open/closed. | Common 3, AUTH_01 BR-02 |
| C7 | TB | **Logging**: aspect log ERROR cho lỗi nghiệp vụ, trùng log, không có correlation ID; `@Data` DTO có thể in password. | Common 5 |
| C8 | TB | **Validation**: tên field lỗi theo Java camelCase thay vì snake_case, `HashMap` mất lỗi thứ hai, message tiếng Anh vs DD tiếng Việt. | Common 2 |
| C9 | TB | **Soft delete vs status vs unique constraint**; thiếu `@Version`. | Common 4 |
| C10 | TB | **Domain model thiếu entity** (nhóm, media, role, token, device, terms, session, audit) và field (`bio`, `avatar_url`, nội dung post/message). | Common 6 |
| C11 | TB | **Unicode NFC/NFD, đếm code point, XSS** chưa có chính sách. | Common 5 |
| C12 | TB | **Không có phần Authorization** (policy owner/visibility/block, role Platform Moderator), CORS, nơi lưu token. | Common 3 |
| C13 | TB | `sub` của JWT là email; không kiểm tra trạng thái user mỗi request. | Common 3 |
| C14 | Thấp | `SAMPLE-02` không thử nghiệm được (user PENDING không có token); dữ liệu mẫu thiếu block/follow/nhóm/DM. | Common 6 |

### 6.3 Gợi ý thứ tự (cập nhật)
1. Chốt **phiên/token (C1, C13, X5)** và **mã lỗi SOCIAL (C4)** trước vì ảnh hưởng mọi API.
2. Chốt **kiểu ID (C5)** và **phân trang cursor (C2)** trước khi tạo schema.
3. Sửa handler lỗi (C3) và logging (C7) trong common module.
4. BA mở rộng domain model (C10), sửa sample case (C14).
