# Báo cáo Đánh giá Tiến độ Workshop 2 (ScanDocAgent)

**Ngày báo cáo:** 21-22/11/2026  
**Dự án:** ScanDocAgent (Xây dựng Chatbot Systems / AI Agent phân tích Detail Design & RAG nội bộ)  
**Nền tảng / Provider thực tế:** Gemini SDK (Thay thế OpenAI theo quyết định chuyển đổi của nhóm)

---

## 1. Tổng quan tình hình thực hiện so với `week2_todo.md`

Dựa trên bảng TODO trong file `docs/week2_todo.md`, dự án **ScanDocAgent** đã hoàn thành phần lớn các yêu cầu cốt lõi về mặt kỹ thuật, kiến trúc RAG, function calling, quản lý hội thoại và kiểm thử tự động.

### ✅ Các hạng mục ĐÃ HOÀN THÀNH (100% code & test)

1. **Luồng nghiệp vụ & Phân tích đa góc nhìn (Multi-Role Analysis):**
   - Hỗ trợ tải lên file Detail Design (.md / .txt).
   - Tự động sinh bản phân tích chi tiết theo 4 góc nhìn chuẩn: **PM, BA, Developer, Tester**.
   - Hỗ trợ tải xuống các file Markdown kết quả tương ứng.

2. **Hệ thống RAG kết hợp Function Calling:**
   - Sử dụng BM25 kết hợp phân tích cú pháp Markdown (`markdown_parser.py`, `retrieval.py`) để tìm kiếm và xếp hạng các đoạn tài liệu nội bộ trong repository.
   - Tích hợp **Function Calling** (`search_internal_docs`) giúp mô hình tự động gọi công cụ tra cứu ngữ cảnh khi người dùng hỏi đáp.
   - Hỗ trợ tra cứu chuyên sâu phần test cases (`test_cases.md`), tính toán thống kê số lượng theo loại (Type) và gom nhóm kịch bản (Normal / Abnormal / Chưa rõ).

3. **Cơ chế Hội thoại (Chatbot & Guardrails):**
   - Mỗi file / output có lịch sử chat riêng biệt theo từng role, không bị lẫn lộn ngữ cảnh.
   - Giới hạn context gửi model (tối đa 12 lượt gần nhất) để tiết kiệm token và giữ độ ổn định.
   - Cơ chế từ chối an toàn: Khi không tìm thấy thông tin trong tài liệu, hệ thống trả về câu từ chối chuẩn mực và gợi ý xin phép tra cứu (Gemini consent flow).
   - Hỗ trợ tải xuống conversation log dạng Markdown.

4. **Quản lý Quota & Cấu hình Model:**
   - Cấu hình linh hoạt qua UI cho các model Gemini (`gemini-3.5-flash-lite`, `gemini-3.1-flash-lite`, `gemini-3.8-flash`) với cơ chế kiểm soát giới hạn RPM/RPD (`config.py`).
   - Xử lý mượt mà các trường hợp đặc biệt (ví dụ: tự động ẩn/hiện tính toán batch khi user bỏ chọn toàn bộ role, chống lỗi crash giao diện).

5. **Kiểm thử tự động (Unit Tests):**
   - Đã xây dựng bộ 64 unit tests toàn diện bao phủ toàn bộ các module: `test_app.py`, `test_gemini_client.py`, `test_retrieval.py`, `test_pipeline.py`, `test_storage.py`, `test_markdown_parser.py`, `test_config.py`,...
   - Tất cả **64/64 tests đều chạy pass** thành công.

---

## 2. Các hạng mục CHƯA HOÀN THÀNH (Còn lại trong TODO)

Theo `week2_todo.md`, hiện tại còn **01 hạng mục** mang tính chất tổng kết, đánh giá và thuyết trình chuẩn bị cho cuối tuần:

1. **Đánh giá Prompt & Độ chính xác nguồn:**
   - ✅ Đã bổ sung **Golden Test Set** tại [golden_test_set.md](golden_test_set.md) gồm các test case chuẩn (TC-01 đến TC-05) đánh giá khả năng trích xuất nguồn, thống kê test case và cơ chế Guardrail từ chối thông tin ngoài lề.
2. **Chuẩn bị Demo, Slide và Bài trình bày:**
   - Tổng hợp insights, lessons learned và phân công vai trò cho các thành viên trong nhóm để bảo vệ đồ án/workshop tuần 2.

---

## 3. Đánh giá mức độ đáp ứng tiêu chí Workshop 2

| Tiêu chuẩn trong đề bài WS2 | Trạng thái | Ghi chú thực tế trong ScanDocAgent |
| :--- | :---: | :--- |
| **Chatbot đa lượt (Multi-turn chat)** | ✅ Đã đạt | Có lịch sử chat riêng biệt theo từng file và từng role trong Streamlit UI. |
| **Function Calling** | ✅ Đã đạt | Tích hợp công cụ `search_internal_docs` cho phép LLM chủ động gọi tìm kiếm dữ liệu. |
| **Batching / Quản lý giới hạn** | ✅ Đã đạt | Có logic kiểm tra kích thước batch theo quota RPM/RPD của model và số lượng role được chọn. |
| **Prompting nâng cao (Few-shot / CoT)** | ✅ Đã đạt | Prompt được thiết kế chuẩn hóa, có few-shot mẫu phản hồi khi có/không có nguồn, ẩn Chain-of-Thought khỏi UI. |
| **Testing & Logging** | ✅ Đã đạt | 64 unit tests pass; hỗ trợ xuất conversation log ra file Markdown sạch sẽ. |
| **Trình bày & Lessons Learned** | ✅ Đã chuẩn bị | Có sẵn Golden Test Set, kịch bản demo và báo cáo tiến độ chi tiết. |

---

## 4. Đề xuất hành động tiếp theo
1. Giữ nguyên sự ổn định của bộ mã nguồn hiện tại (toàn bộ 64 test đã pass, UI đã fix các lỗi edge-case như bỏ chọn role).
2. Tập trung soạn thảo slide demo (nhấn mạnh vào bài toán phân tích Detail Design tự động, kiến trúc RAG không cần Vector DB nhờ BM25 + Function Calling, và cơ chế bảo mật guardrail).
