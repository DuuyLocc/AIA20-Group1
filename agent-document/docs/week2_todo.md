# Week 2 - TODO: Chatbot System với OpenAI

## Mục tiêu workshop

Theo đề **WORKSHOP 2: Building Chatbot Systems Using Azure OpenAI API**, nhóm 5
người cần thiết kế, xây dựng và kiểm thử chatbot đa lượt cho một vấn đề thực tế,
dùng mock data và OpenAI SDK. Phần kỹ thuật được yêu cầu gồm chat completions,
function calling, batching, quản lý lịch sử hội thoại và prompting nâng cao
(few-shot, chain-of-thought). Cuối workshop cần có demo, conversation logs, bài
trình bày, insights và lessons learned.

## Ý tưởng sản phẩm - quyết định đã chốt

### Mục tiêu

Người dùng tải lên file Detail Design hoặc note/mô tả logic `.md`/`.txt`. Agent
đọc file đó cùng bộ tài liệu sản phẩm trong repository, rồi tạo bản phân tích
theo các role PM, BA, Developer và Tester. Mỗi output có thể tải thành Markdown
và có một chat riêng theo đúng ngữ cảnh output đó.

### Luồng dự kiến

1. Người dùng tải lên một hoặc nhiều file `.md`/`.txt` và chọn role cần phân tích.
2. Agent đọc file upload cùng bộ tài liệu sản phẩm trong repository, rồi sinh
   output Markdown có căn cứ nguồn cho từng role được chọn.
3. Mỗi file có tab riêng; bên trong mỗi role output có một chat riêng để không
   trộn ngữ cảnh giữa file hoặc output.
4. Chat ưu tiên trả lời từ output role hiện tại và tài liệu repository. Nếu các
   nguồn không đủ rõ, chatbot không tự suy diễn; trả lời:
   **“Hiện tại tôi chưa có thông tin về xử lý này, bạn có muốn tôi tìm gợi ý
   thông qua hỏi Gemini không?”**
5. Mỗi lần cần research đều hỏi Yes/No. Chỉ câu hỏi được gửi cho Gemini sau khi
   user đồng ý; không gửi file/output/history ở bước research. Gợi ý được phân
   biệt với thông tin đã xác nhận trong docs; không đồng ý thì không gọi Gemini.

### Quyết định đã chốt

- **File upload:** chỉ hỗ trợ UTF-8 `.md`/`.txt`; UI nêu rõ định dạng.
- **Nguồn:** dùng toàn bộ Markdown từ `input_document/`, `common_document/`,
  `common_docs/` và `docs/` (nếu tồn tại), không đưa tài liệu planning trong
  `agent-document/docs/` vào context phân tích sản phẩm.
- **Output:** PM, BA, Developer, Tester có cấu trúc riêng; output Markdown tải
  xuống được.
- **Chat:** mỗi file/output có lịch sử riêng; lịch sử giữ trong Streamlit session
  và có thể tải conversation log Markdown. Không lưu lịch sử lâu dài.
- **Research consent:** xin Yes/No mỗi câu hỏi thiếu dữ liệu. Research dùng kiến
  thức tổng quát Gemini, không phải web search; chỉ gửi câu hỏi sau consent.
- **Model:** theo quyết định user, dùng Gemini SDK cho toàn bộ luồng dù khác với
  yêu cầu “solely OpenAI SDK” ghi trong workshop PDF.
- **Quota:** `gemini-3.5-flash-lite` (500 RPD/15 RPM),
  `gemini-3.1-flash-lite` (500 RPD/15 RPM),
  `gemini-3.8-flash` (20 RPD/5 RPM).
- **Mock data:** tạo bộ sample cho website mạng xã hội; các đặc tả mới ghi rõ
  workshop sample, cần PM/BA review trước khi dùng production.

## Hiện trạng app

