# Đặc tả Kỹ thuật Nâng cấp Kiến trúc RAG & Pipeline Phân tích — ScanDocAgent (`cdck`)

> **Trạng thái đối chiếu với runtime:** Đây là đặc tả mục tiêu, không phải mô tả đầy đủ hành vi đang chạy. Các mục “Cơ chế hiện tại & Hạn chế” bên dưới ghi nhận baseline trước đợt nâng cấp. Hiện đã có chunker dùng chung cho BM25/ChromaDB (mặc định 450 tokens, overlap 60 tokens, lặp header bảng), metadata filters, candidate pool Hybrid tối thiểu 15 và mở rộng liên kết Markdown một hop. Các phần còn thiếu hoặc chỉ triển khai một phần gồm parser heading `h4..h6`/code-block-aware chunking/chat-speaker chunking, đồ thị đa hop và trích xuất inline path/anchor/code, embedding namespace + batching, RRF theo `chunk_id`, reranker, context budgeter và evaluation harness. Chi tiết runtime và thao tác vận hành xem [kiến trúc thực tế](./system_architecture_and_runtime.md) và [runbook](./environment_and_deployment_runbook.md).

Tài liệu đặc tả các nâng cấp kỹ thuật cốt lõi cho pipeline xử lý tài liệu, lập chỉ mục vector, liên kết đồ thị liên tài liệu, truy xuất lai (Hybrid Retrieval), kiểm soát ngân sách ngữ cảnh và đánh giá tự động trong `agent-document/src/scandoc_agent/`.

```mermaid
flowchart LR
    Ingest["Input Markdown (.md / .txt)"] --> Parse["Block State Machine Parser (h1..h6)"]
    Parse --> Chunk["Content-Aware Chunker (350-450 tokens)"]
    Parse --> Graph["Cross-Doc Graph (BFS max_depth=2)"]
    Chunk --> Embed["Namespaced Embedder (Backend/Model/Dim)"]
    Graph --> SQLite["DraftDocumentStore (SQLite Graph)"]
    Graph --> Meta["Graph-Enriched Chunk Metadata"]
    Meta --> Embed
    Embed --> Chroma["ChromaDB Namespaced Collection + Pruning"]
    Query["User Query + Optional Tool Filters"] --> Stage1["Stage 1: BM25 + Vector (top_n=20)"]
    Stage1 --> RRF["RRF Fusion (key: chunk_id)"]
    RRF --> Hop["Stage 2: Graph Hop Expansion"]
    SQLite --> Hop
    Hop --> Rerank["Stage 3: Reranker + Sibling Stitch"]
    Rerank --> Budget["Context Budgeter / Tool Response"]
    Budget --> Guard["ChatDecision JSON + Source Validator"]
```

---

## 1. Nâng cấp Pipeline Chunking & Overlap theo cấu trúc và loại nội dung

### 1.1. Cơ chế hiện tại & Hạn chế

1. **Độ sâu heading lệch pha giữa parser và extractor**:
   - `markdown_parser.py` định nghĩa `_HEADING_RE = re.compile(r"^(#{1,3})[ \t]+(.+?)\s*#*\s*$")`, chỉ tách `MarkdownSection` cho heading cấp `h1..h3`. Mọi heading `h4..h6` (ví dụ `#### 1. Kiểm thử Biên...` trong chat log `output-agent-scan/auth-01-d80adf9c_tester_chat_log.md`) không tạo thành section riêng.
   - Ngược lại, `_extract_direct_excerpt()` (`vector_store_chroma.py`) và `_direct_section_content()` (`retrieval.py`) dùng `_HEADING_RE = re.compile(r"^(#{1,6})[ \t]+")` và dừng đọc (`break`) khi gặp bất kỳ heading nào có độ sâu lớn hơn `section_level` (nếu không phải `chat_log`). Hệ quả là nội dung nằm dưới `h4..h6` bên trong một section `h3` vừa không được tách section ở parser, vừa bị cắt bỏ khỏi excerpt index.
2. **Cắt cứng 1 section = 1 chunk theo độ dài ký tự**:
   - `ChromaVectorStore.index_references()` (`vector_store_chroma.py`, với `chunk_id = f"{doc_hash}_sec_{ordinal}"`) và `_bm25_search_matches()` (`retrieval.py`, lưu tuple `(source, section, excerpt, tokens)`) đều chỉ tạo đúng 1 chunk cho mỗi `MarkdownSection` rồi cắt cứng `[:1600]` ký tự; với `chat_log`, tách theo `re.split(r"\n(?=## User)", reference.content)` và cũng cắt `turn[:1600].strip()`.
   - `build_enriched_section_text()` (`embeddings.py`) tiếp tục cắt `content.strip()[:1800]`, còn `_embed_with_hf_transformers()` (`embeddings.py`) đặt `max_length=512` và `truncation=True`. Các bảng dài, danh sách nhiều quy tắc (`BR-01..BR-09`), payload JSON hoặc lượt hội thoại kèm `Gemini research suggestion (chưa xác minh)` vượt 1600 ký tự hoặc 512 token bị mất phần đuôi.
3. **Xung đột định danh khi chia nhỏ section (Dedup & RRF Collision)**:
   - `ChromaVectorStore.search()` (`vector_store_chroma.py`) lọc trùng bằng `dedup_key = (source_name.casefold(), section_name.casefold())`.
   - `_hybrid_rrf_matches()` (`retrieval.py`) cộng dồn điểm và lưu payload theo `key = (item["source"].casefold(), item["section"].casefold())`.
   - Nếu tách 1 section thành nhiều sub-chunk cùng giữ tên `section`, chỉ sub-chunk đầu tiên được giữ lại trong `ChromaVectorStore.search()` và các sub-chunk bị gộp/đè nhầm khi tính RRF. Ngoài ra, trong `chat_log`, `turn_title = f"Lượt hỏi: {user_q[:60]}"` sẽ đụng khóa nếu hai lượt hỏi của user có cùng 60 ký tự đầu.

### 1.2. Logic xử lý & Thuật toán mục tiêu

