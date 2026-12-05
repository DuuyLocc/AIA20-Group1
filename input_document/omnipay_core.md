# TÀI LIỆU ĐẶC TẢ YÊU CẦU PHẦN MỀM (SRS)
**Tên dự án:** OmniPay Core – Hệ thống Thanh toán, Phân bổ Doanh thu & Đối soát Đa tiền tệ  
**Mã tài liệu:** SRS-OP-2026-V4.2  
**Phân loại:** Bảo mật Nội bộ (Dùng cho AI Agent Benchmark & QA)  

---

## 1. TỔNG QUAN HỆ THỐNG & PHẠM VI

### 1.1. Mục đích
**OmniPay Core** là nền tảng trung gian xử lý giao dịch tài chính cho các sàn thương mại điện tử xuyên biên giới (Cross-border Marketplace). Hệ thống chịu trách nhiệm tiếp nhận yêu cầu thanh toán từ Người mua (Buyer), tạm giữ tiền (Escrow), tính toán chiết khấu/thuế/phí theo nhiều tầng, quy đổi ngoại tệ theo thời gian thực và phân bổ doanh thu (Settlement) về ví của Người bán (Merchant) cũng như các Đối tác vận chuyển (3PL).

### 1.2. Thuật ngữ & Định nghĩa
*   **GMV (Gross Merchandise Value):** Tổng giá trị hàng hóa trước thuế và phí vận chuyển.
*   **Net Settlement Amount (NSA):** Số tiền thực nhận cuối cùng của Merchant sau khi trừ toàn bộ phí, thuế và điều chỉnh tỷ giá.
*   **T+N:** Chu kỳ thanh toán, trong đó `T` là thời điểm giao dịch chuyển sang trạng thái `DELIVERED_CONFIRMED` (theo múi giờ UTC+0), và `N` là số ngày làm việc (không tính Thứ Bảy, Chủ Nhật và ngày lễ quốc gia của quốc gia đăng ký pháp nhân của Merchant).
*   **FX Lock Window:** Khoảng thời gian tỷ giá hối đoái được khóa cố định cho một giao dịch cụ thể.

---

## 2. KIẾN TRÚC NGHIỆP VỤ & QUY TẮC TÍNH TOÁN (BUSINESS RULES)

### 2.1. Quy tắc Phân hạng Merchant & Biểu phí Nền tảng (Platform Fee)
Hệ thống tự động đánh giá lại hạng của Merchant vào lúc `00:00:00 UTC` ngày mùng 1 hàng tháng dựa trên **Tổng GMV của 90 ngày liền kề trước đó** (chỉ tính các đơn hàng có trạng thái `SETTLED` và không bị `DISPUTED`).

| Hạng Merchant | Điều kiện GMV (90 ngày - quy đổi USD) | Phí nền tảng cơ bản (% trên GMV) | Hạn mức rút tiền tức thì (Instant Payout) |
| :--- | :--- | :--- | :--- |
| **Standard** | $< \$50,000$ | $5.0\%$ | Không hỗ trợ |
| **Silver** | $\$50,000 \le \text{GMV} < \$250,000$ | $3.8\%$ | Tối đa $\$5,000$/ngày |
| **Gold** | $\$250,000 \le \text{GMV} < \$1,000,000$ | $2.5\%$ | Tối đa $\$25,000$/ngày |
| **Platinum** | $\ge \$1,000,000$ | $1.5\%$ | Không giới hạn (Yêu cầu xác thực 2FA + Hardware Key) |

*   **Ngoại lệ 2.1.a (Ngành hàng rủi ro cao):** Nếu sản phẩm thuộc danh mục `ELECTRONICS_HIGH_VALUE` (đơn giá $\ge \$1,000$) hoặc `DIGITAL_GOODS`, phí nền tảng sẽ cộng thêm **$1.2\%$** bất kể hạng Merchant, **TRỪ KHI** Merchant thuộc hạng `Platinum` và có tỷ lệ hoàn trả (Refund Rate) trong 90 ngày dưới $0.5\%$ (khi đó mức cộng thêm giảm xuống còn $0.4\%$).
*   **Ngoại lệ 2.1.b (Phí tối thiểu):** Phí nền tảng cho mỗi đơn hàng thành công không bao giờ thấp hơn **$\$0.50$ USD** (hoặc giá trị tương đương theo tỷ giá tại thời điểm tạo đơn). Quy tắc này **không áp dụng** cho các đơn hàng sử dụng mã giảm giá toàn sàn `PLATFORM_SUBSIDY_100`.