| Hạng mục | Hiện có | Cần phát triển / thay đổi |
| --- | --- | --- |
| Luồng nghiệp vụ | Streamlit nhận file Markdown, phân tích Dev/Tester. | Đã thêm `.md`/`.txt` upload, output 4 role, multi-file batch, download Markdown và chat theo output. |
| Model/API | Gemini SDK đã có. | Đã thêm 3 model/quota user cung cấp và giới hạn request theo app process. |
| Hội thoại | CLI có chat Gemini; web app chưa có. | Đã thêm chat riêng mỗi file/role, giới hạn context 12 lượt gần nhất, clear chat và download log. |
| Context | Có parser, resolver và SQLite catalog. | Đã nạp docs sản phẩm; chat dùng function calling và BM25 để xếp hạng section nguồn nội bộ. |
| Thiếu thông tin | Chưa xin phép tra cứu ngoài docs. | Đã hỏi Yes/No mỗi lần; research chỉ gửi câu hỏi được đồng ý, không gửi file/output. |
| Tài liệu social network | Chỉ có auth và common backend documents. | Đã thêm product overview, profile/social graph, feed, messaging, safety và sample domain data. |
| Kiểm thử / logs | Unit tests cho parser/resolver/storage/pipeline. | Đã thêm test cho quota, retrieval, function calling, upload `.txt`, role outputs và log export. |

## TODO checklist

### Đã triển khai

- [x] Luồng upload `.md`/`.txt`, nạp bộ tài liệu sản phẩm, tạo output PM/BA/Dev/Test
  và tải từng output xuống dạng Markdown.
- [x] Bộ social-network sample bao gồm login/register/forgot password hiện có,
  profile/social graph, feed, messaging/notifications, search/groups/safety,
  domain model và dữ liệu/cases giả lập.
- [x] Dùng Gemini SDK theo quyết định user; có model selector, MODELS_CONFIG và
  rate limit theo app process.
- [x] Mỗi file tạo workspace riêng; mỗi role output có chat riêng, clear chat,
  giới hạn context gửi model còn tối đa 12 lượt gần nhất và tải conversation log.
- [x] Chat truy xuất docs nội bộ và output hiện tại bằng function calling, chỉ trả
  lời khi có nguồn; thiếu căn cứ thì hỏi Yes/No và research Gemini chỉ gửi câu hỏi
  sau consent. Output Tester được tìm như `test_cases.md`.
- [x] Câu hỏi đếm testcase dùng thống kê toàn bảng theo cột `Type`, không dựa vào
  excerpt ngắn; “abnormal” được nêu rõ là cách hiểu các nhóm ngoài `Happy Path`.
- [x] Search nội bộ xếp hạng section Markdown bằng BM25, có tính tần suất từ,
  độ dài section, tăng trọng số heading và loại kết quả khớp dưới nửa query;
  trả về tên file/heading/excerpt.
- [x] Prompt có few-shot cho trường hợp có nguồn/thiếu nguồn; yêu cầu câu trả lời
  ngắn gọn, có căn cứ, không hiển thị chain-of-thought.
- [x] Batch xử lý nhiều file theo giới hạn RPM/role; hiển thị lỗi theo file/role.
- [x] Đã thêm test cho quota, upload, retrieval, function calling, output roles và
  conversation log.

### Còn lại

- [ ] So sánh prompt trên một bộ câu hỏi đánh giá cố định, ghi nhận lỗi/độ đúng
  nguồn và cải thiện prompt.
- [ ] Chuẩn bị demo/slide, chia vai cho nhóm và tổng hợp insights/lessons learned.

### Ghi chú kiểm thử

- Test suite chạy bằng `python -m unittest discover -s tests -v`; các test mock
  Gemini, không cần API key.
- Batching hiện là xử lý nhiều file độc lập trong app, không phải OpenAI Batch API,
  phù hợp với quyết định dùng Gemini cho workshop.

## Tiêu chí hoàn thành tối thiểu

- [x] Demo chạy bằng Gemini SDK theo quyết định user, có chat đa lượt và giữ ngữ cảnh đúng.
- [x] Có mock data/schema và prompt few-shot; có ví dụ giải thích ngắn, kiểm chứng được.
- [x] Có ít nhất một function call thực thi qua tool an toàn.
- [x] Có một luồng batching app-level được giải thích rõ và có kết quả theo từng tác vụ.
- [x] Có test và conversation logs để tải xuống; không ghi API key/token vào log.
- [ ] Có bài trình bày với demo, insights và lessons learned.

## Tham chiếu

- Đề bài: `WORKSHOP 02/WS2.pdf` (ngoài repository).
- Hiện trạng prompt tuần 1: [week1_prompt_context_injection.md](week1_prompt_context_injection.md).
- Hiện trạng mapping input/output: [week1_agent_input_output_mapping.md](week1_agent_input_output_mapping.md).
- Mã giao diện: [`../app.py`](../app.py).
- Mã gọi Gemini hiện tại: [`../src/scandoc_agent/gemini_client.py`](../src/scandoc_agent/gemini_client.py).