1. **Heading `h1..h6` và Block State Machine (`markdown_parser.py`)**:
   - Mở rộng `_HEADING_RE` lên `r"^(#{1,6})[ \t]+(.+?)\s*#*\s*$"` và duy trì `heading_stack` để dựng `section_path` phân cấp (ví dụ `"5. Xử lý ngoại lệ > BR-02"`).
   - Quét từng dòng trong phạm vi mỗi section qua state machine để phân loại thành danh sách `DocumentBlock`:
     - `code_block`: kích hoạt khi dòng bắt đầu bằng fence ` ``` ` hoặc `~~~` (lưu `fence_char` và độ dài `fence_len >= 3`; chỉ đóng khi gặp fence cùng loại có độ dài `>= fence_len` và không còn nội dung sau fence).
     - `markdown_table`: kích hoạt khi `_is_table_line(line)` và dòng kế tiếp khớp `_is_table_separator(...)`, gom trọn `headers`, `separator_line`, và các `rows`.
     - `chat_turn`: kích hoạt với tài liệu `doc_kind == "chat_log"`, nhóm theo ranh giới `## User` và tách nhãn speaker (`User`, `Assistant`, `Gemini research suggestion (chưa xác minh)` theo `output.py:render_chat_log`).
     - `prose`: các đoạn văn bản, block quote, hoặc danh sách nghiệp vụ (`* **BR-xx...**`, danh sách đánh số).
2. **Đếm token & Cắt đệ quy theo loại block**:
   - Dùng `tiktoken` (encoding `cl100k_base`, đã có trong `requirements.txt` và `embeddings.py`; fallback sang `max(1, int(len(text.split()) * 1.35))` nếu thiếu `tiktoken`) và giới hạn mỗi child chunk ở **350–450 tokens** (chừa khoảng trống cho header `build_enriched_section_text` để tổng token không vượt ngưỡng `512` của HF Transformers).
   - **Block `prose` / Business Rules**: chia đệ quy theo thứ tự ưu tiên phân tách `["\n\n", "\n* ", "\n- ", "\n", ". ", " "]` với độ phủ **overlap 10–15% (50–70 tokens)**. Ưu tiên giữ nguyên vẹn từng bullet `BR-xx` để không tách rời mã quy tắc khỏi điều kiện áp dụng.
   - **Block `markdown_table` (Table Row-Group Chunking)**: không cắt ngang ô/hàng bằng splitter ký tự. Giữ dòng `headers` + dòng separator (`| :--- | ... |`) làm prefix bắt buộc cho **mọi** chunk bảng; ghép từng nhóm hàng liên tiếp đến khi đạt ngưỡng token (`<= 420` tokens) rồi mở chunk mới kèm lặp lại `headers` + separator. Nếu 1 hàng đơn lẻ vượt ngưỡng (như hàng bảng dài trong `test_cases.md`), chia nhỏ nội dung hàng đó nhưng vẫn giữ cột khóa đầu tiên (ví dụ `ID`) và `headers`.
   - **Block `code_block`**: giữ nguyên toàn khối nếu `<= 450` tokens; nếu vượt ngưỡng (class Java trong `common_document/*.md` hoặc JSON mẫu dài), chia theo ranh giới dòng trống / khai báo hàm và tự động bọc lại fence mở/đóng ` ```lang ... ``` ` ở từng sub-chunk.
   - **Block `chat_turn` (Chat Turn Windowing)**: trích phần `## User` + nội dung câu hỏi làm context header cố định lặp lại ở đầu mọi sub-chunk thuộc lượt hỏi đó. Phân tách phần `Assistant` và `Gemini research suggestion (chưa xác minh)` thành các sub-chunk có metadata `speaker_role` riêng để bảo toàn quy tắc đối chiếu của `prompts.py`.
3. **Parent-Child Mapping & Unique `chunk_id`**:
   - Mỗi `MarkdownSection` (hoặc `ChatTurn`) là một **Parent** (`parent_id = f"{doc_hash}_sec_{ordinal}"` hoặc `f"{doc_hash}_turn_{turn_idx}"`).
   - Mỗi mảnh sinh ra từ block bên trong parent là một **Child Chunk** với khóa duy nhất `chunk_id = f"{parent_id}_c{chunk_index}"`.
   - Cập nhật `ChromaVectorStore.search()` và `_hybrid_rrf_matches()` dùng khóa `chunk_id` (hoặc `(source.casefold(), section.casefold(), chunk_id)`) ở tầng tính điểm và lọc trùng; chỉ thực hiện nhóm/chặn lặp tối đa `max_chunks_per_parent` sau khi đã xếp hạng xong.

### 1.3. Metadata / Interface / Luồng dữ liệu

| Trường | Kiểu | Mô tả |
| :--- | :--- | :--- |
| `chunk_id` | `str` | Khóa định danh duy nhất `{doc_hash}_{sec|turn}_{ordinal}_c{chunk_index}` |
| `parent_id` | `str` | Khóa của section/turn cha để stitch ngữ cảnh hoặc lấy toàn văn section |
| `doc_hash` | `str` | Hash nội dung tài liệu nguồn (12 hex đầu SHA-256) |
| `source_name` / `source_path` | `str` | Tên file và đường dẫn tương đối chuẩn hóa POSIX |
| `section` / `section_path` | `str` | Tiêu đề section trực tiếp và breadcrumb `"H1 > H2 > H3"` |
| `block_type` | `str` | `"prose" \| "markdown_table" \| "code_block" \| "chat_turn"` |
| `chunk_index` / `total_chunks` | `int` | Vị trí tương đối trong parent phục vụ mở rộng sibling chunk |
| `token_count` | `int` | Số token đo bởi tokenizer để kiểm soát budget và ngưỡng embedding |

### 1.4. Các trường hợp biên (Edge Cases)