### 2.2. Cơ chế Đa tiền tệ & Khóa Tỷ giá (FX Engine)
Hệ thống hỗ trợ 4 đồng tiền thanh toán (Buyer Currency): `USD`, `EUR`, `JPY`, `VND` và 2 đồng tiền quyết toán (Settlement Currency): `USD`, `VND`.

1.  **Tỷ giá áp dụng:**
    *   Khi Buyer khởi tạo thanh toán (`CHECKOUT_INIT`), hệ thống lấy tỷ giá `Spot_Rate` từ nhà cung cấp thanh khoản (Liquidity Provider) cộng thêm biên độ (Spread) là **$0.85\%$**.
    *   Tỷ giá này được khóa trong **15 phút** (`FX Lock Window`). Nếu Buyer hoàn tất thanh toán sau 15 phút nhưng trước 30 phút, hệ thống tự động cập nhật tỷ giá mới nhất và yêu cầu Buyer xác nhận lại nếu chênh lệch $> 0.5\%$. Sau 30 phút, phiên giao dịch tự động hủy (`EXPIRED`).
2.  **Quy tắc làm tròn (Rounding Rules) - BẮT BUỘC TUÂN THỦ NGHIÊM NGẶT:**
    *   Đối với `USD` và `EUR`: Làm tròn đến 2 chữ số thập phân theo chuẩn **Round Half to Even** (Banker's Rounding).
    *   Đối với `JPY`: Làm tròn đến số nguyên gần nhất theo chuẩn **Round Half Up**.
    *   Đối với `VND`: Làm tròn xuống hàng trăm gần nhất (`FLOOR` đến bội số của 100). *Ví dụ: `125,499 VND` $\rightarrow$ `125,400 VND`.*

### 2.3. Công thức Tính Toán Quyết Toán (Settlement Calculation)
Đối với mỗi đơn hàng hợp lệ, số tiền thực nhận của Merchant (`NSA`) được tính theo thứ tự ưu tiên sau (sai thứ tự sẽ dẫn đến sai lệch làm tròn):

1.  **Bước 1 (Tính Doanh thu chịu phí):**
    $$\text{Feeable\_Amount} = \text{GMV} - \text{Merchant\_Voucher} + \text{Shipping\_Fee\_Collected\_By\_Merchant}$$
    *(Lưu ý: `Platform_Voucher` không được trừ vào `Feeable_Amount` vì sàn trợ giá cho Buyer).*
2.  **Bước 2 (Tính Phí Nền tảng - PF):**
    $$\text{PF} = \max\left(\text{Feeable\_Amount} \times \text{Effective\_Fee\_Rate}, \text{Min\_Fee}\right)$$
    *(Áp dụng Quy tắc làm tròn của Settlement Currency ngay sau bước này).*
3.  **Bước 3 (Tính Thuế Nhà Thầu / Thuế Giá Trị Gia Tăng Khấu Trừ Tại Nguồn - WHT):**
    *   Nếu Merchant không cung cấp Mã số thuế (Tax ID) hợp lệ: Khấu trừ **$10\%$** trên `Feeable_Amount`.
    *   Nếu Merchant có Tax ID hợp lệ: Khấu trừ **$2\%$** trên `Feeable_Amount` đối với hàng hóa vật lý, và **$5\%$** đối với `DIGITAL_GOODS`.
4.  **Bước 4 (Tính NSA):**
    $$\text{NSA} = \text{Feeable\_Amount} - \text{PF} - \text{WHT} - \text{3PL\_Shipping\_Cost} + \text{Platform\_Voucher}$$

---

## 3. QUẢN LÝ TRẠNG THÁI GIAO DỊCH & XỬ LÝ NGOẠI LỆ (STATE MACHINE & EDGE CASES)

### 3.1. Vòng đời Giao dịch (Transaction Lifecycle)
Một giao dịch chỉ được phép chuyển đổi giữa các trạng thái hợp lệ sau:
*   `INITIATED` $\rightarrow$ `AUTHORIZED` | `EXPIRED` | `FAILED`
*   `AUTHORIZED` $\rightarrow$ `CAPTURED` (Tiền vào tài khoản Escrow) | `VOIDED`
*   `CAPTURED` $\rightarrow$ `DELIVERED_CONFIRMED` | `CANCELLED_PRE_SHIP`
*   `DELIVERED_CONFIRMED` $\rightarrow$ `DISPUTED` | `SETTLEMENT_PENDING` (Sau khi hết thời gian khiếu nại 72 giờ)
*   `SETTLEMENT_PENDING` $\rightarrow$ `SETTLED` (Vào ngày `T+N`) | `ON_HOLD_COMPLIANCE`
*   `DISPUTED` $\rightarrow$ `REFUNDED_FULL` | `REFUNDED_PARTIAL` | `SETTLEMENT_PENDING` (Nếu Merchant thắng kiện)

### 3.2. Quy tắc Hoàn tiền & Tranh chấp (Refund & Chargeback)
*   **Hoàn tiền trước khi giao hàng (`CANCELLED_PRE_SHIP`):** Hệ thống hoàn trả $100\%$ số tiền Buyer đã thanh toán (bao gồm cả phí vận chuyển). Phí nền tảng ($\text{PF}$) được hoàn lại $100\%$ cho Merchant. Tuy nhiên, nếu giao dịch đã trải qua bước quy đổi ngoại tệ (`FX Conversion`), khoản chênh lệch tỷ giá tại thời điểm hoàn tiền sẽ do **bên chủ động hủy đơn** chịu (Nếu Buyer hủy: Buyer nhận lại đúng số tiền theo tỷ giá hiện tại, nhưng không vượt quá số tiền gốc đã trả; Nếu Merchant hủy: Merchant bị trừ khoản lỗ tỷ giá vào số dư khả dụng).
*   **Hoàn tiền một phần (`REFUNDED_PARTIAL`):**
    *   Chỉ được phép thực hiện tối đa **2 lần** trên một đơn hàng.
    *   Phí nền tảng ($\text{PF}$) và Thuế ($\text{WHT}$) được tính toán lại tỷ lệ thuận với phần giá trị hàng hóa còn lại, **NGOẠI TRỪ** khoản phí cố định tối thiểu $\$0.50$ (nếu áp dụng) sẽ không được hoàn lại.
*   **Xử lý Chargeback (Khiếu nại qua Ngân hàng phát hành thẻ):**
    *   Khi nhận webhook `CHARGEBACK_OPENED` từ cổng thanh toán, hệ thống lập tức đóng băng (`FREEZE`) một khoản tiền bằng **$115\%$** giá trị tranh chấp trong ví của Merchant ($100\%$ tiền hàng + $15\%$ dự phòng phí phạt).
    *   Nếu Merchant thua kiện (`CHARGEBACK_LOST`), hệ thống thu hồi $100\%$ tiền hàng và trừ thêm một khoản phí xử lý cố định là **$\$25.00$ USD** (không hoàn lại). Khoản dự phòng $15\%$ còn dư (nếu có) sẽ được giải tỏa về ví Merchant.

---

## 4. YÊU CẦU PHI CHỨC NĂNG & RÀNG BUỘC KỸ THUẬT (NFRs)

### 4.1. Tính Toàn vẹn Dữ liệu & Idempotency
*   Mọi API thay đổi trạng thái tiền tệ (`POST /v1/payments/capture`, `POST /v1/settlements/payout`, `POST /v1/refunds`) **BẮT BUỘC** phải có header `X-Idempotency-Key` (định dạng UUIDv4).
*   Nếu một request gửi lại cùng `X-Idempotency-Key` trong vòng **24 giờ** với payload giống hệt, hệ thống phải trả về HTTP Status Code `200 OK` (hoặc `201 Created` như lần đầu) kèm theo đúng response body đã lưu trước đó mà không thực thi lại giao dịch.
*   Nếu cùng `X-Idempotency-Key` nhưng payload khác biệt (dù chỉ 1 ký tự), hệ thống phải từ chối ngay lập tức với mã lỗi `422 Unprocessable Entity` (Mã lỗi nội bộ: `ERR_IDEMPOTENCY_PAYLOAD_MISMATCH`).
*   Sau 24 giờ, `X-Idempotency-Key` hết hạn và có thể được tái sử dụng cho một giao dịch mới.

### 4.2. Kiểm soát Tương tranh (Concurrency Control)
*   Số dư ví của Merchant (`Available_Balance` và `Escrow_Balance`) không bao giờ được phép âm ($< 0$), ngoại trừ trường hợp bị trừ phí phạt `CHARGEBACK_LOST` khiến số dư rơi vào trạng thái `NEGATIVE_DEFICIT`.
*   Khi ví ở trạng thái `NEGATIVE_DEFICIT`, mọi yêu cầu rút tiền (`Payout`) đều bị chặn (`403 Forbidden - ERR_ACCOUNT_IN_DEFICIT`), và $100\%$ doanh thu từ các đơn hàng `SETTLED` tiếp theo sẽ tự động được cấn trừ cho đến khi `Available_Balance` $\ge 0$.
*   Hệ thống bắt buộc sử dụng **Optimistic Locking** (thông qua cột `version` trong bảng `merchant_wallets`) cho mọi thao tác cập nhật số dư. Nếu xung đột xảy ra, hệ thống phải tự động retry tối đa **3 lần** với chiến lược *Exponential Backoff* ($50\text{ms}, 100\text{ms}, 200\text{ms}$) trước khi trả về lỗi `409 Conflict`.

### 4.3. Bảo mật & Kiểm toán (Security & Audit Trail)
*   Mọi thay đổi liên quan đến tỷ giá, cấu hình phí Merchant, hoặc thao tác giải tỏa tiền thủ công (`MANUAL_RELEASE`) của nhân viên vận hành (Admin) phải được ghi vào bảng `audit_logs` theo cơ chế **Append-Only** (không cho phép `UPDATE` hoặc `DELETE` ở cấp độ database role).
*   Bản ghi `audit_logs` phải chứa chữ ký băm mật mã (Cryptographic Hash Chain): `current_hash = SHA256(previous_hash + record_payload + timestamp)` để đảm bảo tính chống chối bỏ và phát hiện sửa đổi dữ liệu trái phép.
*   Dữ liệu nhạy cảm (Số tài khoản ngân hàng, Tax ID) phải được mã hóa ở tầng ứng dụng bằng thuật toán **AES-256-GCM** trước khi lưu xuống cơ sở dữ liệu.

---

## 5. CÁC RÀNG BUỘC TÍCH HỢP & XỬ LÝ SỰ CỐ (INTEGRATION & FALLBACK)

### 5.1. Đồng bộ Webhook từ Cổng Thanh Toán (PSP)
*   Do đặc thù mạng, các sự kiện Webhook từ PSP có thể đến **sai thứ tự** (Out-of-order). Ví dụ: Sự kiện `CAPTURED` có thể đến trước sự kiện `AUTHORIZED`.
*   **Yêu cầu xử lý:** Nếu hệ thống nhận được sự kiện của một trạng thái tương lai khi trạng thái hiện tại chưa sẵn sàng, hệ thống không được trả về lỗi `400/500` (để tránh PSP retry vô hạn). Thay vào đó, hệ thống phải lưu sự kiện vào hàng đợi tạm (`event_staging_queue`), trả về `202 Accepted`, và chờ tối đa **5 phút** để sự kiện tiền đề đến. Nếu quá 5 phút mà sự kiện tiền đề vẫn không đến, hệ thống kích hoạt cơ chế chủ động gọi API `GET /psp/transactions/{id}` để đồng bộ trạng thái thực tế.

### 5.2. Cơ chế Ngắt mạch (Circuit Breaker) cho Dịch vụ Tỷ giá (FX Provider)
*   Nếu dịch vụ cung cấp tỷ giá bên thứ 3 gặp lỗi (HTTP 5xx hoặc timeout $> 2000\text{ms}$) vượt quá **$5$ lần trong vòng $30$ giây**, Circuit Breaker chuyển sang trạng thái `OPEN`.
*   Trong trạng thái `OPEN` (kéo dài $60$ giây):
    *   Hệ thống sử dụng bộ tỷ giá dự phòng (`Cached_Fallback_Rate`) được lưu từ lần gọi thành công gần nhất, **NHƯNG** chỉ áp dụng nếu dữ liệu cache chưa quá **15 phút**.
    *   Đồng thời, biên độ (Spread) tự động tăng từ $0.85\%$ lên **$1.50\%$** để bù đắp rủi ro biến động tỷ giá.
    *   Nếu dữ liệu cache đã quá 15 phút, hệ thống từ chối toàn bộ các giao dịch có phát sinh quy đổi ngoại tệ (`503 Service Unavailable - ERR_FX_SERVICE_UNAVAILABLE`), trong khi các giao dịch nội tệ (ví dụ: Buyer trả `USD`, Merchant nhận `USD`) vẫn phải hoạt động bình thường.