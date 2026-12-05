# NOTE TỔNG HỢP LIÊN TÀI LIỆU – Social Network DD (AUTH + SOCIAL)

| Mục | Nội dung |
| :--- | :--- |
| **Phạm vi** | 8 tài liệu: `AUTH_01/02/03`, `SOCIAL_00–04` |
| **Ngày phân tích** | 20/11/2026 |
| **Người tham dự** | _(điền)_ |

## 1. Bức tranh chung
- **AUTH_01–03** chi tiết, có API và mã lỗi; còn các lỗ hổng về phiên (refresh token), thu hồi phiên, độ dài tối đa mật khẩu, và anti-abuse theo IP.
- **SOCIAL_01–04** ở mức "workshop sample": quy tắc nghiệp vụ tốt nhưng **API chưa đầy đủ**, nhiều chỗ chưa có state machine, đa số câu hỏi mở nằm ở đây.
- Bộ tài liệu phụ thuộc 5 common document **chưa được cung cấp**.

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
| X11 | Thấp | Mã lỗi `AUTH_004/005` bỏ trống; chuẩn hóa i18n (message API tiếng Anh, UI tiếng Việt) | AUTH_01/02/03 |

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