- **Tài liệu không có heading hoặc có preamble trước `h1`**: `save_upload()` chấp nhận cả `.txt` và `.md`. Nếu `parse_markdown()` gặp nội dung nằm trước heading đầu tiên hoặc file không có heading nào, tạo synthetic section `(level=0, title=Path(source_name).stem, line_number=1)` để không bị bỏ sót 100% nội dung khi index.
- **Section cha chỉ chứa tiêu đề dẫn và chuyển ngay xuống sub-heading**: khi `_HEADING_RE` nhận `h1..h6`, các sub-heading `h4..h6` trở thành node độc lập mang `section_path` từ cha, loại bỏ trường hợp bị `break` làm mất nội dung.
- **Fence lồng fence**: state machine so sánh đúng ký tự fence và `len(fence) >= open_len`, tránh đóng sớm khi tài liệu hướng dẫn chứa cặp dấu backtick lồng bên trong.
- **Bảng thiếu dấu `|` cuối dòng hoặc chứa `<br>`**: chuẩn hóa nhẹ từng dòng bảng khi parse (tương tự `normalize_markdown_output` trong `output.py`) trước khi tách cột để không làm gãy cấu trúc header.

---

## 2. Xử lý liên kết chéo tài liệu (Cross-Document Graph & Link-Aware Retrieval)

### 2.1. Cơ chế hiện tại & Hạn chế

1. **Bỏ sót liên kết dạng inline backtick, anchor và mã nghiệp vụ**:
   - `_LINK_RE = re.compile(r"(?<!!)\[([^\]]+)\]\(([^)]+)\)")` trong `markdown_parser.py` chỉ bắt link Markdown chuẩn `[label](path.md)`.
   - Các tham chiếu viết dưới dạng inline code như `` `common_document/1_standard_api_response_pagination.md` `` (dòng 36 trong `input_document/design_social_feed.md`) hoặc `` `common_document/3_security_jwt_session_management.md` `` (dòng 26 trong `common_document/6_social_network_domain_model.md`) không được nhận diện.
   - `_reference_target()` (`markdown_parser.py`) dùng `urlsplit(target)` và chỉ kiểm tra/trả về `parsed.path` (bỏ qua `parsed.fragment`), trong khi `parse_markdown()` lưu nguyên văn chuỗi `target` vào `MarkdownReference.target` — dẫn đến khi link có kèm `#anchor`, `resolve_references()` (`context_resolver.py`) gọi `Path(target)` nguyên chuỗi chứa `#anchor` sẽ không khớp được file thật trên đĩa.
2. **Resolver chỉ chạy 1-hop và lệch `allowed_roots`**:
   - `resolve_references()` (`context_resolver.py`) chỉ phân giải danh sách `MarkdownReference` cấp 1 và giới hạn `allowed_roots` ở `common_document` và `input_document`, trong khi `load_repository_references()` đọc cả 4 thư mục `input_document`, `common_document`, `common_docs`, `docs`.
   - Khi chạy qua UI (`_run_analysis_batch` trong `app.py`), toàn bộ `load_repository_references()` được đưa thẳng vào `ws_references` mà không phân biệt đâu là tài liệu liên kết trực tiếp, đâu là tài liệu không liên quan.
3. **Đồ thị SQLite bị cô lập khỏi Retrieval và Pipeline**:
   - `DraftDocumentStore` (`storage.py`) đã xây dựng bảng `document_links` (`match_kind IN ('markdown_link', 'shared_identifier')`), trích mã bằng `_DOCUMENT_CODE_RE = re.compile(r"\b[A-Z][A-Z0-9]{1,9}_\d{2,4}\b")`, và cung cấp hàm `related_documents(document_id)`.
   - Tuy nhiên, `pipeline.py`, `retrieval.py`, `vector_store_chroma.py`, và `gemini_client.py` hiện không hề gọi `DraftDocumentStore.related_documents()` hay đọc `document_links` trong quá trình lập chỉ mục hoặc trả lời câu hỏi.

### 2.2. Logic xử lý & Thuật toán mục tiêu

Nguyên tắc cốt lõi: **không gộp nội dung nhiều file vào chung một chunk vector** (tránh làm loãng vector ngữ nghĩa và sai lệch kiểm định nguồn `_validate_decision_sources`). Thay vào đó, xây dựng đồ thị tài liệu tách biệt và thực hiện truy xuất nhận biết đồ thị (Graph-Aware Retrieval) gồm 4 bước:

```mermaid
flowchart TD
    Doc["Source Document Chunk"] --> Extract["Extract Links, Inline Paths, Anchors, Codes"]
    Extract --> BFS["Bounded BFS Resolver (max_depth=2, _is_within)"]
    BFS --> GraphStore["SQLite document_links (directed + weighted)"]
    GraphStore --> Tag["Enrich Chunk Metadata (doc_code, linked_sources, hop_depth)"]
    Tag --> Step1["Step 1: Hybrid Retrieve on Query"]
    Step1 --> Detect{"Has linked_sources or referenced_codes?"}
    Detect -- "Yes" --> Step2["Step 2: Filtered Search on Linked Target Docs"]
    Detect -- "No" --> Merge["Proceed to Reranker"]
    Step2 --> Merge
```

1. **Multi-Pattern Reference Extraction (`markdown_parser.py` & `storage.py`)**:
   - Giữ `_LINK_RE` cho Markdown link và bổ sung trích xuất `anchor = parsed.fragment or None`.
   - Thêm regex phát hiện inline relative path ngoài fenced code block: khớp các chuỗi `.md` dạng `` `?(?:[.\w/-]+/)?[\w.-]+\.md(?:#[\w-]+)?`? `` để bắt các tham chiếu như `common_document/1_standard_api_response_pagination.md`.
   - Phân tách 3 nhóm định danh kỹ thuật:
     - `doc_code`: mã tài liệu/chức năng (`AUTH_01`, `SOCIAL_02`, khớp `[A-Z][A-Z0-9]{1,9}_\d{2}` khi đứng độc lập hoặc trong bảng thông tin tài liệu).
     - `error_code`: mã lỗi hệ thống/nghiệp vụ (`AUTH_001..AUTH_010`, `REQ_400`, `SYS_500`).
     - `rule_id`: mã quy tắc nội bộ (`BR-\d{1,3}`), gắn phạm vi theo `(doc_code, rule_id)` thay vì nối cạnh bừa bãi giữa mọi file cùng có `BR-01`.
