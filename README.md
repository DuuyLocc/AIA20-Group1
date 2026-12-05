# ScanDocAgent

ScanDocAgent nhận file mô tả logic `.md`/`.txt`, tổng hợp cùng tài liệu sản phẩm
trong repository bằng Gemini, tạo output Markdown cho PM, BA, Developer, Tester
và cung cấp chat hỏi đáp riêng theo từng output.

## Cấu trúc

```text
agent-document/
├── pyproject.toml               # Editable Python package configuration
├── requirements.txt             # Runtime dependencies
├── app.py                       # Streamlit web demo
├── agent.py                     # CLI tương thích với prototype
├── src/
│   └── scandoc_agent/
│       ├── __init__.py
│       ├── cli.py               # CLI entry point
│       ├── config.py            # Cấu hình model và API key
│       ├── context_resolver.py  # Resolve tài liệu tham chiếu an toàn
│       ├── chunking.py          # Chunk Markdown theo cấu trúc, overlap và bảng
│       ├── gemini_client.py     # Adapter Gemini
│       ├── markdown_parser.py   # Parse heading, bảng, link và đọc file
│       ├── output.py            # Render Markdown có metadata
│       ├── pipeline.py          # Điều phối các vai trò được chọn
│       ├── prompts.py           # Prompt theo role, chat và research
│       ├── retrieval.py          # Tìm kiếm section bằng BM25
│       └── storage.py           # SQLite catalog, draft uploads và liên kết
├── tests/                       # Test CLI, parser, resolver, database và pipeline
├── docs/                        # Workshop notes và hướng dẫn
└── template/                    # Markdown templates
```

## Cài đặt (Windows PowerShell)

```powershell
Set-Location agent-document
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m pip install -e .
Copy-Item .env.example .env
```

`pip install -e .` cài package từ `src/` ở chế độ editable để app, CLI và test
đều import cùng một bản source.

