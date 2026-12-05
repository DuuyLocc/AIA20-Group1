# NOTE PHÂN TÍCH DD: SOCIAL_02 – Bài viết & Bảng tin

| Mục | Nội dung |
| :--- | :--- |
| **Tài liệu phân tích** | `design_social_feed.md` (Workshop sample) |
| **Ngày phân tích** | 20/11/2026 |
| **Người tham dự** | _(điền)_ |
| **Mức độ sẵn sàng dev** | Thấp–Trung bình – chưa định nghĩa nguồn dữ liệu của feed |

## 1. Tóm tắt
Tạo/sửa/xóa mềm bài viết (`text` ≤5000, ≤4 media, visibility `PUBLIC/FRIENDS/ONLY_ME`), bảng tin sắp xếp theo thời gian + cursor pagination, bình luận (≤2000), 5 loại reaction (mỗi user một reaction/bài).

## 2. Các điểm đã rõ
- Giới hạn text/media; media phải thuộc người tạo.
- Soft delete; `DELETED` không xuất hiện và không tương tác được.
- Feed chỉ gồm `ACTIVE`, tôn trọng visibility và block; sort `created_at` giảm dần, tie-break `post_id`.
- Đổi visibility có hiệu lực ngay.
- Reaction mới thay reaction cũ.

## 3. Mâu thuẫn / thiếu sót phát hiện

| # | Mức | Vấn đề | Đề xuất |
| :-: | :-: | :--- | :--- |
| 1 | Cao | **Feed lấy bài từ đâu?** Chỉ có "bài mà người xem được phép đọc" – không nói gồm bài của bạn bè, người đang follow, nhóm đã tham gia, hay mọi bài `PUBLIC`. | Định nghĩa tập nguồn rõ ràng (đề xuất: bản thân + bạn bè + following + nhóm đã tham gia). |
| 2 | Cao | **Bài trong nhóm**: SOCIAL_04 nói bài nhóm theo quyền nhóm, nhưng model bài viết không có `group_id` và `visibility` không có giá trị kiểu `GROUP`. | Thêm `group_id` và quy tắc visibility khi đăng trong nhóm. |
| 3 | Cao | **Moderation ẩn bài**: có trạng thái `HIDDEN` nhưng không có cách tạo ra nó. SOCIAL_04 chỉ cho Moderator cập nhật trạng thái **báo cáo**, báo cáo không tự ẩn nội dung. | Đặc tả hành động moderator trên bài/bình luận (ẩn/khôi phục) và liên kết với `ACTIONED`. |
| 4 | Cao | **API bình luận thiếu**: chỉ có `POST comments`; không có danh sách (phân trang), sửa, xóa, ẩn bình luận dù quy tắc đã mô tả. Trạng thái bình luận cũng chưa định nghĩa. | Bổ sung API và enum trạng thái bình luận. |
| 5 | TB | Không có API **danh sách bài của một người (trang cá nhân)**, số lượng reaction/bình luận, danh sách người đã reaction. | Bổ sung hoặc ghi chưa có. |
| 6 | TB | Tương tác giữa **visibility hồ sơ và bài viết**: hồ sơ `PRIVATE` nhưng bài `PUBLIC` vẫn hiện trong feed với tên tác giả? | Chốt quy tắc hiển thị thông tin tác giả. |
| 7 | TB | Block với bình luận/reaction cũ trên bài đang hiển thị; bài có nhiều người bình luận gồm cả người đã chặn nhau. | Chốt ẩn hay giữ. |
| 8 | TB | Media: định dạng, dung lượng, quét virus, API upload; bài bị xóa thì media xử lý ra sao. | Bổ sung (dùng chung với tin nhắn). |
| 9 | TB | Sửa bài: có hiển thị "đã chỉnh sửa", lưu lịch sử không; sửa có được đổi media không. | Chốt. |
| 10 | Thấp | Chống spam: giới hạn tần suất đăng bài/bình luận chưa đề cập. | Thêm rate limit. |
| 11 | Thấp | Reaction trên bình luận không có, nhưng người dùng thường kỳ vọng; thông báo chỉ nói "reaction vào bài viết" (nhất quán nhưng cần xác nhận phạm vi). | Ghi vào phạm vi. |

## 4. Câu hỏi cần xác nhận
| # | Câu hỏi | Hỏi ai |
| :-: | :--- | :--- |
| Q1 | Tập nguồn của feed gồm những gì? | PM / BA |
| Q2 | Bài trong nhóm hiển thị thế nào trong feed? | PM |
| Q3 | Hành động moderation lên bài/bình luận gồm những gì? | PM / BA |
| Q4 | Khách chưa đăng nhập xem bài `PUBLIC` được không? (đã có trong DD) | PM |

## 5. Action items
| # | Việc | Owner | Hạn |
| :-: | :--- | :--- | :--- |
| A1 | Viết mục "Nguồn dữ liệu feed" | BA | _(điền)_ |
| A2 | Bổ sung API bình luận và moderation | BA + Dev | _(điền)_ |
| A3 | Thêm `group_id`/visibility nhóm vào mô hình bài viết | BA | _(điền)_ |

## 6. Gợi ý test case bổ sung
- Hai bài cùng `created_at` → thứ tự theo `post_id` giảm dần, qua nhiều trang không trùng/mất bài.
- Đổi `FRIENDS` → `ONLY_ME` khi bạn đang xem → request kế tiếp trả không có quyền.
- Bài `DELETED`: reaction/bình luận bị từ chối.
- Người bị chặn gọi trực tiếp `GET /posts/{id}` của người chặn.
