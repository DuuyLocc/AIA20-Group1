# NOTE PHÂN TÍCH DD: SOCIAL_01 – Hồ sơ, kết nối, quyền riêng tư

| Mục | Nội dung |
| :--- | :--- |
| **Tài liệu phân tích** | `design_profile_social_graph.md` (Workshop sample) |
| **Ngày phân tích** | 20/11/2026 |
| **Người tham dự** | _(điền)_ |
| **Mức độ sẵn sàng dev** | Thấp–Trung bình – API thiếu nhiều, quy tắc block mâu thuẫn |

## 1. Tóm tắt
Quản lý hồ sơ (`display_name`, `bio`, `avatar_url`, `profile_visibility` mặc định `FRIENDS`), lời mời kết bạn 4 trạng thái, follow một chiều, chặn người dùng. 8 API mẫu.

## 2. Các điểm đã rõ
- Trường hồ sơ và giới hạn (tên 1–80, bio ≤500; avatar chỉ nhận media do hệ thống quản lý).
- Quyền xem hồ sơ theo `PUBLIC/FRIENDS/PRIVATE`; quyền xem hồ sơ không kéo theo quyền xem bài.
- Mỗi cặp chỉ có tối đa một lời mời `PENDING`; không tự gửi/ tự follow; đã là bạn thì không gửi nữa.
- Chặn có hiệu lực ngay, hủy lời mời `PENDING`, gỡ bạn/follow; bỏ chặn không khôi phục.

## 3. Mâu thuẫn / thiếu sót phát hiện

| # | Mức | Vấn đề | Đề xuất |
| :-: | :-: | :--- | :--- |
| 1 | Cao | **Block một chiều hay hai chiều?** §2: "người bị chặn không xem được hồ sơ người chặn". §5: ngăn xem nội dung "từ hai phía". Người chặn có xem được hồ sơ người bị chặn không? | Chốt một quy tắc, vẽ bảng A chặn B: A→B và B→A cho từng hành động (xem hồ sơ, bài, tìm kiếm, nhắn tin, follow). |
| 2 | Cao | **Thiếu API**: hủy lời mời (A hủy `PENDING` – PATCH hiện chỉ mô tả chấp nhận/từ chối ở phía B), hủy kết bạn, danh sách bạn bè/follower/following, danh sách lời mời đến/đi, danh sách đã chặn, upload avatar. | Bổ sung endpoint hoặc ghi "chưa có" rõ ràng. |
| 3 | Cao | **Không tiết lộ block** nhưng chưa nói response khi bị chặn: `404` hay `403`? Phản hồi khác nhau sẽ lộ việc bị chặn. | Chốt: trả `404` giống người dùng không tồn tại (hoặc phản hồi thống nhất). |
| 4 | TB | **Follow hồ sơ `PRIVATE`/`FRIENDS`**: có được follow không? Follow có cần chấp thuận không? Follow xem được gì? | Chốt follow chỉ cấp quyền xem nội dung `PUBLIC`. |
| 5 | TB | Gửi lại lời mời sau `DECLINED`/`CANCELLED`: được hay không, có cooldown (đã có ở câu hỏi mở nhưng ảnh hưởng spam ngay từ MVP). | Chốt tối thiểu giới hạn tần suất. |
| 6 | TB | Block ảnh hưởng đến các **quan hệ khác**: nhóm chung, bình luận cũ, lịch sử tin nhắn, thông báo chưa đọc từ người bị chặn. | Liệt kê tác động tới SOCIAL_02/03/04. |
| 7 | TB | Hồ sơ `PRIVATE` có hiện trong tìm kiếm không (câu hỏi mở ở SOCIAL_04 cũng hỏi). | Quyết định chung với SOCIAL_04. |
| 8 | Thấp | Chưa nêu validation message tiếng Việt cho hồ sơ (`display_name` trống…); thiếu quy tắc ký tự (emoji, ký tự điều khiển, trùng tên). | Bổ sung bảng validation. |
| 9 | Thấp | "Bạn bè" chỉ đếm `ACCEPTED`; thiếu giới hạn số bạn/follow (đã ở câu hỏi mở). | Giữ ở danh sách chờ. |

## 4. Câu hỏi cần xác nhận
| # | Câu hỏi | Hỏi ai |
| :-: | :--- | :--- |
| Q1 | Block hai chiều: người chặn có thấy người bị chặn không? | BA / PM |
| Q2 | Response khi bị chặn: `404` hay `403`? | Tech Lead |
| Q3 | Follow hồ sơ `PRIVATE` có hợp lệ không? | PM |
| Q4 | Cooldown gửi lại lời mời? | PM |

## 5. Action items
| # | Việc | Owner | Hạn |
| :-: | :--- | :--- | :--- |
| A1 | Lập ma trận hiệu lực của block | BA | _(điền)_ |
| A2 | Bổ sung danh sách API còn thiếu | BA + Dev | _(điền)_ |
| A3 | Thống nhất quy tắc hiển thị hồ sơ `PRIVATE` trong tìm kiếm với SOCIAL_04 | BA | _(điền)_ |

## 6. Gợi ý test case bổ sung
- A chặn B khi đang là bạn + có lời mời PENDING + follow hai chiều → tất cả bị gỡ, B không nhận thông báo.
- Gọi trực tiếp API hồ sơ của người đã chặn mình → response không phân biệt được với "không tồn tại".
- Hai lời mời đồng thời A→B và B→A → chỉ một `PENDING` (race condition).
- Đổi `profile_visibility` từ `PUBLIC` sang `PRIVATE` → có hiệu lực ngay ở request tiếp theo.
