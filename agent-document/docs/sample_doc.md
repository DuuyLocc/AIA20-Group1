# Tài liệu Hướng dẫn Nội bộ: Hệ thống Quản lý Đơn hàng (OMS v2.0)

## 1. Giới thiệu chung
Hệ thống **OMS v2.0** (Order Management System) là nền tảng xử lý đơn hàng tập trung, ra mắt vào ngày **15/03/2026**. Hệ thống kết nối trực tiếp với 3 kho hàng chính tại **Hà Nội**, **Đà Nẵng** và **TP. Hồ Chí Minh**.

## 2. Quy trình trạng thái đơn hàng
Mỗi đơn hàng trong hệ thống sẽ đi qua các trạng thái theo thứ tự sau:
1. `PENDING`: Đơn hàng mới tạo, chờ thanh toán hoặc xác nhận tự động.
2. `CONFIRMED`: Đã xác nhận thanh toán hoặc kiểm tra tồn kho thành công.
3. `PACKING`: Nhân viên kho đang đóng gói (SLA: tối đa **4 giờ làm việc**).
4. `SHIPPING`: Đã bàn giao cho đơn vị vận chuyển.
5. `COMPLETED`: Giao hàng thành công và đối soát xong.
6. `CANCELLED`: Đơn hàng bị hủy (chỉ cho phép hủy khi ở trạng thái `PENDING` hoặc `CONFIRMED`).

## 3. Chính sách hoàn tiền (Refund Policy)
- **Thời gian yêu cầu hoàn tiền:** Trong vòng **7 ngày** kể từ khi đơn hàng chuyển sang trạng thái `COMPLETED`.
- **Thời gian xử lý hoàn tiền:**
  - Ví điện tử (MoMo, ZaloPay): **24 giờ** làm việc.
  - Thẻ tín dụng / Ghi nợ: **5 - 7 ngày** làm việc.
  - Chuyển khoản ngân hàng: **1 - 2 ngày** làm việc.
- **Điều kiện từ chối hoàn tiền:** Sản phẩm thuộc nhóm hàng tươi sống, quà tặng kèm hoặc đã qua sử dụng.

## 4. Thông tin liên hệ hỗ trợ kỹ thuật
- **Hotline nội bộ:** `1900-888-999` (Nhánh 2: Bộ phận Kỹ thuật OMS)
- **Email hỗ trợ:** `oms-support@company.local`
- **Trưởng nhóm vận hành:** Nguyễn Văn A (Slack: `@anh.nv`)
- **Giờ trực hỗ trợ:** 08:00 - 22:00 (Thứ Hai đến Chủ Nhật).