2. **Bounded BFS Multi-Hop Resolver (`context_resolver.py`)**:
   - Đồng bộ `allowed_roots` với `load_repository_references()` (`input_document`, `common_document`, `common_docs`, `docs`).
   - Triển khai hàng đợi BFS xuất phát từ tài liệu chính với `max_depth = 2`, `max_nodes = 20`:
     - Duy trì `visited_paths` theo đường dẫn chuẩn hóa để chống lặp vô hạn (ví dụ `design_auth_01.md` $\leftrightarrow$ `design_auth_02.md`).
     - Mọi ứng viên đường dẫn đều phải vượt qua `_is_within(candidate, allowed_roots)` (từ chối đường dẫn tuyệt đối và path traversal).
     - Gắn trọng số cạnh: `markdown_link` (1.0) > `inline_path` (0.9) > `doc_code_ref` (0.8) > `shared_error_code` (0.5).
3. **Graph-Enriched Chunk Metadata**:
   - Đưa metadata liên kết xuống từng chunk trong `ChromaVectorStore` và bộ chỉ mục BM25 dưới dạng kiểu vô hướng tương thích ChromaDB:
     - `doc_code`: mã chức năng của tài liệu sở hữu chunk (ví dụ `"AUTH_01"`, `"COMMON_02"`).
     - `linked_sources`: danh sách CSV các file đích cấp 1 mà chunk hoặc tài liệu trỏ tới (ví dụ `"design_auth_02.md,2_global_exception_handling_error_codes.md"`).
     - `referenced_codes`: các mã `AUTH_xxx`, `SOCIAL_xx`, `BR-xx` xuất hiện trực tiếp trong đoạn văn bản của chunk.
     - `hop_depth`: `0` (tài liệu chính đang phân tích), `1` (tham chiếu trực tiếp), `2` (tham chiếu bắc cầu).
4. **Graph-Aware Query Expansion (2-Step Retrieval)**:
   - **Bước 1**: Truy xuất tập ứng viên ban đầu bằng Hybrid Search (BM25 + Vector).
   - **Bước 2**: Kiểm tra các chunk đạt top-M: nếu chunk nhắc tới `referenced_codes` (ví dụ `AUTH_006`, `AUTH_010`) hoặc `linked_sources` (ví dụ `1_standard_api_response_pagination.md`) mà câu hỏi cần định nghĩa/cấu trúc chi tiết từ module đích (hoặc từ `anchor`), hệ thống chạy truy vấn phụ nhắm trực tiếp vào tập `linked_sources` (lọc `source_name` / `doc_kind == "common"` trong ChromaDB + BM25) và lấy thêm tối đa `2–3` chunk định nghĩa đưa vào vòng Rerank.

### 2.3. Metadata / Interface / Luồng dữ liệu

- Mở rộng `MarkdownReference`: bổ sung trường `anchor: str | None = None` và `ref_kind: str = "markdown_link"` (`"markdown_link" | "inline_path" | "code_ref"`).
- Mở rộng `ResolvedReference`: bổ sung `hop_depth: int = 0` và `doc_code: str | None = None` để tầng `pipeline.py` và `prompts.py` phân biệt tài liệu hop-1 bắt buộc với tài liệu repo nền.
- Mở rộng `document_links` trong `storage.py`: cập nhật `CHECK (match_kind IN ('markdown_link', 'inline_path', 'shared_identifier'))` và bổ sung cột `anchor TEXT` / `weight REAL` (migration an toàn khi bảng cũ đã tồn tại).

### 2.4. Các trường hợp biên (Edge Cases)

- **Chu trình tham chiếu A $\leftrightarrow$ B**: `design_auth_01.md` liên kết `design_auth_02.md` và ngược lại; `visited_paths` đảm bảo mỗi file chỉ được duyệt và giữ ở `hop_depth` nhỏ nhất.
- **Mã lỗi dùng chung làm nhiễu đồ thị (Hub Explosion)**: các mã như `SYS_500`, `REQ_400` xuất hiện trong hầu hết file `design_*.md` và `common_document/2_global_exception_handling_error_codes.md`. Thuật toán nối cạnh `shared_identifier` phải ưu tiên liên kết tới node định nghĩa gốc (thư mục `common_document` hoặc file chứa block `enum` / `ErrorCode`) thay vì nối chéo toàn bộ các file feature (`AUTH_01` sang `SOCIAL_02`).
- **Tài liệu upload mới chưa tồn tại trong `input_document/`**: khi chạy từ UI, file upload được `DraftDocumentStore.save_upload()` lưu ở `agent-document/data/uploads/` với `source_key = f"upload:{content_hash}"`; resolver cần tra cứu thêm trên `uploaded_documents` và ánh xạ tên file khớp để không đánh dấu nhầm là `missing_targets`.

---

## 3. Nâng cấp Embedding Pipeline, Namespace & Vòng đời Vector Index (ChromaDB Lifecycle)

### 3.1. Cơ chế hiện tại & Hạn chế

1. **Pha trộn vector khác model/dimension vào một collection duy nhất**:
   - `embed_texts(backend="auto")` (`embeddings.py`) tự động chuyển giữa 3 backend theo thứ tự ưu tiên: `OPENAI_EMBEDDING_API_KEY` $\rightarrow$ `HF_EMBEDDING_MODEL` $\rightarrow$ `_semantic_hash_vector(..., dim=384)`.
   - `ChromaVectorStore` (`vector_store_chroma.py`) mặc định ghi mọi vector vào đúng 1 collection cố định `COLLECTION_NAME = "scandoc_sections"`. Nếu người dùng cấu hình hoặc đổi `OPENAI_EMBEDDING_API_KEY` (1536/3072 chiều) hoặc `HF_EMBEDDING_MODEL` (768/1024 chiều) trên một thư mục `data/chromadb` đã chứa vector 384 chiều từ local fallback, ChromaDB sẽ lỗi lệch chiều hoặc trả kết quả sai lệch hoàn toàn nếu vô tình trùng chiều nhưng khác không gian embedding.
