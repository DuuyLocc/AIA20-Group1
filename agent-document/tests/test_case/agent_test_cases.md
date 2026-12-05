# Agent Document - Test Cases

## Phạm vi kiểm thử

- Bộ test tương thích CLI, parser, resolver, pipeline và storage đều nằm trong `tests/`.
- Chạy toàn bộ suite từ thư mục `agent-document` bằng lệnh:
  ```cmd
  py -m unittest discover -s tests -v
  ```
- Các test gọi Gemini đều mock client; không cần API key và không gửi request ra ngoài.
- Kiểm thử tích hợp với Gemini thật chưa nằm trong phạm vi tài liệu này.

## Danh sách test case

| ID | Test case / Hàm kiểm thử | Tiền điều kiện & bước thực hiện | Kết quả mong đợi |
| :--- | :--- | :--- | :--- |
| TC-LOAD-01 | `test_loads_repository_auth_document` | Nạp `docs/design_auth_01.md` mặc định trong repository. | Nội dung Detail Design và mã `AUTH_01` có trong kết quả. |
| TC-LOAD-02 | `test_loads_repository_sample_document` | Nạp `docs/sample_doc.md` trong repository. | Nội dung tài liệu mẫu, gồm phần giới thiệu và chính sách hoàn tiền, có trong kết quả. |
| TC-LOAD-03 | `test_loads_single_markdown_file_with_source_markers` | Tạo và nạp một file `.md`. | Nội dung được giữ nguyên và được bao bởi marker bắt đầu/kết thúc chứa tên file. |
| TC-LOAD-04 | `test_loads_nested_markdown_files_in_sorted_order_only` | Tạo các file `.md` ở thư mục gốc và thư mục con cùng một file `.txt`; nạp thư mục gốc. | Các file Markdown được ghép theo thứ tự tên, gồm cả thư mục con; file `.txt` bị bỏ qua. |
| TC-LOAD-05 | `test_missing_path_raises_file_not_found` | Nạp một đường dẫn không tồn tại. | Hàm báo `FileNotFoundError`. |
| TC-LOAD-06 | `test_non_markdown_file_is_rejected` | Nạp một file có phần mở rộng `.txt`. | Hàm báo `ValueError`. |
| TC-LOAD-07 | `test_empty_directory_is_rejected` | Nạp thư mục không có file Markdown. | Hàm báo `ValueError`. |
| TC-CLI-01 | `test_cli_defaults_to_repository_auth_document` | Chạy CLI không truyền `--file`, mock hàm chạy agent. | CLI truyền `docs/design_auth_01.md` làm nguồn mặc định. |
| TC-CLI-02 | `test_cli_accepts_selected_file_argument` | Chạy CLI với một đường dẫn `--file`. | CLI truyền đúng một đường dẫn được chọn cho agent. |
| TC-AGENT-01 | `test_system_instruction_contains_source_and_grounding_rule` | Tạo system instruction với nội dung nguồn mẫu. | Instruction chứa nội dung nguồn và quy tắc chỉ trả lời dựa trên tài liệu. |
| TC-AGENT-02 | `test_single_question_uses_mocked_gemini_client` | Nạp file tạm, đặt key giả và chạy chế độ một câu hỏi với Gemini client được mock. | Client nhận model mặc định và đúng câu hỏi; câu trả lời mock được in ra. Không có request thật. |
| TC-AGENT-03 | `test_interactive_chat_uses_mocked_gemini_client` | Nạp file tạm, mock input người dùng và Gemini chat; gửi một câu hỏi rồi thoát. | Chat client nhận câu hỏi; câu trả lời mock được in ra. Không có request thật. |
| TC-AGENT-04 | `test_loads_env_file_relative_to_agent_script` | Gọi cấu hình API key với loader `.env` được mock. | `.env` được chọn từ `scandoc_agent/config.py` qua `ENV_FILE`. |
| TC-CLI-03 | `test_missing_api_key_prints_utf8_error_and_exits_cleanly` | Chạy CLI với API key rỗng và stdout giả lập encoding `cp1252`. | Thông báo tiếng Việt được ghi UTF-8 và chương trình thoát với mã `1`, không phát sinh `UnicodeEncodeError`. |
| TC-PARSER-01 | `test_extracts_headings_tables_and_local_markdown_links` | Parse Markdown có heading, bảng, link nội bộ, link web và code fence. | Trích xuất heading/bảng/link `.md`; bỏ qua link trong code fence và link web. |
| TC-PARSER-02 | `test_rejects_empty_markdown` | Parse nội dung Markdown rỗng. | Hàm báo `ValueError`. |
| TC-REF-01 | `test_resolves_auth03_and_its_referenced_documents` | Resolve references của AUTH_03 trong repository. | Nạp đủ 5 tài liệu tham chiếu và không báo link thiếu. |
| TC-REF-02 | `test_resolves_project_references_and_reports_missing_files` | Resolve một link common tồn tại và một link không tồn tại trong fixture. | Nạp link hợp lệ và liệt kê rõ link thiếu. |
| TC-REF-03 | `test_does_not_read_paths_outside_project_roots` | Resolve link trỏ ra ngoài thư mục tài liệu dự án. | Không đọc file ngoài project roots và báo target chưa resolve. |
| TC-PIPE-01 | `test_generates_only_selected_role_and_renders_metadata` | Chạy pipeline với role Developer được chọn và generator giả lập. | Chỉ gọi role đã chọn; output có metadata nguồn và nội dung sinh. |
| TC-PIPE-02 | `test_requires_at_least_one_role` | Gọi pipeline không chọn role nào. | Hàm báo `ValueError`. |
| TC-STORE-01 | `test_indexes_repository_and_saves_upload_with_related_links` | Tạo tài liệu fixture, index repository và lưu upload có link/định danh liên quan. | Draft được lưu, upload trùng được nhận diện và quan hệ tài liệu được ghi nhận. |
| TC-STORE-02 | `test_rejects_non_markdown_upload` | Lưu upload có phần mở rộng `.txt`. | Store báo `ValueError`. |