Mở `.env`, thay placeholder bằng Gemini API key lấy từ
[Google AI Studio](https://aistudio.google.com/apikey). Không commit `.env` hoặc
chia sẻ API key. Khởi động lại Streamlit sau khi thay key để tiến trình nạp cấu
hình mới.

## Chạy giao diện web

```powershell
Set-Location agent-document
python -m streamlit run app.py --server.address 127.0.0.1
```

Trong trình duyệt:

1. Tải lên tối đa 3 file UTF-8 `.md`/`.txt` trong một batch; UI tự hạ giới hạn
   theo RPM model và số role đã chọn.
2. Tùy chọn tải conversation log `.md` đã xuất ở ô riêng để dùng làm context bổ
   sung. Khi kèm log, chỉ phân tích một DD mỗi lượt; DD gốc không bị thay đổi.
   Phát biểu User được dùng làm thông tin đối chiếu; câu trả lời Assistant và
   Gemini research được đánh dấu chưa xác minh.
3. Chọn một hoặc nhiều role: PM, BA, Developer, Tester; chọn Gemini model.
4. Chọn **Phân tích file**. Agent dùng file upload cùng Markdown trong
   `input_document/`, `common_document/`, `common_docs/` và `docs/` để tạo output.
5. Mỗi file tạo một tab riêng; bên trong có output và chat riêng theo từng role.
   Đổi file/output sẽ không dùng chung lịch sử hội thoại.
6. Tải output Markdown: `pm_analysis.md`, `ba_analysis.md`, `dev_summary.md`,
   `test_cases.md`.
7. Chat ưu tiên nội dung output và nguồn repository. Khi không đủ căn cứ, app hỏi
   trước khi gửi câu hỏi sang Gemini research. Chỉ câu hỏi được gửi; nội dung file
   nguồn/output không được gửi trong bước research. Gợi ý được đánh dấu là chưa
   xác nhận bởi tài liệu nội bộ và không phải kết quả tìm kiếm web. Mỗi chat có
   nút tải conversation log Markdown riêng; tên file log có prefix tên DD và
   timestamp dùng chung giữa các role thuộc cùng một DD.

Search nội bộ chia section Markdown thành chunk có giới hạn token dùng chung
giữa BM25 và ChromaDB. Văn bản xuôi có overlap, bảng dài được chia theo nhóm
hàng và lặp header; heading cha được đưa vào enriched embedding để giữ ngữ cảnh.
BM25 tính tần suất từ, độ phổ biến trong corpus và độ dài chunk, đồng thời tăng
trọng số tiêu đề. App loại chunk khớp dưới một nửa số từ khóa truy vấn để giảm
kết quả yếu; kết quả vẫn kèm tên file và heading làm căn cứ.
Khi chat, output đang mở cũng được đưa vào tập search như một nguồn riêng
(Tester dùng `test_cases.md`); nhờ vậy câu hỏi về test case/output có thể được
truy xuất trực tiếp, đồng thời vẫn ưu tiên đối chiếu tài liệu nguồn nghiệp vụ.
Chroma metadata lưu nguồn, `doc_kind`, role, workspace, đường dẫn heading,
chunk index, link Markdown và mã nghiệp vụ; search hỗ trợ pre-filter các trường
này. Hybrid dùng candidate pool tối thiểu 15 mỗi nhánh trước RRF, tự lấy thêm
kết quả một hop từ file được link trong top hit, và xóa chunk cũ khi re-index
nội dung/tập nguồn thay đổi.
Với yêu cầu đếm test case, tool đếm theo cột `Type` trên toàn bộ bảng và trả
thêm breakdown; nếu hiểu “abnormal” là mọi nhóm ngoài `Happy Path`, câu trả lời
nêu rõ cách tính và những nhóm được tính thay vì khẳng định đó là định nghĩa
nghiệp vụ chính thức. Câu hỏi đếm abnormal của Tester được trả từ thống kê cục
bộ sau lần gọi Gemini đầu tiên; nếu Gemini lặp yêu cầu function call ở các câu
hỏi khác, chat chuyển về nhánh hỏi consent thay vì hiện lỗi vòng lặp.

Chat và research chạy nền để không khóa hay làm tối giao diện; trạng thái hiển thị
mô tả tác vụ cùng số giây đã chạy. Trong lúc phân tích file hoặc quét lại thư
viện, giao diện cũng hiển thị mô tả và thời gian. Hai nút mũi tên nổi ở góc dưới
phải giúp cuộn nhanh lên đầu hoặc xuống cuối trang.

Workspaces và chat history được giữ trong Streamlit session để chuyển qua lại giữa
các file/output; kết thúc session sẽ xóa history trong bộ nhớ. Output và chat log
có thể tải xuống dưới dạng Markdown.

Quota theo cấu hình model được giới hạn trong tiến trình app hiện tại (rolling
24 giờ và một phút). Giới hạn này không thay thế quota phía Google và được reset
khi app process khởi động lại.
Các lỗi Gemini `503 UNAVAILABLE` được thử lại tối đa hai lần; nếu model vẫn quá
tải, app hiển thị thông báo hướng dẫn thay vì nội dung lỗi thô từ API.

Database SQLite và file upload nằm trong `agent-document/data/`, được Git ignore.
Chọn **Quét lại tài liệu trong repo** để cập nhật catalog.

Bộ tài liệu mẫu social network (bao gồm login/register/forgot password hiện có)
nằm trong `input_document/` và `common_document/`. Các đặc tả mới có trạng thái
workshop sample; cần PM/BA xác nhận trước khi dùng như yêu cầu production.

## Chạy CLI hỏi đáp

```powershell
Set-Location agent-document
python agent.py --file ..\input_document\design_auth_03.md --question "Endpoint đăng ký là gì?"
```

Bỏ `--question` để dùng chế độ chat tương tác. Có thể chọn model bằng
`--model <model-name>`.

## Kiểm thử

Các test mock Gemini API nên không cần API key và không gửi nội dung tài liệu ra ngoài:

```powershell
Set-Location agent-document
python -m unittest discover -s tests -v
```

Các bài kiểm thử mock Gemini API nên không cần API key và không gửi nội dung tài liệu ra ngoài.
Chi tiết từng test case: [`tests/test_case/agent_test_cases.md`](tests/test_case/agent_test_cases.md).

## Templates

- [`template/test_case_template.md`](template/test_case_template.md): mẫu mô tả test case.
- [`template/common_document_template.md`](template/common_document_template.md): mẫu tài liệu common module.
- [`template/business_document_template.md`](template/business_document_template.md): mẫu tài liệu nghiệp vụ / Detail Design.
- [`template/pm_analysis_template.md`](template/pm_analysis_template.md): cấu trúc output cho PM.
- [`template/ba_analysis_template.md`](template/ba_analysis_template.md): cấu trúc output cho BA.
- [`template/dev_summary_template.md`](template/dev_summary_template.md): schema Markdown cho đầu ra Developer.
- [`template/test_cases_output_template.md`](template/test_cases_output_template.md): schema Markdown cho đầu ra Tester.

## Week 1 Deliverables

- [AUTH_01/AUTH_02/AUTH_03 error-code mapping](docs/week1_auth_error_code_mapping.md)
- [Agent input/output mapping](docs/week1_agent_input_output_mapping.md)
- [Common rules for developers](docs/week1_common_rules_for_developer.md)
- [Developer checklist](docs/week1_developer_checklist.md)
- [Tester checklist](docs/week1_tester_checklist.md)
- [Prompt and context-injection design](docs/week1_prompt_context_injection.md)
- [Markdown parser research](docs/week1_markdown_parser_research.md)
- [UI wireframe](docs/week1_ui_wireframe.md) and [result component specification](docs/week1_ui_component_spec.md)
- [Five-slide presentation outline](docs/week1_presentation_outline.md)

## Week 2

- [Workshop 2 feature gap review and TODO checklist](docs/week2_todo.md)
- Social network sample: [product overview](../input_document/social_network_overview.md),
  [profile/social graph](../input_document/design_profile_social_graph.md),
  [feed](../input_document/design_social_feed.md),
  [messaging/notifications](../input_document/design_messaging_notifications.md),
  [search/groups/safety](../input_document/design_search_groups_safety.md), and
  [shared domain/sample data](../common_document/6_social_network_domain_model.md)