2. **Ngưỡng `min_similarity` cố định và thiếu batching**:
   - `ChromaVectorStore.search()` cố định `min_similarity: float = 0.16` cho mọi backend. Mức `0.16` phù hợp với `_semantic_hash_vector` (projection thưa bằng blake2b) nhưng quá thấp đối với các model dense OpenAI hoặc HuggingFace (nơi các cặp câu không liên quan vẫn dễ đạt cosine $0.25 - 0.45$).
   - `embed_texts()` gửi toàn bộ `list(texts)` trong một request/tensor duy nhất cho OpenAI hoặc HuggingFace; khi số lượng chunk tăng do nâng cấp chunker, dễ gặp giới hạn payload hoặc OOM trên CPU.
3. **Rò rỉ vector cũ (Stale Chunks) & thiếu hàm `.delete()`**:
   - `ChromaVectorStore` và `_FallbackVectorCollection` không cài đặt bất kỳ thao tác xóa nào.
   - `doc_hash` trong `index_references()` tính theo nội dung file (`hashlib.sha256(f"{workspace_tag}:{reference.source_path}:{reference.content}"...)[:12]`). Khi một file trong repository được chỉnh sửa, `upsert` tạo các `chunk_id` mới với `doc_hash` mới mà không xóa các `chunk_id` thuộc `doc_hash` cũ.
   - `_INDEXED_SIGNATURES` chỉ tồn tại trong bộ nhớ RAM tiến trình (`set[tuple[str, str]]`), mất khi khởi động lại Streamlit và không ngăn được tích tụ rác trên đĩa `data/chromadb`.
   - Trong `app.py`, nút `rescan_repo` (`btn-rescan-repo`) chỉ xóa bản ghi repository cũ trong SQLite (`storage.py`), còn khi gọi `chroma_store.index_references(..., workspace_tag="repo_catalog")` thì không dọn chunk cũ. Tương tự, khi xác nhận `confirm_clear_all` (`clear-all-confirm-btn`), các workspace tab bị xóa khỏi `st.session_state["analysis_workspaces"]` nhưng vector mang `workspace_tag=workspace_id` vẫn tồn tại vĩnh viễn trong ChromaDB.
4. **Hot-reload `.env` bỏ sót biến Embedding & HuggingFace**:
   - `sync_env_and_models()` (`config.py`) chỉ nạp lại 8 khóa: `GEMINI_API_KEY`, `OPENAI_API_KEY`, `STU_API_KEY`, `OPENAI_BASE_URL`, `GEMINI_BASE_URL`, `HF_TOKEN`, `OLLAMA_BASE_URL`, `OLLAMA_MODEL`.
   - Các khóa `HF_EMBEDDING_MODEL`, `OPENAI_EMBEDDING_API_KEY`, `OPENAI_EMBEDDING_BASE_URL`, `OPENAI_EMBEDDING_MODEL`, `HF_LLM_MODEL`, `HUGGINGFACEHUB_API_TOKEN` không được cập nhật khi nhấn `reload_env` trên sidebar.

### 3.2. Logic xử lý & Thuật toán mục tiêu

1. **Embedding Spec & Collection Namespacing**:
   - Tạo hàm `resolve_embedding_spec(backend="auto", dim=DEFAULT_EMBEDDING_DIM) -> EmbeddingSpec` trả về `(backend, model_name, dim, chunker_version)`.
   - Sinh tên collection theo fingerprint:
     `scandoc_{backend}_{sha256(f"{model_name}:{dim}:{chunker_version}")[:10]}`
     (bảo đảm hợp lệ theo quy tắc tên collection của ChromaDB: dài 3–63 ký tự, chỉ dùng `[a-zA-Z0-9_-]`), kèm metadata `{"embedding_backend": ..., "embedding_model": ..., "embedding_dim": ..., "chunker_version": ..., "hnsw:space": "cosine"}`.
   - Khi chuyển model embedding hoặc nâng cấp `chunker_version`, hệ thống tự cô lập vào namespace mới thay vì ghi đè hoặc gây lỗi dimension vào collection cũ.
2. **Batching & Calibrated Similarity Threshold**:
   - Chia batch trong `embed_texts()`: `batch_size = 64` cho OpenAI API, `batch_size = 16` cho `_embed_with_hf_transformers()` (giải phóng tensor `torch.no_grad()` sau từng batch).
   - Hiệu chuẩn ngưỡng `min_similarity` theo backend (`DEFAULT_MIN_SIMILARITY_BY_BACKEND`):
     - `local`: `0.16`
     - `openai`: `0.28`
     - `huggingface`: `0.30`
     (Khi chạy `hybrid`, ưu tiên lấy ứng viên theo top-N có kiểm soát thay vì cắt cứng quá cao trước RRF).
3. **Vòng đời Index & Stale Chunk Pruning (`vector_store_chroma.py` & `app.py`)**:
   - Bổ sung `delete(ids=..., where=...)` vào `_FallbackVectorCollection`.
   - Bổ sung vào `ChromaVectorStore`:
     - `delete_by_workspace(workspace_tag: str) -> int`: gọi `collection.delete(where={"workspace_tag": {"$eq": workspace_tag}})` và xóa signature tương ứng khỏi `_INDEXED_SIGNATURES`.
     - `sync_workspace_references(references, workspace_tag, role="shared") -> int`:
       1. Tính `expected_ids` và `expected_doc_hashes` cho bộ `references` hiện hành.
       2. Đọc danh sách chunk hiện đang lưu của `workspace_tag` trong ChromaDB (`collection.get(where={"workspace_tag": {"$eq": workspace_tag}}, include=["metadatas"])`).
       3. Xác định `stale_ids` (mọi ID không nằm trong `expected_ids`, bao gồm cả chunk của file đã sửa nội dung lẫn file đã bị xóa khỏi thư mục).
       4. Gọi `collection.delete(ids=stale_ids)` trước khi upsert các `missing_ids` (chunk chưa có trong index), giúp bỏ qua re-embed những file không thay đổi nội dung ngay cả sau khi restart app!
   - Nối lifecycle vào `app.py`:
     - Nút `rescan_repo` và bước khởi tạo `catalog_indexed` gọi `sync_workspace_references(..., workspace_tag="repo_catalog")`.
     - Luồng `confirm_clear_all` duyệt danh sách `workspace_id` bị xóa và gọi `chroma_store.delete_by_workspace(ws_id)` (bỏ qua nếu workspace dùng chung `repo_catalog`).
