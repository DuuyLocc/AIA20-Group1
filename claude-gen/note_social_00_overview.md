# NOTE PHÂN TÍCH DD: SOCIAL_00 – Tổng quan sản phẩm

| Mục | Nội dung |
| :--- | :--- |
| **Tài liệu phân tích** | `social_network_overview.md` (Workshop sample – cần BA/PM xác nhận) |
| **Ngày phân tích** | 20/11/2026 |
| **Người tham dự** | _(điền)_ |

## 1. Tóm tắt
Tài liệu khung của mạng xã hội web/mobile: 3 persona (Visitor, Member, Moderator), 6 nguyên tắc chung, danh mục 7 phân hệ + 1 tài liệu domain model. Ghi rõ đây là **bản mẫu**, thứ chưa có phải hỏi lại, không tự bịa yêu cầu.

## 2. Các điểm đã rõ
- Chỉ Member (đã xác minh email) dùng tính năng thành viên.
- Quyền riêng tư và block phải kiểm tra ở server, không dựa vào việc ẩn nút trên UI.
- Phân trang, validation, lỗi dùng chung các common document.
- Ngoài phạm vi: thanh toán/quảng cáo, livestream, gọi thoại/video, recommendation, xác minh giấy tờ, quy trình khiếu nại.

## 3. Mâu thuẫn / thiếu sót phát hiện

| # | Mức | Vấn đề | Đề xuất |
| :-: | :-: | :--- | :--- |
| 1 | Cao | **"Moderator" mang hai nghĩa**: Moderator toàn hệ thống (xử lý báo cáo, SOCIAL_04 §3) và Moderator của nhóm (do Owner bổ nhiệm, SOCIAL_04 §2). Overview chỉ nêu loại thứ nhất. | Tách tên: `PLATFORM_MODERATOR` và `GROUP_MODERATOR`; nêu rõ cách cấp quyền platform moderator. |
| 2 | Cao | **5 common document được tham chiếu nhưng không có trong bộ tài liệu** (1, 2, 3, 5, 6; số 4 không xuất hiện ở đâu). Nhiều quy tắc (mã lỗi, JWT, phân trang, domain model) phụ thuộc vào chúng. | Lấy bổ sung; xác nhận tài liệu số 4 có tồn tại không. |
| 3 | TB | Bảng persona thiếu **Visitor xem nội dung PUBLIC** (đang là câu hỏi mở ở SOCIAL_02) và vai trò Admin (cấp moderator, xử lý khóa tài khoản `Banned`). | Chốt có/không guest access; liệt kê vai trò quản trị. |
| 4 | TB | Không có **ma trận quyền** tổng hợp (persona × hành động), mỗi DD tự mô tả riêng. | Làm bảng ma trận ở overview làm chuẩn test. |
| 5 | TB | Thiếu **yêu cầu phi chức năng**: hiệu năng feed, thời hạn lưu dữ liệu, xóa tài khoản, GDPR/quyền riêng tư dữ liệu cá nhân, đa ngôn ngữ. | Hỏi PM; ghi vào "chưa có". |
| 6 | Thấp | Không có thuật ngữ chuẩn (glossary): block, follow, friend, visibility; trạng thái tài khoản. | Thêm glossary. |

## 4. Câu hỏi cần xác nhận
| # | Câu hỏi | Hỏi ai |
| :-: | :--- | :--- |
| Q1 | Platform moderator được cấp quyền ra sao (seed, admin console)? | PM / BA |
| Q2 | Có guest access với nội dung PUBLIC không? | PM |
| Q3 | Có xóa tài khoản và chính sách dữ liệu sau khi xóa? | PM / Legal |

## 5. Action items
| # | Việc | Owner | Hạn |
| :-: | :--- | :--- | :--- |
| A1 | Thu thập 5 common document còn thiếu | BA | _(điền)_ |
| A2 | Lập ma trận quyền persona × chức năng | BA | _(điền)_ |
| A3 | Đổi tên hai loại moderator trong toàn bộ DD | BA | _(điền)_ |
