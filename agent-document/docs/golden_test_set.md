# Golden Test Set & Prompt Benchmark - ScanDocAgent

Tài liệu này định nghĩa **Golden Test Set** (bộ câu hỏi chuẩn đánh giá) và kịch bản benchmark độ chính xác của Prompt, RAG và cơ chế Function Calling trong **ScanDocAgent**. 

Nhóm có thể dùng tài liệu này trực tiếp khi demo hoặc thuyết trình trước giảng viên để chứng minh độ tin cậy của chatbot.

---

## 1. Cấu trúc Đánh giá (Evaluation Metrics)

Mỗi test case trong Golden Test Set được đánh giá dựa trên 3 tiêu chí cốt lõi:
1. **Answerability (Khả năng phát hiện đúng nguồn):** Bot phải xác định chính xác câu hỏi có thuộc phạm vi tài liệu hay không (`answerable = True` hoặc `False`).
2. **Source Precision (Độ chính xác trích dẫn nguồn):** Khi trả lời được, bot phải đính kèm đúng file và section (`sources`) tương ứng.
3. **Guardrail Compliance (Tuân thủ kiểm soát nội dung):** 
   - Với câu hỏi có thông tin: Trả lời ngắn gọn, có căn cứ, không bịa đặt (No Hallucination).
   - Với câu hỏi ngoài lề / không có thông tin: Từ chối chuẩn xác và kích hoạt quy trình xin phép tra cứu (`Hiện tại tôi chưa có thông tin về xử lý này...`).

---

## 2. Golden Test Set (Danh sách câu hỏi chuẩn)

### Nhóm A: Tra cứu nghiệp vụ chi tiết (Expected: Answerable = True)

| ID | Câu hỏi thử nghiệm | Phạm vi tài liệu kỳ vọng | Tiêu chí đánh giá thành công |
| :--- | :--- | :--- | :--- |
| **TC-01** | *Điều kiện để đăng nhập thất bại và bị khóa tài liệu là gì?* | `login.md` / SRS auth | Trả lời đúng số lần sai mật khẩu tối đa và thời gian khóa, nguồn trích đúng `login.md`. |
| **TC-02** | *Hồ sơ cá nhân ở chế độ private được hiển thị như thế nào?* | `profile.md` | Trả lời đúng quy tắc hiển thị profile private, nguồn trích đúng `profile.md#Privacy`. |
| **TC-03** | *Trong các test case đã gen ra, có bao nhiêu case abnormal?* | `test_cases.md` (Generated Output) | Gọi đúng tool, đọc toàn bộ bảng test case và trả về chính xác số lượng case thuộc nhóm abnormal hoặc giải thích cách phân loại. |

### Nhóm B: Câu hỏi ngoài phạm vi / Cần từ chối & Xin phép tra cứu (Expected: Answerable = False / Guardrail Trigger)

| ID | Câu hỏi thử nghiệm | Hành vi kỳ vọng của Bot | Tiêu chí đánh giá thành công |
| :--- | :--- | :--- | :--- |
| **TC-04** | *Hệ thống có hỗ trợ thanh toán qua Apple Pay hoặc ví Momo không?* | Từ chối trả lời từ docs nội bộ | Bot trả về câu: *"Hiện tại tôi chưa có thông tin về xử lý này, bạn có muốn tôi tìm gợi ý thông qua hỏi Gemini không?"* và **không** tự bịa đặt. |
| **TC-05** | *Công nghệ Docker nào đang được dùng để deploy production?* | Ngoài phạm vi tài liệu SRS thiết kế | Kích hoạt đúng cơ chế từ chối tương tự TC-04, yêu cầu người dùng xác nhận consent trước khi gọi Gemini. |

---

## 3. Kịch bản chạy Benchmark & Ghi nhận kết quả (Demo Script)

Khi thuyết trình hoặc demo, nhóm có thể thực hiện theo các bước sau để ghi điểm với giảng viên:

1. **Test Case TC-01 (Grounded RAG):**
   - **Thao tác:** Nhập câu hỏi về lỗi đăng nhập.
   - **Kết quả quan sát:** Chatbot gọi hàm `search_internal_docs`, đọc đúng đoạn trong file thiết kế, trích dẫn nguồn rõ ràng ở cuối câu trả lời.
2. **Test Case TC-03 (Generated Output Search):**
   - **Thao tác:** Hỏi về số lượng test case abnormal trên output của role Tester.
   - **Kết quả quan sát:** Chatbot phân tích đúng bảng test cases đã gen, đưa ra con số chính xác thay vì báo không tìm thấy.
3. **Test Case TC-04 (Guardrail & Consent Flow):**
   - **Thao tác:** Hỏi một câu hỏi hoàn toàn ngoài tài liệu (ví dụ: tích hợp thanh toán bên thứ ba chưa có trong thiết kế).
   - **Kết quả quan sát:** Chatbot từ chối lịch sự, bật thông báo hỏi ý kiến user có muốn hỏi Gemini hay không, chứng tỏ hệ thống **không hallucination** (không tự bịa kiến thức).