4. **Đồng bộ `sync_env_and_models()` (`config.py`)**:
   - Bổ sung vào danh sách biến hot-reload: `HF_EMBEDDING_MODEL`, `OPENAI_EMBEDDING_API_KEY`, `OPENAI_EMBEDDING_BASE_URL`, `OPENAI_EMBEDDING_MODEL`, `HF_LLM_MODEL`, `HUGGINGFACEHUB_API_TOKEN`. Nếu biến tùy chọn bị xóa khỏi `.env`, gọi `os.environ.pop(env_key, None)` để quay về backend mặc định tương ứng và cập nhật lại `ChromaVectorStore` active collection.

### 3.3. Metadata / Interface / Luồng dữ liệu

- Collection naming contract: `COLLECTION_NAME_TEMPLATE = "scandoc_{backend}_{fingerprint}"`, `CHUNKER_VERSION = "v2_struct_400t"`.
- Metadata bắt buộc phục vụ pruning trên mọi vector document: `workspace_tag`, `source_path`, `doc_hash`, `chunk_id`, `chunker_version`.
- `ChromaVectorStore.__init__` hỗ trợ nhận `embedding_spec: EmbeddingSpec | None = None` để tự động bind đúng collection namespace hiện hành.

### 3.4. Các trường hợp biên (Edge Cases)

- **ChromaDB fallback khi `chromadb` chưa cài hoặc lỗi SQLite lock**: `_FallbackVectorCollection` phải hỗ trợ đầy đủ `get(where=..., include=...)` và `delete(ids=..., where=...)` giống API `chromadb` để logic pruning không bị gãy trong unit test hoặc môi trường không cài native `chromadb`.
- **Chuyển đổi giữa Online Mode và Offline Mode**: khi user bật Offline Mode (`providers.py`), `embed_texts(backend="auto")` **không được** gọi `OPENAI_EMBEDDING_API_KEY` ra cloud; cần truyền cờ `online_mode` (hoặc ép `backend="huggingface"` local cache / `backend="local"`) để tuân thủ guardrail Offline Mode.
- **Tài liệu mới upload cùng tên nhưng khác nội dung giữa 2 lần phân tích**: mỗi batch tạo `workspace_id = uuid4().hex`, nếu người dùng xóa tab thì `delete_by_workspace(workspace_id)` dọn sạch mà không ảnh hưởng đến tab khác hoặc `repo_catalog`.

---

## 4. Nâng cấp Hybrid Retrieval, Reranker & Context Budgeting cho Generate

### 4.1. Cơ chế hiện tại & Hạn chế

1. **Tập ứng viên RRF quá hẹp và bộ lọc BM25 cắt gắt**:
   - Trong `search_internal_documents(mode="hybrid")` (`retrieval.py`), hệ thống chỉ lấy `max_results` (mặc định `5`) từ `_bm25_search_matches` và `5` từ `_embedding_search_matches` trước khi trộn RRF (`rrf_k=60`). Mọi đoạn đúng nằm từ hạng 6 trở đi ở một trong hai nhánh bị loại bỏ trước khi có cơ hội cộng hưởng hạng.
   - `_bm25_search_matches()` lọc cứng `match[1] >= minimum_matched_terms and match[0] >= best_score * 0.4`. Nếu 1 đoạn có từ khóa hiếm tạo `best_score` cao đột biến, các đoạn liên quan khác bị rơi hết.
   - `_TOKEN_RE = re.compile(r"[^\W_]{2,}", re.UNICODE)` loại dấu `_` và `-`, làm tách mã định danh kỹ thuật như `AUTH_001` thành `("auth", "001")` hoặc `BR-02` thành `("br", "02")`, làm giảm độ chính xác khi tìm đích danh mã lỗi hoặc mã BR.
2. **Tham số `doc_kind` chưa được nối vào tool `search_internal_docs`**:
   - `ChromaVectorStore.search()` (`vector_store_chroma.py`) hỗ trợ tham số `doc_kind` (`output`, `chat_log`, `dd`, `common`, `repo`), nhưng `search_internal_documents()` (`retrieval.py`) và schema tool `_SEARCH_TOOL` / `_OPENAI_SEARCH_TOOL` (`gemini_client.py`) chỉ nhận duy nhất `query`. LLM không thể chủ động giới hạn tìm trong `common` hay `output` khi cần đối chiếu chéo.
3. **Context nhồi toàn văn không có token budget trong `GeminiGenerator.generate()`**:
   - Trong `gemini_client.py`, trừ nhánh `ollama` dùng `_build_ollama_compact_context()` (cắt `document.content[:6000]` + tối đa 2 hit RAG `[:450]` ký tự), các provider khác (`gemini`, `openai_stu`, `huggingface`) đều gọi `build_document_context(document, references)` (`prompts.py`) ghép nguyên văn toàn bộ `references` từ `load_repository_references()` + chat log. Khi repository tăng dung lượng, tổng token prompt phình to, tăng độ trễ và dễ làm loãng thông tin trọng tâm.

### 4.2. Logic xử lý & Thuật toán mục tiêu

