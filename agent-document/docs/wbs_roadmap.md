# 📋 WBS & Lộ Trình Phát Triển Dự Án ScanDocAgent

> **Dự án:** ScanDocAgent - AI Agent Review & Phân Tích Đặc Tả Kỹ Thuật (Detail Design Spec)  
> **Phiên bản:** v1.0  
> **Cập nhật lần cuối:** 2026-11-22  
> **Tài liệu liên quan:** [Kiến trúc ScanDocAgent](file:///d:/AI-App-Engineer/Github_nghianc6/ai_application_cdck/agent-document/docs/scandocagent_architecture.md) | [Week 2 TODO](file:///d:/AI-App-Engineer/Github_nghianc6/ai_application_cdck/agent-document/docs/week2_todo.md)

---

## 📊 1. Tổng Quan Tiến Độ Dự Án (Dashboard)

| Giai đoạn | Thời gian | Tổng số Task | Hoàn thành | Đang làm / Chờ | Tỉ lệ (%) |
| :--- | :--- | :---: | :---: | :---: | :---: |
| **Giai đoạn 1 (Tuần 1)** | Nghiên cứu, Setup & Chuẩn hóa Knowhow | 17 | 17 | 0 | **100%** 🟢 |
| **Giai đoạn 2 (Tuần 2)** | Core Engine v1, Prompt v1 & UI Prototype | 15 | 0 | 15 | **In Progress** 🟡 |
| **Giai đoạn 3 (Tuần 3)** | Nâng cao Core, Prompt v2, QA & Evaluation | 9 | 0 | 9 | **0%** ⚪ |
| **Giai đoạn 4 (Tuần 4)** | Hoàn thiện UI, Cache, Async & Đóng gói | 4 | 0 | 4 | **0%** ⚪ |
| **TỔNG CỘNG** | **4 Tuần** | **45** | **17** | **28** | **37.8%** |

### Phân Bổ Task Theo Mảng Chuyên Môn
- **Core Engine & Architecture:** 9 tasks (Setup, Markdown Parser, Context Resolver, LLM Client, Chunking, Cache, Async)
- **Prompt Engineering & AI Logic:** 6 tasks (Dev prompt, Tester prompt, Ambiguity & Edge cases)
- **UI / UX Experience:** 7 tasks (Wireframe, Component Spec, Streamlit Web Demo v1/v2, Batch mode)
- **QA & Testing:** 6 tasks (Test cases coverage, Unit tests, Evaluation rubric, Cross-platform)
- **Input Spec & Knowledge Base:** 5 tasks (AUTH_01 đến AUTH_04, Payment Spec, Error code mapping)
- **Knowhow & Research:** 9 tasks (Nguyên tắc chung, Checklist Dev/Tester, Parser evaluation)
- **Slide & Thuyết trình:** 3 tasks (Outline, Storytelling, Template & Demo script)

---

## 👥 2. Phân Bổ Nhân Sự (Team Roster & PIC)

| Thành viên | Vai trò chính | Tasks Tuần 1 | Tasks Tuần 2 | Tasks Tuần 3 | Tasks Tuần 4 | Tổng Task |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: |
| **NghiaNC6** | Lead / Architecture / Core | #4, #11 | #23, #24 | #34 | — | **5** |
| **HoaTM1** | Core / Parser & SDK | #5, #12 | #18 | — | — | **3** |
| **LocLTD** | Core / Context & Output | #9 | #19, #25 | #41 | — | **4** |
| **DangLM4** | Prompt / BA Logic / QA | #7 | #20, #29 | #35 | — | **4** |
| **SonNH183**| Prompt / Dev Rules & Input | #6, #16 | #21 | #38 | — | **4** |
| **HaoNX6** | Prompt / QA & Test Strategy| #8 | #22, #28 | #37 | — | **4** |
| **LoiDT7**  | Frontend / UI/UX & Perf | #10, #13 | #26, #27 | #36 | #42, #44 | **6** |
| **PhongTT20**| Spec Analyst & Unit Test | #2, #14 | #30 | #39 | — | **4** |
| **PhucTD13**| Document & QA Lead | #1, #15 | #31 | #40 | #45 | **5** |
| **QuangND20**| Flow Research & Presentation| #3, #17 | #32 | #33 | #43 | **5** |

---

## 🗓️ 3. Chi Tiết Lộ Trình Theo Tuần (Detailed WBS)

### 🟢 Tuần 1: Nghiên cứu, Setup & Chuẩn hóa Knowhow (Hoàn thành 100%)

> **Mục tiêu:** Xây dựng khung nền tảng, thiết lập repo, rà soát toàn bộ tài liệu đầu vào (AUTH_01, 02, 03 và 5 common docs), thống nhất kiến trúc và chuẩn hóa template đầu ra.

| ID | Nhóm việc | Tên công việc (Task Description) | PIC | Trạng thái | Tiến độ | Ghi chú & Liên kết tài liệu |
|:---:|:---|:---|:---:|:---:|:---:|:---|
| **1** | Knowhow | Làm Common Document & chuẩn hóa cấu trúc 7 file tài liệu mẫu (AUTH_01, 03 & 5 file common) | PhucTD13 | `Done` | 100% | Đã rà soát & liên kết: [AUTH_01](file:///d:/AI-App-Engineer/Github_nghianc6/ai_application_cdck/input_document/design_auth_01.md), [AUTH_03](file:///d:/AI-App-Engineer/Github_nghianc6/ai_application_cdck/input_document/design_auth_03.md) |
| **2** | Knowhow | Nghiên cứu luồng AUTH_01 (Đăng nhập) & lập bảng mapping dữ liệu đầu vào/ra cho Agent | PhongTT20 | `Done` | 100% | Đã bóc tách UI, validation, BR-01..BR-09, API: [mapping](file:///d:/AI-App-Engineer/Github_nghianc6/ai_application_cdck/agent-document/docs/week1_agent_input_output_mapping.md) |
| **3** | Knowhow | Nghiên cứu luồng AUTH_03 (Đăng ký & Verify Email) & các link tham chiếu sang common_document | QuangND20 | `Done` | 100% | Tham chiếu common API, error, security: [AUTH_03](file:///d:/AI-App-Engineer/Github_nghianc6/ai_application_cdck/input_document/design_auth_03.md) |
| **4** | Knowhow | Nghiên cứu Prompt Engineering & Context Injection; tổ chức prototype | NghiaNC6 | `Done` | 100% | Nguyên tắc grounding, traceability: [Prompt & Context](file:///d:/AI-App-Engineer/Github_nghianc6/ai_application_cdck/agent-document/docs/week1_prompt_context_injection.md) |
| **5** | Knowhow | Nghiên cứu thư viện Python đọc Markdown, tách Heading, Bảng biểu & trích xuất link nội bộ | HoaTM1 | `Done` | 100% | Đề xuất `markdown-it-py`: [parser research](file:///d:/AI-App-Engineer/Github_nghianc6/ai_application_cdck/agent-document/docs/week1_markdown_parser_research.md) |
| **6** | Knowhow | Phân tích bộ common_document (1–5) để rút ra quy tắc kỹ thuật bắt buộc cho Developer | SonNH183 | `Done` | 100% | Tổng hợp ApiResponse, ErrorCode, BCrypt: [common rules](file:///d:/AI-App-Engineer/Github_nghianc6/ai_application_cdck/agent-document/docs/week1_common_rules_for_developer.md) |
| **7** | Knowhow | Xây dựng bộ tiêu chí (Checklist) thông tin kỹ thuật Developer cần nhận được từ AI Agent | DangLM4 | `Done` | 100% | Tiêu chí endpoint, request/response: [Developer checklist](file:///d:/AI-App-Engineer/Github_nghianc6/ai_application_cdck/agent-document/docs/week1_developer_checklist.md) |
| **8** | Knowhow | Xây dựng bộ tiêu chí (Checklist) kịch bản kiểm thử Tester cần nhận được từ AI Agent | HaoNX6 | `Done` | 100% | Checklist happy path, boundary: [Tester checklist](file:///d:/AI-App-Engineer/Github_nghianc6/ai_application_cdck/agent-document/docs/week1_tester_checklist.md) |
| **9** | Knowhow | Nghiên cứu & chốt kiến trúc tổng thể ScanDocAgent (Parser -> Resolver -> Dual Agent -> Output) | LocLTD | `Done` | 100% | Luồng dữ liệu và trách nhiệm thành phần: [architecture](file:///d:/AI-App-Engineer/Github_nghianc6/ai_application_cdck/agent-document/docs/scandocagent_architecture.md) |
| **10** | UI/UX | Nghiên cứu UI/UX cho công cụ AI Review Spec & thiết kế Wireframe màn hình chính | LoiDT7 | `Done` | 100% | Wireframe chọn file, preview, 2 tab: [wireframe](file:///d:/AI-App-Engineer/Github_nghianc6/ai_application_cdck/agent-document/docs/week1_ui_wireframe.md) |
| **11** | Setup | Khởi tạo cấu trúc repo Git (`input_document/`, `common_document/`, `agent-document/`) | NghiaNC6 | `Done` | 100% | .gitignore, .env.example, requirements.txt: [README](file:///d:/AI-App-Engineer/Github_nghianc6/ai_application_cdck/agent-document/README.md) |
| **12** | Setup | Xây dựng module khởi tạo Gemini Client & quản lý cấu hình model (`agent.py`) | HoaTM1 | `Done` | 100% | Gemini API key từ env, CLI flag `--model`: [source code](file:///d:/AI-App-Engineer/Github_nghianc6/ai_application_cdck/agent-document/agent.py) |
| **13** | UI/UX | Thiết kế Component hiển thị bảng biểu, JSON payload & mã lỗi màu sắc trực quan | LoiDT7 | `Done` | 100% | Đặc tả bảng, JSON, error state: [component spec](file:///d:/AI-App-Engineer/Github_nghianc6/ai_application_cdck/agent-document/docs/week1_ui_component_spec.md) |
| **14** | Input | Bổ sung tài liệu đặc tả mẫu design_auth_02.md (Quên mật khẩu - Forgot Password) | PhongTT20 | `Done` | 100% | Luồng, validation, chống enumeration: [AUTH_02](file:///d:/AI-App-Engineer/Github_nghianc6/ai_application_cdck/input_document/design_auth_02.md) |
| **15** | Input | Rà soát & chuẩn hóa bảng mã lỗi chéo giữa design_auth_01, 02, 03 và common error codes | PhucTD13 | `Done` | 100% | Đối chiếu AUTH_001..AUTH_010: [error mapping](file:///d:/AI-App-Engineer/Github_nghianc6/ai_application_cdck/agent-document/docs/week1_auth_error_code_mapping.md) |
| **16** | Core | Thiết kế Output Schema chuẩn (Markdown Template) cho bản tóm tắt Dev & Tester | SonNH183 | `Done` | 100% | [Dev template](file:///d:/AI-App-Engineer/Github_nghianc6/ai_application_cdck/agent-document/template/dev_summary_template.md), [Tester template](file:///d:/AI-App-Engineer/Github_nghianc6/ai_application_cdck/agent-document/template/test_cases_output_template.md) |
| **17** | Slide | Lên dàn ý chi tiết 5 Slide thuyết trình & kịch bản kể chuyện (Storytelling) | QuangND20 | `Done` | 100% | Dàn ý, ranh giới demo: [slide outline](file:///d:/AI-App-Engineer/Github_nghianc6/ai_application_cdck/agent-document/docs/week1_presentation_outline.md) |

---

### 🟡 Tuần 2: Xây Dựng Core Engine v1, Prompt v1 & UI Demo (Hiện tại)

> **Mục tiêu:** Hoàn thiện bộ Parser + Context Builder, phát triển System Prompt v1 cho Dev & Tester, xây dựng Web Demo giao diện tương tác và chạy kiểm thử chéo.

| ID | Nhóm việc | Tên công việc (Task Description) | PIC | Trạng thái | Tiến độ | Ghi chú & Kết quả cần đạt |
|:---:|:---|:---|:---:|:---:|:---:|:---|
| **18** | Core | Viết module đọc file Detail Design .md & tự động phát hiện các link tham chiếu (Mục 7 References) | HoaTM1 | `Open` | 100% | Tự động quét các link `../common_document/*.md` ở cuối file design_auth_01.md |
| **19** | Core | Xây dựng bộ gom ngữ cảnh thông minh (Context Builder) ghép Detail Design với các file Common liên quan | LocLTD | `Open` | 100% | Đính kèm đúng các rule trong Security, ErrorCodes, Validation vào ngữ cảnh gửi AI |
| **20** | Prompt | Viết System Prompt v1 cho Developer: Bóc tách API, Validation, Business Rules & Mapping sang Common Class | DangLM4 | `Open` | 100% | Ép AI chỉ ra rõ dùng `ApiResponse`, `AppException`, `StringTrimDeserializer` ở đâu |
| **21** | Prompt | Chạy thử & tinh chỉnh Prompt Dev trên 2 file `design_auth_01.md` & `design_auth_03.md` | SonNH183 | `Open` | 100% | Kiểm tra xem AI có bắt đủ các rule ẩn như `X-Device-Id` (BR-08) hay khóa 15 phút (BR-02) không |
| **22** | Prompt | Viết System Prompt v1 cho Tester: Sinh bảng Test Case chi tiết (ID, Title, Pre-condition, Steps, Expected Result) | HaoNX6 | `Open` | 100% | Bắt buộc bao phủ đủ Happy Path, Validation lỗi và các mã lỗi `AUTH_001`–`AUTH_009` |
| **23** | Prompt | Viết Prompt phụ chuyên bắt Edge Cases, Security Cases & các điểm mâu thuẫn/thiếu sót trong Spec | NghiaNC6 | `Open` | 100% | VD: Phát hiện BR-09 nhắc tới màn hình đổi mật khẩu nằm ngoài phạm vi cần confirm lại |
| **24** | Core | Xây dựng cơ chế gọi API kèm Retry, đếm Token & lưu log quá trình xử lý | NghiaNC6 | `Open` | 100% | Cảnh báo nếu tổng token của file chính + file common vượt ngưỡng cho phép |
| **25** | Core | Viết module xuất kết quả ra 2 file Markdown độc lập (`output/dev_spec.md` & `output/qa_testcases.md`) | LocLTD | `Open` | 100% | Format chuẩn bảng biểu, có thông tin metadata file nguồn và thời gian gen |
| **26** | UI/UX | Code giao diện Web Demo v1 (Streamlit / React) theo Wireframe đã duyệt | LoiDT7 | `Open` | 100% | Hoàn thiện màn hình chọn file input, nút chạy Scan và khung hiển thị kết quả |
| **27** | UI/UX | Tích hợp tính năng xem trước (Preview) tài liệu gốc & các file `common_document` được tự động nhận diện | LoiDT7 | `Open` | 100% | Giúp người dùng thấy rõ Agent đang đọc file chính kèm những file common nào |
| **28** | QA | Chạy test bộ Prompt Tester trên `design_auth_01.md` & `design_auth_03.md`, đối chiếu độ phủ Test Case | HaoNX6 | `Open` | 100% | Đánh giá tỷ lệ sinh đúng case (ví dụ: giới hạn 3 email/giờ ở BR-07 của AUTH_03) |
| **29** | QA | Chạy test chéo toàn bộ luồng trên file mới `design_auth_02.md` (Quên mật khẩu) để kiểm tra tính tổng quát | DangLM4 | `Open` | 100% | Đảm bảo Prompt không bị học vẹt (hardcode) theo file đăng nhập/đăng ký |
| **30** | Input | Bổ sung tài liệu đặc tả mẫu `design_auth_04.md` (Đổi mật khẩu - Change Password) để khép kín luồng BR-09 | PhongTT20 | `Open` | 100% | Hoàn thiện trọn bộ 4 tài liệu nghiệp vụ Auth cho dự án |
| **31** | Slide | Thiết kế bộ Slide khung (Template, màu sắc, sơ đồ kiến trúc ScanDocAgent) | PhucTD13 | `Open` | 100% | Chuẩn bị sẵn các slide 1–3 trước khi có ảnh chụp màn hình demo thực tế |
| **32** | Slide | Chuẩn bị kịch bản Demo mẫu & bộ câu hỏi kiểm tra chất lượng đầu ra của AI | QuangND20 | `Open` | 100% | Chốt các điểm nhấn "ăn tiền" khi demo (ví dụ: Agent tự đọc file Common để map mã lỗi) |

---

### ⚪ Tuần 3: Chunking, Ambiguity Check, Nâng Cấp Prompt v2 & Evaluation

> **Mục tiêu:** Mở rộng xử lý spec dài (Chunking), bổ sung cơ chế phát hiện mâu thuẫn nghiệp vụ (Ambiguity Check), nâng cấp Prompt v2, tự động hóa Test với pytest và rubric đánh giá.

| ID | Nhóm việc | Tên công việc (Task Description) | PIC | Trạng thái | Tiến độ | Ghi chú & Kết quả cần đạt |
|:---:|:---|:---|:---:|:---:|:---:|:---|
| **33** | Core | Xây dựng cơ chế Chunking văn bản đối với các file spec dài vượt giới hạn context của LLM | QuangND20 | `Open` | 0% | Cắt đoạn Markdown thông minh giữ nguyên ngữ cảnh Heading |
| **34** | Core | Tích hợp luồng End-to-End tự động gọi Agent và sinh đồng thời 2 file tóm tắt | NghiaNC6 | `Open` | 0% | Kết nối Input Parser, Context Builder và LLM Client thành 1 lệnh chạy |
| **35** | Core | Phát triển tính năng Ambiguity Check (tự động phát hiện điểm mơ hồ trong Spec để hỏi BA) | DangLM4 | `Open` | 0% | Liệt kê các điểm thiếu logic hoặc mâu thuẫn nghiệp vụ cần làm rõ |
| **36** | Prompt | Tinh chỉnh Prompt v2 cho Dev: Bổ sung cấu trúc gợi ý package & pseudocode | LoiDT7 | `Open` | 0% | Hỗ trợ Dev hình dung khung code thực tế từ tài liệu |
| **37** | Prompt | Tinh chỉnh Prompt v2 cho Tester: Xuất chuẩn bảng Test Case (ID, Step, Expected) | HaoNX6 | `Open` | 0% | Định dạng bảng Markdown tối ưu để copy thẳng vào TestRail/Excel |
| **38** | Input | Tạo tài liệu đặc tả mẫu `design_payment_05.md` (Chức năng Thanh toán / Giỏ hàng) | SonNH183 | `Open` | 0% | Tài liệu phức tạp nhiều trạng thái giao dịch để test độ sâu của Agent |
| **39** | QA | Viết Unit Test bằng pytest cho module đọc Markdown và Context Resolver | PhongTT20 | `Open` | 0% | Đảm bảo không lỗi khi file markdown thiếu heading hoặc thiếu file common |
| **40** | QA | Xây dựng bộ Evaluation Rubric chấm điểm tự động chất lượng đầu ra của AI Agent | PhucTD13 | `Open` | 0% | Đánh giá độ đầy đủ, chính xác và súc tích trên 5 file spec mẫu |
| **41** | UI/UX | Hỗ trợ Batch Processing (quét toàn bộ thư mục `input_document/` cùng lúc) | LocLTD | `Open` | 0% | Xử lý hàng loạt nhiều file spec trong một thao tác |

---

### ⚪ Tuần 4: Hoàn Thiện Web UI, Cache, Tối Ưu Bất Đồng Bộ & Đóng Gói

> **Mục tiêu:** Hoàn thiện trải nghiệm người dùng, tối ưu thời gian phản hồi bằng Async, giảm chi phí Token bằng Caching và kiểm thử đa nền tảng.

| ID | Nhóm việc | Tên công việc (Task Description) | PIC | Trạng thái | Tiến độ | Ghi chú & Kết quả cần đạt |
|:---:|:---|:---|:---:|:---:|:---:|:---|
| **42** | UI/UX | Hoàn thiện giao diện Web Demo Streamlit (hỗ trợ kéo thả file, chọn role Dev/Tester) | LoiDT7 | `Open` | 0% | UI trực quan, hiển thị song song kết quả 2 tab |
| **43** | Core | Tích hợp caching kết quả dựa trên hash nội dung file spec để tiết kiệm token API | QuangND20 | `Open` | 0% | Không gọi lại LLM nếu file .md không thay đổi nội dung |
| **44** | Core | Tối ưu hiệu năng gọi API bằng bất đồng bộ asyncio (chạy song song luồng Dev & Tester) | LoiDT7 | `Open` | 0% | Giảm 50% thời gian chờ đợi phản hồi từ LLM |
| **45** | QA | Kiểm thử chéo hệ thống trên Windows & macOS, fix bug đường dẫn và font chữ | PhucTD13 | `Open` | 0% | Đảm bảo chạy ổn định trên mọi máy của các thành viên trong team |

---

## 🎯 4. Bảng Tra Cứu Trách Nhiệm Theo Thành Viên (Quick Action Matrix)

```
NghiaNC6  : [#4 Done] [#11 Done] ──► [#23 Open] [#24 Open] ──► [#34 Open]
HoaTM1    : [#5 Done] [#12 Done] ──► [#18 Open]
LocLTD    : [#9 Done] ────────────► [#19 Open] [#25 Open] ──► [#41 Open]
DangLM4   : [#7 Done] ────────────► [#20 Open] [#29 Open] ──► [#35 Open]
SonNH183  : [#6 Done] [#16 Done] ──► [#21 Open] ────────────► [#38 Open]
HaoNX6    : [#8 Done] ────────────► [#22 Open] [#28 Open] ──► [#37 Open]
LoiDT7    : [#10 Done] [#13 Done] ─► [#26 Open] [#27 Open] ──► [#36 Open] ──► [#42 Open] [#44 Open]
PhongTT20 : [#2 Done] [#14 Done] ──► [#30 Open] ────────────► [#39 Open]
PhucTD13  : [#1 Done] [#15 Done] ──► [#31 Open] ────────────► [#40 Open] ──► [#45 Open]
QuangND20 : [#3 Done] [#17 Done] ──► [#32 Open] ────────────► [#33 Open] ──► [#43 Open]
```

---

## 💡 5. Hướng Dẫn Cập Nhật & Quản Lý Trạng Thái

Khi cập nhật tiến độ công việc hàng ngày / sau mỗi Daily Standup:
1. **Cập nhật Status**: Chuyển trạng thái giữa `Open` ⚪ ➜ `In Progress` 🟡 ➜ `Done` 🟢 ➜ `Blocked` 🔴.
2. **Cập nhật Tiến độ (%)**: Ghi rõ % hoàn thành thực tế (0% -> 25% -> 50% -> 75% -> 100%).
3. **Cập nhật Ghi chú / Link Artifact**: Đính kèm file markdown, PR hoặc kết quả output đã tạo để dễ truy vết.
4. **Cập nhật bảng Dashboard tổng quan**: Điều chỉnh lại số lượng hoàn thành và tỷ lệ % ở Mục 1.
