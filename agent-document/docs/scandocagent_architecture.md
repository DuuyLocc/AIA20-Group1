# Kiến trúc ScanDocAgent - Tuần 1

## Mục tiêu

Chốt luồng xử lý từ tài liệu Detail Design đến hai đầu ra riêng cho Developer và Tester. Tài liệu sẵn có được lập chỉ mục; file người dùng tải lên được lưu thành draft để theo dõi và gợi ý liên kết. Agent chỉ tổng hợp nội dung có trong tài liệu nguồn và các tài liệu tham chiếu đã resolve; không tự điền thông tin còn thiếu.

## Luồng dữ liệu

```mermaid
%%{init: {"flowchart": {"nodeSpacing": 55, "rankSpacing": 75}}}%%
flowchart TB
    A["Repository docs<br/>input_document, docs, common_document"] --> B["Library Indexer"]
    B --> C["SQLite Catalog<br/>documents + parsed sections"]
    D["New Markdown upload"] --> E["Input Parser<br/>UTF-8, headings, tables, links"]
    E --> F["Draft Store<br/>original file + extracted sections"]
    F --> C
    C --> G["Relationship Suggestions<br/>explicit links + shared identifiers"]
    E --> H["Context Resolver<br/>resolve references, deduplicate"]
    C --> H
    H --> I["Resolved Context<br/>spec + referenced rules"]
    I --> J["Developer Agent<br/>API, validation, business rules"]
    I --> K["Tester Agent<br/>flows, boundaries, expected results"]
    J --> L["Output Renderer<br/>metadata + Markdown"]
    K --> L
    L --> M["output/dev_summary.md"]
    L --> N["output/test_cases.md"]
```

## Trách nhiệm từng thành phần

| Thành phần | Trách nhiệm | Đầu ra |
| --- | --- | --- |
| Input Parser | Đọc UTF-8 Markdown; trích xuất heading, nội dung theo section, bảng và liên kết nội bộ; giữ lại tên file và số thứ tự section để truy vết. | Tài liệu đã parse, gồm metadata, sections, tables và references. |
| Library Indexer / Draft Store | Lập chỉ mục tài liệu hiện có; lưu file upload gốc dưới `data/uploads/` và nội dung đã parse vào SQLite với trạng thái `draft`. | Catalog tài liệu và các section có thể truy vấn lại. |
| Context Resolver | Giải quyết các đường dẫn tương đối trong mục References; nạp tài liệu common tồn tại, loại trùng và giữ nguồn gốc từng nội dung. Báo rõ liên kết không tồn tại hoặc không hợp lệ thay vì bỏ qua. | Context gồm tài liệu chính và các tài liệu tham chiếu đã resolve. |
| Relationship Finder | So khớp link Markdown và mã tài liệu giữa draft mới với catalog; lưu quan hệ dạng gợi ý để người dùng rà soát. | Danh sách tài liệu liên quan kèm căn cứ so khớp. |
| Developer Agent | Tạo bản tóm tắt phục vụ triển khai, dựa trên Context; chỉ nêu API, validation, business rules và mapping common khi có bằng chứng trong nguồn. | Nội dung Dev có trích dẫn mục hoặc mã quy tắc nguồn. |
| Tester Agent | Tạo test case từ flow, UI, validation và business rules trong Context; không suy đoán expected result chưa được đặc tả. | Danh sách test case có trích dẫn mục hoặc mã quy tắc nguồn. |
| Output Renderer | Gắn metadata nguồn và thời điểm tạo; render kết quả theo Markdown ổn định, ghi thành hai file độc lập. | `dev_summary.md` và `test_cases.md`. |

## Quy ước parse

- Giữ nguyên nội dung heading và bảng nguồn; có thể ánh xạ các heading tương đương về section chuẩn để Agent dùng nhất quán.
- Các section tối thiểu cần nhận diện: Overview, Main Flow, UI Spec, Validation Rules, Business Rules và API Specification.
- Không phụ thuộc số thứ tự heading để nhận diện section; dùng nội dung heading, hỗ trợ tên tiếng Việt và tiếng Anh.
- Link nội bộ được giữ dưới dạng đường dẫn nguồn, sau đó Context Resolver mới xử lý. Không coi đường dẫn trong Markdown là quyền đọc tùy ý ngoài thư mục tài liệu của dự án.
- Nếu thiếu section hoặc reference, ghi nhận trạng thái thiếu để đầu ra nêu rõ; không tạo nội dung thay thế.
- Quan hệ suy ra từ mã định danh hoặc tên file là gợi ý; không tự coi là reference đã được xác nhận.

## Định dạng đầu ra đã chốt

### `output/dev_summary.md`

1. Metadata: tên file nguồn, thời điểm tạo và các tài liệu tham chiếu đã dùng.
2. Overview và Main Flow.
3. UI / field specifications.
4. Validation Rules và Business Rules.
5. API: endpoint, request, response, error code/status nếu nguồn có nêu.
6. Common modules liên quan và căn cứ nguồn.
7. Điểm thiếu hoặc cần xác nhận; nếu không có dữ liệu thì ghi rõ chưa được mô tả.

### `output/test_cases.md`

1. Metadata: tên file nguồn, thời điểm tạo và các tài liệu tham chiếu đã dùng.
2. Test case chia theo Happy Path, Validation, Business/Negative và Security/Boundary khi tài liệu có quy định.
3. Bảng test case gồm `ID`, `Scenario`, `Pre-condition`, `Steps`, `Expected Result`, `Type` và `Source`.
4. Điểm thiếu hoặc cần xác nhận; không tự tạo expected result ngoài tài liệu.

Với xử lý nhiều tài liệu, mỗi tài liệu cần một thư mục đầu ra riêng theo tên file nguồn để không ghi đè kết quả của nhau.

## Quyết định tên file

Task tuần 1 của LocLTD ghi `dev_summary.md` và `test_cases.md`. Task 25 trong WBS lại ghi `output/dev_spec.md` và `output/qa_testcases.md`. Tài liệu này chọn tên của task tuần 1 làm chuẩn ban đầu; cần cập nhật WBS task 25 để thống nhất trước khi triển khai exporter.

## Phạm vi so với prototype hiện tại

`agent-document/agent.py` hiện đọc một file hoặc ghép nội dung nhiều file Markdown vào một ngữ cảnh hỏi-đáp Gemini. Parser có cấu trúc, Context Resolver, hai vai trò Dev/Tester và renderer hai file ở trên là kiến trúc mục tiêu, chưa phải chức năng đã triển khai.