1. **Multi-Stage Retrieval Pipeline (`retrieval.py`)**:
   - **Stage 1 — High-Recall Candidate Generation (`top_n = 15..20`)**:
     - Nâng `candidate_k = max(20, max_results * 4)` cho cả BM25 và ChromaDB vector search.
     - Cập nhật tokenizer BM25 (`_CODE_TOKEN_RE` giữ nguyên mã có `-`/`_`/`/` như `auth_001`, `br-02`, `x-device-id`, `/api/v1/auth/login` song song với token tách từ thường).
     - Với nhánh `hybrid`, nới ngưỡng cắt `best_score * 0.4` xuống `0.15` (hoặc giữ top-`candidate_k` không cắt tỷ lệ) để bảo toàn recall trước khi vào RRF.
   - **Stage 2 — Chunk-Keyed RRF + Graph Hop Expansion**:
     - Hợp nhất theo khóa duy nhất `chunk_id` với trọng số `w_bm25 * (1 / (rrf_k + r_bm25)) + w_vec * (1 / (rrf_k + r_vec))` (`rrf_k = 60`).
     - Chạy Graph Hop Expansion (Mục 2) nếu top ứng viên có tham chiếu mã lỗi/file common chưa xuất hiện trong tập ứng viên.
   - **Stage 3 — Reranker & Sibling Window Stitch**:
     - Đưa top `15–20` ứng viên qua `Reranker`:
       - **Chế độ Local Cross-Encoder (ưu tiên khi bật model rerank)**: chấm điểm cặp `(query, chunk_text)` bằng cross-encoder đa ngữ (ví dụ `BAAI/bge-reranker-v2-m3` hoặc model nhỏ tương đương), hoàn toàn chạy được ở Offline Mode.
       - **Chế độ Heuristic / Lightweight Fallback**: kết hợp điểm RRF, thưởng điểm khớp chính xác mã định danh (`AUTH_xxx`, `BR-xx`, endpoint), và điểm khớp `section` / `section_path`.
     - Chọn `top_K` (`max_results`) chunk cao nhất; nếu chunk thuộc loại `prose` hoặc `markdown_table` bị chia nhỏ, có thể nối thêm tối đa 1 sibling chunk liền kề cùng `parent_id` (`chunk_index ± 1`) trong giới hạn ký tự/token cho phép.
2. **Metadata Pre-Filtering cho `search_internal_docs` (`gemini_client.py` & `retrieval.py`)**:
   - Mở rộng tham số cho `search_internal_documents()` và tool schema (`_SEARCH_TOOL`, `_OPENAI_SEARCH_TOOL`):
     - `query: str` (bắt buộc)
     - `doc_kind: str | None` (`"dd" | "common" | "output" | "chat_log" | "repo"`, tùy chọn)
     - `doc_code: str | None` (ví dụ `"AUTH_01"`, `"SOCIAL_02"`, tùy chọn)
   - Áp dụng bộ lọc đồng nhất cho cả BM25 (lọc `references` theo `_classify_doc_kind` và `doc_code`) lẫn `ChromaVectorStore.search(where=...)`.
   - **Fallback an toàn**: nếu truy vấn có filter trả về `0` kết quả, tự động thử lại 1 lần bỏ filter `doc_kind`/`doc_code` (fallback sang tìm toàn bộ workspace) trước khi trả về rỗng.
3. **Token-Budgeted Context Assembly cho `GeminiGenerator.generate()`**:
   - Thay thế việc gọi thẳng `build_document_context(document, references)` bằng `ContextBudgetPlanner.assemble(document, references, token_budget, rag_mode)`:
     - **Mức ngân sách tham khảo**: `ollama` (~2,400 tokens cho `num_ctx=4096`), các cloud provider (`gemini`, `openai_stu`, `huggingface`) cấu hình trần mềm (ví dụ 16,000 tokens hoặc theo model profile).
     - **Thứ tự cấp phát ngân sách (3 Tier)**:
       1. **Tier 1 (Ưu tiên tuyệt đối)**: Nội dung `document` chính cần phân tích (nếu chính `document` vượt 70% budget, giữ đầu mục tiêu/flow/BR và chọn lọc phần còn lại).
       2. **Tier 2 (Ưu tiên cao — Graph Hop-1 & User Chat Decisions)**: Các tài liệu được liên kết trực tiếp (`hop_depth == 1`, ví dụ file `common_document/*.md` hoặc `./design_auth_02.md` mà file chính trỏ tới) và các lượt `## User` trong `CONVERSATION_LOG_LABEL`.
       3. **Tier 3 (Ngân sách còn lại — Relevant Repo Chunks)**: Truy xuất top chunk liên quan từ các tài liệu còn lại (`hop_depth >= 2` hoặc tài liệu repo khác) bằng Hybrid Retrieval theo danh sách heading/mã lỗi/endpoint của `document`, chèn dần đến khi chạm `token_budget`.

### 4.3. Metadata / Interface / Luồng dữ liệu

- `search_internal_documents(query, references, max_results=5, mode="bm25", workspace_tag="default", persist_directory=None, doc_kind=None, doc_code=None, enable_rerank=True, enable_graph_expand=True)` giữ giá trị mặc định tương thích ngược hoàn toàn với mọi lời gọi hiện có trong `gemini_client.py` và `tests/`.
- Mỗi phần tử trong `result["matches"]` bổ sung trường tùy chọn `"chunk_id"`, `"doc_kind"`, `"hop_depth"`, `"score"` (giữ nguyên 3 khóa `"source"`, `"section"`, `"excerpt"` để không phá vỡ `_answer_question_openai` và prompt hiện tại).

### 4.4. Các trường hợp biên (Edge Cases)

- **Câu hỏi đếm `test_cases.md` (`_is_abnormal_count_question`)**: giữ nguyên đường rẽ tắt `_generated_test_case_summary()` + `_abnormal_count_decision()` đọc toàn bộ `document.tables` từ `parse_markdown()` vì thống kê đếm không được phép dựa trên top-K RAG chunk.
- **Query chỉ chứa 1 mã định danh ngắn (ví dụ `"AUTH_006"` hoặc `"BR-02"`)**: bảo đảm `_tokens()` không loại bỏ mã có số/gạch nối và `_embedding_search_matches()` không trả `[]` sớm.
- **Reranker model chưa tải khi chạy Offline**: tự động rơi về `HeuristicCodeAwareReranker` mà không ném lỗi chặn luồng chat.

---

## 5. RAG Evaluation Harness & ranh giới tích hợp LangChain / Vector DB ngoài

### 5.1. Automated RAG Evaluation Harness trên `golden_test_set.md`

#### Hiện trạng & Khoảng trống
`agent-document/docs/golden_test_set.md` hiện chỉ có 5 test case định tính (`TC-01..TC-05`) đánh giá thủ công trên 3 tiêu chí (`Answerability`, `Source Precision`, `Guardrail Compliance`), chưa đo lường định lượng chất lượng retrieval trước khi đưa vào LLM và chưa phủ các kịch bản multi-hop hay bảng dài.

#### Thiết kế Evaluation Harness
Xây dựng bộ kiểm thử đánh giá tự động (ví dụ `scandoc_agent/eval_harness.py` + dataset `agent-document/docs/eval_dataset.jsonl`) tách biệt làm 2 tầng:

1. **Tầng 1 — Deterministic Retrieval Benchmark (Không tốn token LLM)**:
   - Chạy trực tiếp trên `search_internal_documents()` với từng chế độ (`bm25`, `embedding`, `hybrid`, và bật/tắt `graph_expand` / `rerank`).
   - Mở rộng tập test từ `TC-01..TC-05` của `golden_test_set.md` thêm các nhóm:
     - `single_doc_rule`: tìm quy tắc cụ thể (`BR-02`, `BR-06` trong `design_auth_01.md`).
     - `table_lookup`: truy xuất dòng nằm ở cuối bảng lớn (bảng API `design_social_feed.md`, bảng `test_cases.md`).
     - `cross_doc_hop`: câu hỏi xuất phát từ `design_auth_01.md` hoặc `design_social_feed.md` nhưng đáp án chi tiết nằm ở `common_document/1_standard_api_response_pagination.md` hoặc `common_document/2_global_exception_handling_error_codes.md`.
     - `chat_log_recall`: truy vấn lại phát biểu của `User` so với `Gemini research suggestion (chưa xác minh)`.
     - `out_of_scope`: các câu hỏi như `TC-04` (Apple Pay / Momo), `TC-05` (Docker production).
   - **Các chỉ số bắt buộc**:
     - **$\text{Recall}@K$**: Tỷ lệ truy vấn mà tập top-$K$ chứa đủ (hoặc ít nhất 1, tách rõ `Hit@K` và `FullRecall@K`) các tài liệu/section kỳ vọng.
     - **$\text{MRR}$ (Mean Reciprocal Rank)**: $\frac{1}{|Q|} \sum_{q \in Q} \frac{1}{\text{rank}_q}$ với $\text{rank}_q$ là vị trí đầu tiên khớp đúng `expected_sources`.
     - **Source+Section Hit Rate**: Tỷ lệ truy vấn khớp chính xác cặp `(source_name, section)` ở top-$K$ (đo lường hiệu quả của chunking theo cấu trúc và khử va chạm `dedup_key`).
     - **Cross-Doc Hop Recall**: Tỷ lệ các tài liệu đích bắt buộc ở hop-1/hop-2 (nằm trong `linked_sources`) được kéo vào tập top-$K$ sau bước Graph Expansion.
2. **Tầng 2 — End-to-End Guardrail Benchmark (Có LLM hoặc Mock Provider)**:
   - Kiểm tra `ChatDecision`: độ chính xác phân loại `answerable` (`True` với Nhóm A, `False` với Nhóm B `TC-04`/`TC-05`), tỷ lệ trích dẫn hợp lệ qua `_validate_decision_sources()`, và phát hiện từ khóa hallucination bị cấm trên các ca `answerable=False`.

### 5.2. Ranh giới tích hợp LangChain & Vector DB ngoài

Để có thể thay thế từng thành phần (ví dụ dùng `langchain-text-splitters`, `langchain-chroma`, hoặc dịch chuyển sang Vector DB ngoài như Pinecone / Qdrant khi dữ liệu mở rộng) mà không làm biến dạng logic nghiệp vụ cốt lõi, áp dụng mô hình **Protocol Boundary** tương tự `RoleGenerator` (`pipeline.py`) và `LLMProvider` (`providers.py`):

| Interface (`typing.Protocol`) | Hợp đồng tối thiểu | Implementation nội bộ (Mặc định) | Adapter mở rộng tùy chọn |
| :--- | :--- | :--- | :--- |
| `DocumentChunker` | `chunk(parsed_doc, doc_kind, links) -> tuple[ChunkRecord, ...]` | State-machine Markdown + Table/Code/Chat chunker | Bọc `MarkdownHeaderTextSplitter` / `RecursiveCharacterTextSplitter` cho block `prose` |
| `EmbeddingProvider` | `embed_texts(texts) -> list[list[float]]`, `spec() -> EmbeddingSpec` | `embeddings.py` (OpenAI / HF Transformers / Local Hash) | Adapter chuẩn hóa từ `langchain_core.embeddings.Embeddings` |
| `VectorStoreIndex` | `sync_workspace_references(...)`, `search(...)`, `delete_by_workspace(...)` | `ChromaVectorStore` (`chromadb` PersistentClient + `_FallbackVectorCollection`) | Adapter `langchain-chroma`, Pinecone, hoặc Qdrant theo cùng schema metadata |
| `Reranker` | `rerank(query, candidates, top_k) -> list[RetrievedChunk]` | Heuristic Code-Aware Reranker / Local Cross-Encoder | API Reranker (Cohere / Jina / vLLM) khi bật Online Mode |

#### Ranh giới Guardrail không được phép thay thế
1. **Contract đầu ra & kiểm chứng nguồn (`gemini_client.py`)**: Mọi luồng Q&A phải đi qua `_CHAT_RESPONSE_SCHEMA` (`answerable`, `answer`, `sources`), `_parse_chat_decision()`, và `_validate_decision_sources(decision, search_references)`. Không dùng chuỗi chain mặc định của LangChain tự sinh text tự do bỏ qua `ChatDecision` và `CHAT_FALLBACK_PROMPT`.
2. **Offline Mode Guardrail (`providers.py`)**: `inspect_provider_readiness()` và `resolve_provider_connection()` bắt buộc chặn mọi lời gọi cloud (bao gồm cả embedding API hay vector DB cloud như Pinecone) khi `online_mode=False`, chỉ cho phép `Ollama (Local Offline)` + vector store cục bộ (`ChromaVectorStore` / `_FallbackVectorCollection`).
3. **File Sandbox (`context_resolver.py`)**: Mọi thao tác phân giải liên kết đa tầng (Multi-Hop BFS) vẫn phải đi qua `_is_within(candidate, allowed_roots)` để ngăn đọc file ngoài phạm vi các thư mục tài liệu hợp lệ của dự án.
