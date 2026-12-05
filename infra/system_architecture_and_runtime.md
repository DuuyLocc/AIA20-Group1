# Kiến trúc Hạ tầng & Runtime Thực tế — ScanDocAgent (`ai_application_cdck`)

> Tài liệu này ghi nhận **trạng thái triển khai thực tế trong mã nguồn hiện tại** thuộc `ai_application_cdck/agent-document/`.  
> **Đối chiếu với thiết kế mục tiêu Tuần 1 ([`agent-document/docs/scandocagent_architecture.md`](../agent-document/docs/scandocagent_architecture.md)):** Tài liệu v1 trước đây mô tả kiến trúc mục tiêu chỉ gồm 2 role (`developer`, `tester`) và lưu ý các thành phần parser, Context Resolver, SQLite chưa được cài đặt ở prototype `agent.py`. Hiện tại, mã nguồn thực tế đã mở rộng thành hệ thống đầy đủ gồm **4 role** (`pm`, `ba`, `developer`, `tester`), giao diện web Streamlit (`app.py`), **SQLite Catalog + Upload Archive** (`storage.py`), **ChromaDB + Hybrid RAG** (`vector_store_chroma.py`, `retrieval.py`), **Multi-Provider LLM** kèm **Online/Offline Guardrail** (`providers.py`, `gemini_client.py`), và **Text-to-Speech** (`tts.py`).

---

## 1. Tổng quan Topo Hệ thống & Tiến trình thực thi (Runtime Topology)

ScanDocAgent vận hành theo kiến trúc **single-process Python runtime** với hai điểm vào (entrypoints) tách biệt: **Streamlit Web UI** (`agent-document/app.py`) phục vụ phân tích đa vai trò/RAG/TTS và **CLI Prototype** (`agent-document/agent.py` → `src/scandoc_agent/cli.py`) phục vụ hỏi đáp nhanh trên terminal.

```mermaid
flowchart TB
    subgraph Entrypoints["Entrypoints (UI and CLI)"]
        UI["Streamlit Web UI (agent-document/app.py)"]
        CLI["CLI Prototype (agent.py / cli.py)"]
    end

    subgraph Runtime["In-Process Runtime (Python)"]
        Cache["st.cache_resource Singletons"]
        Pool["ThreadPoolExecutor (max_workers=4)"]
        Frag["st.fragment Polling (run_every=1s)"]
        Pipe["Analysis Pipeline (pipeline.py)"]
        Limiter["ModelRequestLimiter (Lock, RPD/RPM)"]
        Gen["GeminiGenerator (gemini_client.py)"]
        Parser["Markdown Parser and Loader (markdown_parser.py)"]
        Resolver["Context and Repo Loader (context_resolver.py)"]
        RAG["Hybrid RAG Engine (retrieval.py)"]
        TTSMod["TTS Engine (tts.py)"]
    end

    subgraph Storage["Local Persistence (agent-document/data/)"]
        SQLite["SQLite Catalog (data/scandocagent.sqlite3)"]
        Uploads["Upload Archive (data/uploads/)"]
        Chroma["ChromaDB PersistentClient (data/chromadb/)"]
        FallbackVec["In-Memory _FallbackVectorCollection"]
        Audio["WAV Audio Store (data/tts_audio/)"]
        RepoDocs["Repo Docs (input_document/, common_document/, common_docs/, docs/, agent-document/docs/)"]
    end

    subgraph Backends["AI Backends (Online and Local)"]
        STU["OpenAI SDK / STU Gateway (OPENAI_BASE_URL)"]
        Gem["Google Gemini SDK (google-genai)"]
        HF["Hugging Face Hub (InferenceClient / Transformers)"]
        Oll["Ollama Local (127.0.0.1:11434/v1)"]
    end

    UI --> Cache
    UI --> Pipe
    UI --> Frag
    Frag --> Pool
    Cache --> SQLite
    Cache --> Chroma
    Cache --> Pool
    Pipe --> Gen
    Pool --> Gen
    Pool --> TTSMod
    CLI --> Parser
    CLI --> STU
    CLI --> Gem
    UI --> Parser
    UI --> Resolver
    UI --> SQLite
    Parser --> RepoDocs
    Resolver --> RepoDocs
    SQLite --> RepoDocs
    SQLite --> Uploads
    Gen --> Limiter
    Gen --> RAG
    RAG --> Chroma
    Chroma -. fallback .-> FallbackVec
    TTSMod --> Audio
    TTSMod -. VITS online .-> HF
    Gen --> STU
    Gen --> Gem
    Gen --> HF
    Gen --> Oll
```

### 1.1 Web UI (`agent-document/app.py` — Streamlit)

Khởi chạy cục bộ qua `python -m streamlit run app.py --server.address 127.0.0.1` (cổng mặc định của Streamlit). Mỗi lần `main()` chạy, hệ thống gọi `sync_env_and_models()` để theo dõi chữ ký `(st_mtime_ns, st_size)` của `agent-document/.env` qua `_LAST_ENV_SIGNATURE` và tự động nạp lại cấu hình/danh sách model khi file thay đổi.

* **Singleton dùng chung giữa các session (`@st.cache_resource`):**
  * `_get_document_store() -> DraftDocumentStore`: giữ thực thể kết nối tới SQLite và thư mục upload.
  * `_get_chroma_store() -> ChromaVectorStore`: giữ thực thể thao tác với ChromaDB PersistentClient / fallback collection.
  * `_get_chat_executor() -> ThreadPoolExecutor(max_workers=4, thread_name_prefix="scandoc-chat")`: thread pool xử lý nền cho chat Q&A và research.
* **Trạng thái theo phiên (`st.session_state`):**
  * `analysis_workspaces`: `dict[str, dict]` đánh khóa theo `workspace_id = uuid4().hex`, cô lập từng file đầu vào gồm `source_name`, `created_at`, `source_path`, `model`, `provider`, `online_mode`, `rag_mode`, `enable_tts`, `chroma_chunks`, `outputs`, `output_audios`, `errors`, `token_usage`, `references`, `chat_histories`, `pending_research`, `pending_chat_tasks`, `chat_errors`.
  * Hỗ trợ 4 role chuẩn qua `ROLE_LABELS`: `pm`, `ba`, `developer`, `tester` (tương ứng `OUTPUT_FILENAMES` trong `output.py`: `pm_analysis.md`, `ba_analysis.md`, `dev_summary.md`, `test_cases.md`).
  * Các state điều khiển UI khác: `active_workspace_id`, `active_role` (mặc định `"tester"`), `catalog_indexed`, `terminal_logs` (giới hạn `max_entries=80` qua `append_terminal_log`), `last_progress_snapshot` (`ProgressSnapshot`), `app_error_banner`, `library_error_banner`.
* **Luồng thực thi phân tích & chat nền:**
  * **Phân tích batch (`_run_analysis_batch`):** Chạy tuần tự trên luồng script Streamlit qua từng cặp `(file, role)` bằng `analyze_document(document, context, [role], generator)` trong `pipeline.py`, cập nhật `st.progress` và card tiến trình 4 bước (`render_progress_card_html`). Nếu `rag_mode` là `"embedding"` hoặc `"hybrid"`, tiến hành index `ws_references` vào ChromaDB theo `workspace_tag=workspace_id`. Lưu ý: `app.py` gom trực tiếp toàn bộ `load_repository_references()` và `_load_conversation_log_references()` thành `ContextResolution(references=references, missing_targets=())`.
  * **Chat & Research bất đồng bộ (`_queue_chat_task`):** Đẩy `_answer_question_in_background` (gọi `GeminiGenerator.answer_question` + tùy chọn `_synthesize_tts_safe`) hoặc `_research_question_in_background` (`GeminiGenerator.research_question`) vào `_get_chat_executor()`, lưu `Future` vào `workspace["pending_chat_tasks"][role]`.
  * **Polling không khóa giao diện:** `_render_pending_chat_task` gắn `@st.fragment(run_every=1)` kiểm tra `future.done()` mỗi `1` giây; khi hoàn tất sẽ gọi `_store_chat_decision()` (hoặc lưu gợi ý research) rồi `st.rerun()`.

### 1.2 CLI Prototype (`agent-document/agent.py` & `src/scandoc_agent/cli.py`)

* `agent.py` là wrapper tương thích ngược gọi `scandoc_agent.cli.main()`, re-export `run_agent`, `DEFAULT_MODEL`, `load_markdown_sources`, `build_qa_instruction` (bí danh `build_system_instruction`).
* `cli.py` dùng `argparse` với các tham số `-f/--file` (mặc định `"docs/design_auth_01.md"`), `-q/--question` (mặc định `None` để vào REPL tương tác), `-m/--model` (mặc định `DEFAULT_MODEL = "gemini-3.5-flash-lite"`).
* `run_agent()` gọi `load_markdown_sources(doc_path)` ghép trực tiếp vào `build_qa_instruction(document_context)` với `temperature=0.2` (không đi qua SQLite, ChromaDB, `ModelRequestLimiter`, TTS hay `search_internal_documents`).
* CLI chỉ định tuyến 2 nhánh: `_run_openai_cli` (streaming qua `OpenAI(base_url, api_key)`) khi `get_base_url()` khác rỗng **và** `api_key.startswith("sk-")`; ngược lại dùng `genai.Client(api_key)` (`generate_content_stream` hoặc `client.chats.create`).

---

## 2. Hạ tầng Lưu trữ & Persistence Layer

Toàn bộ dữ liệu bền vững cục bộ nằm trong `agent-document/data/` (được tách khỏi source code và gitignore).

### 2.1 SQLite Catalog (`agent-document/data/scandocagent.sqlite3`)

Quản lý bởi lớp `DraftDocumentStore` (`src/scandoc_agent/storage.py`). Mọi kết nối qua `_connect()` đều bật `PRAGMA foreign_keys = ON` và `sqlite3.Row`.

| Bảng | Cột chính | Ràng buộc & Chỉ mục | Vai trò |
| :--- | :--- | :--- | :--- |
| `documents` | `id` (PK), `source_key`, `source_name`, `source_path`, `source_kind`, `status`, `title`, `content_hash`, `content`, `updated_at` | `UNIQUE(source_key)`, `CHECK (source_kind IN ('repository', 'upload'))`, `CHECK (status IN ('indexed', 'draft'))`, Index `idx_documents_content_hash ON documents(content_hash)` | Lưu catalog tài liệu repo và bản nháp upload. |
| `document_sections` | `document_id` (FK), `ordinal`, `level`, `title`, `line_number`, `content` | `PRIMARY KEY (document_id, ordinal)`, `REFERENCES documents(id) ON DELETE CASCADE` | Lưu danh sách section đã parse của mỗi tài liệu. |
| `document_links` | `source_document_id` (FK), `target_document_id` (FK), `match_kind`, `match_value`, `label` | `PRIMARY KEY (source_document_id, target_document_id, match_kind, match_value)`, `ON DELETE CASCADE` cả 2 FK, `CHECK (match_kind IN ('markdown_link', 'shared_identifier'))` | Lưu đồ thị liên kết gợi ý theo Markdown link hoặc mã định danh (`_DOCUMENT_CODE_RE = \b[A-Z][A-Z0-9]{1,9}_\d{2,4}\b`). |

* **Quét repository (`index_repository_documents`):** Quét đệ quy file `.md` trong 5 thư mục dưới `PROJECT_ROOT` (`input_document`, `common_document`, `common_docs`, `docs`, `agent-document/docs`), upsert với `source_key = "repository:<relative_path>"`, `source_kind='repository'`, `status='indexed'`, xóa các dòng `repository` không còn trên đĩa rồi gọi `_rebuild_links()`.
* **Upload Archive (`agent-document/data/uploads/<stem>-<hash12>.<ext>`):** `save_upload(file_name, content)` chỉ nhận `.md` hoặc `.txt`, băm SHA-256 nội dung, ghi file vào `self.project_root / "agent-document" / "data" / "uploads"` theo mẫu `{Path(safe_name).stem}-{content_hash[:12]}{suffix}` (tránh ghi đè khi trùng hash), upsert vào `documents` với `source_key = "upload:<content_hash>"`, `source_kind='upload'`, `status='draft'` và tái lập `document_links`.

### 2.2 Vector Store (`agent-document/data/chromadb/`) & Hybrid RAG

Quản lý bởi `ChromaVectorStore` (`src/scandoc_agent/vector_store_chroma.py`) và `src/scandoc_agent/retrieval.py`:

* **ChromaDB PersistentClient:** Lưu tại `DEFAULT_CHROMA_DIR = AGENT_DOCUMENT_DIR / "data" / "chromadb"`, dùng collection `COLLECTION_NAME = "scandoc_sections"` cấu hình `metadata={"hnsw:space": "cosine"}`.
* **Caches cấp module:**
  * `_CLIENT_CACHE: dict[str, Any]` (key là `str(self.persist_directory)`): tái sử dụng `chromadb.PersistentClient` trong cùng tiến trình.
  * `_INDEXED_SIGNATURES: dict[str, str]`: lưu chữ ký batch theo `persist_directory`, collection, `workspace_tag` và `role`; cache này chỉ tồn tại trong tiến trình hiện tại.
  * `_FALLBACK_COLLECTIONS: dict[str, _FallbackVectorCollection]`: giữ collection in-memory theo `f"{persist_directory}::{collection_name}"`.
* **Cơ chế hạ cấp tự động (`_FallbackVectorCollection`):** Nếu `chromadb` chưa được cài (`chromadb is None`) hoặc khởi tạo `PersistentClient` / `get_or_create_collection` phát sinh lỗi trong `_init_collection()`, `ChromaVectorStore` tự động hạ cấp sang `_FallbackVectorCollection` (lưu vector trong `dict` RAM, hỗ trợ lọc `where` với `$and`, `$or`, `$eq`, `$ne`, `$in` và xếp hạng qua `cosine_distance`), đặt `self.is_native_chromadb = False`.
* **Chunking & metadata:** `markdown_parser.py` hiện chỉ tạo section từ heading `h1..h3`. Cả BM25 và ChromaDB gọi chung `split_markdown_chunks()` với mặc định **450 tokens / overlap 60 tokens**; dùng `tiktoken` `cl100k_base` nếu cài được, nếu thiếu thì ước lượng bằng khoảng 4 ký tự/token. Văn xuôi được chia theo đoạn/câu/từ; bảng được chia theo hàng và lặp lại hai dòng header. Đây chưa phải state machine theo loại block: code fence không được bảo toàn như block riêng, chat turn chưa tách theo speaker, và heading `h4..h6` vẫn có thể bị `_direct_section_content()` / `_extract_direct_excerpt()` cắt khỏi nội dung được tìm kiếm.
* **Chunk IDs & metadata:** ID Chroma cho section có dạng `{doc_hash}_sec_{ordinal}_{chunk_index}`; chat log có thêm ID theo lượt `{doc_hash}_turn_{turn_idx}_{chunk_index}`. Enriched embedding gồm `Source`, `Category`, `Role`, `Section` (breadcrumb) và nội dung chunk, không còn cắt cứng 1600/1800 ký tự. Metadata gồm `source_name`, `source_path`, `section`, `section_path`, `chunk_index`, `linked_sources`, `mentioned_ids`, `doc_kind`, `role`, `index_scope` và `workspace_tag`. Hiện chưa có `parent_id`, `block_type`, `token_count` hay `total_chunks`.
* **Reconciliation:** Khi index lại, hệ thống so sánh tập chunk mong muốn với các ID hiện có trong cùng `workspace_tag`; chunk cũ bị xóa nếu không còn trong tập references hoặc ID không còn hợp lệ trong cùng `index_scope`, sau đó chunk mới được upsert. Chữ ký batch trong `_INDEXED_SIGNATURES` giúp bỏ qua lần index lặp trong cùng tiến trình khi nội dung không đổi. Đây không phải namespace theo embedding model/chunker version; các workspace dùng UUID riêng và bị đóng/xóa khỏi UI chưa được tự dọn khỏi Chroma.
* **Truy vấn & Hybrid RRF:** Hỗ trợ `bm25`, `embedding`, `hybrid`. Chroma áp dụng `workspace_tag`, `allowed_sources` và metadata filters, lấy tối đa `min(max(max_results * 2, 5), total_items)` ứng viên trước ngưỡng cố định `min_similarity=0.16`, rồi khử trùng theo chunk ID. Hybrid yêu cầu tối thiểu `max(15, max_results * 3)` ứng viên mỗi nhánh; BM25 vẫn lọc theo số từ khóa khớp tối thiểu và `score >= best_score * 0.4`. RRF dùng `rrf_k=60`, nhưng khóa hiện tại là `(source, section, excerpt)` đã casefold, chưa phải `chunk_id`.
* **Mở rộng liên kết:** Sau truy vấn ban đầu, các Markdown link chuẩn trong tài liệu của top hits được dò một hop trong tập references đang có; kết quả liên kết được giới hạn theo số slot còn lại (tối đa khoảng một phần ba `max_results`). Chưa có BFS nhiều hop, inline-path/anchor/code extraction, reranker hay context budgeter. Collection vẫn là `scandoc_sections` dùng chung cho mọi embedding backend; đổi dimension/model embedding trên data hiện có vẫn cần rebuild collection.

### 2.3 Audio Store (`agent-document/data/tts_audio/tts_<hash14>.wav`)

* Thư mục mặc định `DEFAULT_TTS_DIR = AGENT_DOCUMENT_DIR / "data" / "tts_audio"` trong `src/scandoc_agent/tts.py`.
* Tên file sinh tất định theo `sha256(f"{model_name}:{allow_remote_model}:{spoken_text}").hexdigest()[:14]` → `tts_<hash14>.wav`.
* Ghi bằng thư viện chuẩn `wave` ở định dạng **mono PCM16** (`nchannels=1`, `sampwidth=2`, `framerate=sampling_rate`, mặc định `16000` Hz).

---

## 3. Hạ tầng Kết nối LLM, Embedding & TTS Providers

### 3.1 Ma trận định tuyến LLM Providers (`src/scandoc_agent/providers.py` & `gemini_client.py`)

| Provider ID | Nhãn UI (`PROVIDER_LABELS`) | `backend_kind` / SDK | Endpoint & Biến `.env` | Xác thực & Model mặc định | Hành vi đặc thù |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `openai_stu` | `OpenAI SDK (STU Gateway)` | `openai_compat` (`openai.OpenAI`) | `OPENAI_BASE_URL` hoặc `GEMINI_BASE_URL` | Key (`OPENAI_API_KEY` / `STU_API_KEY` / `GEMINI_API_KEY`) **bắt buộc bắt đầu bằng `sk-`**; mặc định `Gemini-3.5-Flash` | Hỗ trợ OpenAI-compat / LiteLLM; tự ẩn `temperature` với model `gpt-5*`, `gpt-6*`, `codex*`, `o1*`, `o3*`. |
| `gemini` | `Google Gemini SDK` | `gemini` (`google.genai.Client`) | Google AI Studio mặc định | `GEMINI_API_KEY`, **chặn key dạng `sk-`**; mặc định `gemini-3.5-flash-lite` | Dùng `response_schema=_CHAT_RESPONSE_SCHEMA`, `response_mime_type="application/json"`, `tools=[_SEARCH_TOOL]` (`mode="AUTO"`). |
| `huggingface` | `Hugging Face Inference` | `huggingface` (`huggingface_hub.InferenceClient`) | Hugging Face Inference API | `HF_TOKEN` hoặc `HUGGINGFACEHUB_API_TOKEN`; mặc định `HF_LLM_MODEL` hoặc `Qwen/Qwen2.5-72B-Instruct` | Thực thi chat qua nhánh `_answer_question_openai` (`hf_client.chat.completions.create`). |
| `ollama` | `Ollama (Local Offline)` | `openai_compat` (`openai.OpenAI`) | `OLLAMA_BASE_URL` hoặc `http://127.0.0.1:11434/v1` | `api_key="ollama"`; mặc định `OLLAMA_MODEL` hoặc `qwen2.5-local:latest` | Health check `GET {api_root}/api/tags` (`timeout=0.6s`). `generate()` dùng `_build_ollama_compact_context` (tài liệu chính `<= 6000` ký tự + tối đa 2 đoạn RAG `<= 450` ký tự); chat ép `num_ctx=4096`, `num_predict=512` (generate `750`), `repeat_penalty=1.18`, chạy `pre_search` 1 lần thay cho tool loop. |

> Khi `GeminiGenerator` nhận `provider="auto"` (chỉ cho phép khi `online_mode=True`), hệ thống tự chọn `openai_compat` nếu có `get_base_url()`, ngược lại chọn `genai.Client`. Hàm `detect_default_provider()` chọn `"openai_stu"` nếu có `get_base_url()` và key rỗng hoặc bắt đầu bằng `"sk-"`, ngược lại chọn `"gemini"`.

### 3.2 Phân giải Embedding Backend (`src/scandoc_agent/embeddings.py`)

Hàm `embed_texts(texts, backend="auto", dim=384)` (`DEFAULT_EMBEDDING_DIM = 384`) chọn backend theo thứ tự ưu tiên khi `backend == "auto"`:

1. **`openai`:** Kích hoạt khi có `OPENAI_EMBEDDING_API_KEY`. Khởi tạo `OpenAI` (kèm `OPENAI_EMBEDDING_BASE_URL` nếu có), gọi `client.embeddings.create` với `OPENAI_EMBEDDING_MODEL` (mặc định `"text-embedding-3-small"`).
2. **`huggingface`:** Kích hoạt khi không có key OpenAI Embedding nhưng có `HF_EMBEDDING_MODEL`. Tải `AutoTokenizer` và `AutoModel` (cache tại `_HF_EMBED_CACHE`), token hóa với `padding=True, truncation=True, max_length=512`, thực hiện attention-mask mean pooling và chuẩn hóa L2 (`torch.nn.functional.normalize(..., p=2, dim=1)`).
3. **`local` (Fallback mặc định offline/zero-config):** Gọi `_semantic_hash_vector(text, dim=384)`, dùng `hashlib.blake2b(..., digest_size=8)` băm unigram (`w:`), character 3-gram (`c3:` cho từ `>= 4` ký tự), bigram (`bg:`) và 7 cụm từ đồng nghĩa song ngữ Việt–Anh (`_SEMANTIC_CONCEPT_CLUSTERS`) rồi chuẩn hóa L2. Kết quả được cache trong `_VECTOR_CACHE` với giới hạn **4096** mục (`len(_VECTOR_CACHE) < 4096`).

Ngoài ra module cung cấp `estimate_embedding_tokens()` dùng `tiktoken` (`cl100k_base` fallback split theo khoảng trắng) với đơn giá tham chiếu `EMBEDDING_COST_PER_1K_TOKENS_USD = 0.00002`, và `cosine_distance()` ưu tiên `scipy.spatial.distance.cosine` (fallback `numpy.dot`).

### 3.3 Luồng Tổng hợp Giọng nói TTS (`src/scandoc_agent/tts.py`)

Hàm `synthesize_speech_to_wav(text, output_dir=None, model_name="facebook/mms-tts-vie", allow_remote_model=True)`:

1. Làm sạch Markdown qua `clean_markdown_for_speech()` (xóa code block, link, ký tự bảng/heading, cắt độ dài tối đa `MAX_TTS_CHARS = 480` ký tự).
2. Nếu `allow_remote_model=True` (gắn với `online_mode=True` trong `app.py`), `_load_hf_vits_model("facebook/mms-tts-vie")` nạp `AutoTokenizer` + `VitsModel` (cache vào `_TTS_MODEL_CACHE`), chạy suy luận `torch.no_grad()`, gọi `.squeeze()` đưa tensor 2D `(1, num_samples)` về 1D, ghi file `.wav` (`engine="huggingface_vits"`).
3. **Cơ chế Fallback (`engine="local_waveform_fallback"`):** Nếu `allow_remote_model=False` (Offline Mode), hoặc tải/inference VITS thất bại, hệ thống chuyển sang `_synthesize_fallback_waveform()` tạo sóng sin điều chế âm tiết (`16000` Hz, thời lượng `1.6s–5.0s`) và ghi `.wav` bình thường. Trong `app.py`, `_synthesize_tts_safe()` bắt mọi ngoại lệ TTS để không làm gián đoạn luồng trả lời chat.

---

## 4. Cơ chế Bảo mật, Quota & Fault Tolerance (Guardrails)

### 4.1 Online/Offline Enforcement & Preflight Validation

* `inspect_provider_readiness()` và `resolve_provider_connection()` (`providers.py`) kiểm tra chặt cờ `online_mode`: khi `online_mode=False`, mọi cloud provider (`openai_stu`, `gemini`, `huggingface`) đều bị chặn ngay lập tức; chỉ cho phép `ollama` (Local Offline) kết hợp `ChromaDB` và ép `allow_remote_model=False` ở tầng TTS.
* **Lưu ý riêng cho embedding:** `embed_texts(backend="auto")` ưu tiên `OPENAI_EMBEDDING_API_KEY`, sau đó `HF_EMBEDDING_MODEL`; `search_internal_documents()` hiện không truyền `online_mode` vào embedding layer. Vì vậy guardrail provider không tự chặn cloud embedding nếu các biến này được cấu hình. Với môi trường air-gapped, không đặt các biến embedding cloud/Hugging Face và xác nhận backend local trước khi dùng.
* `validate_batch_preflight()` (`ui_logging.py`) chặn đầu vào theo thứ tự: thiếu file → thiếu role → dùng conversation log nhưng `file_count != 1` → `provider_ready=False` → `model_supported=False` (`is_model_supported_by_token`) → `file_count > max_files_allowed`.

### 4.2 Path-Traversal Isolation & Prompt Injection Defense

* **Cách ly đường dẫn (`src/scandoc_agent/context_resolver.py`):** Hàm `_is_within(path, roots)` dùng `path.relative_to(root)` xác minh đường dẫn sau `.resolve()`. Trong `resolve_references()`, mọi đường dẫn tuyệt đối (`target_path.is_absolute()`) bị từ chối ngay; mọi tham chiếu sau `unquote()` và `.resolve()` bắt buộc nằm trong `allowed_roots` là `common_document/` và `input_document/` với phần mở rộng `.md`. Tương tự, `load_repository_references()` kiểm tra `_is_within` cho từng thư mục repo được quét, và `DraftDocumentStore.save_upload()` dùng `Path(file_name).name` để loại bỏ thành phần thư mục từ tên file tải lên.
* **Kháng chỉ dẫn độc hại trong tài liệu (`prompts.py`):** Cả `build_role_instruction`, `build_qa_instruction` và `build_chat_instruction` đều chỉ thị tài liệu nguồn là dữ liệu không đáng tin cậy, không thực thi chỉ dẫn nằm bên trong tài liệu.

### 4.3 Quota Limiter nội tiến trình, Retry Policy & Citation Verification

* **Quota Limiter (`src/scandoc_agent/config.py`):** Lớp `ModelRequestLimiter` (singleton `MODEL_REQUEST_LIMITER`) dùng `threading.Lock` bảo vệ `deque[datetime]` theo từng model: tự loại bỏ bản ghi cũ hơn 24 giờ (`day_cutoff`), đếm số request trong 1 phút gần nhất (`minute_cutoff`) và ném `RuntimeError` nếu vượt `max_rpd` hoặc `rpm` trong `MODELS_CONFIG` (mặc định `DEFAULT_MODELS_CONFIG`: `gemini-3.5-flash-lite` 500 RPD / 15 RPM, `gemini-3.1-flash-lite` 500 RPD / 15 RPM, `gemini-3.8-flash` 20 RPD / 5 RPM; tự cập nhật qua `fetch_available_models()`). Hàm `max_files_per_batch(model_name, role_count, hard_limit=3)` giới hạn batch ở `min(hard_limit, max(1, rpm // role_count))`. Bộ đếm này nằm trong bộ nhớ tiến trình (reset khi khởi động lại tiến trình) và không thay thế quota phía nhà cung cấp.
* **Chính sách Retry & Ánh xạ lỗi (`gemini_client.py`):** `_call_with_retry` cấu hình `_CHAT_RETRY_DELAYS_SECONDS = (1, 2)` (tối đa 3 lần thử, mỗi lần đều gọi `_reserve_request()` nếu model có trong `MODELS_CONFIG`). Chỉ retry khi gặp `errors.ServerError` mã `503`, `APIStatusError` mã `{500, 502, 503, 504}`, hoặc `APIConnectionError` (riêng `provider == "ollama"` fail ngay không retry để báo bật `ollama serve`). `translate_llm_api_error()` chuẩn hóa lỗi 401/key sai sang `AuthenticationConfigError` và lỗi 400/403/404 model sang `UnsupportedModelError`.
* **Giới hạn vòng gọi Tool & Kiểm chứng trích dẫn (`gemini_client.py`):**
  * Vòng lặp `search_internal_docs` (trên `gemini`, `openai_stu`, `huggingface`) giới hạn tối đa **3 vòng** (`if function_call_rounds >= 3: return ChatDecision(answerable=False, answer="", sources=())`), giúp UI chuyển mượt sang luồng hỏi người dùng xác nhận (`CHAT_FALLBACK_PROMPT`) trước khi gửi câu hỏi thuần túy sang `research_question()`.
  * Với câu hỏi đếm test case abnormal ở role `tester` (`_is_abnormal_count_question`), hệ thống dùng `_abnormal_count_decision()` trích trực tiếp thống kê bảng cục bộ (`_generated_test_case_summary`).
  * `_validate_decision_sources(decision, search_references)` bắt buộc mọi câu trả lời `answerable=True` phải có `sources` hợp lệ khớp `source_path`, `name` của `search_references` hoặc `OUTPUT_FILENAMES.values()`; mọi trích dẫn không tồn tại trong ngữ cảnh sẽ bị chặn bằng `RuntimeError`.

### 4.4 Luồng Thực thi Grounded Q&A Tool-Call & TTS Nền

```mermaid
sequenceDiagram
    autonumber
    participant User as "User (Browser)"
    participant UI as "Streamlit UI (app.py)"
    participant Pool as "ThreadPoolExecutor (4 workers)"
    participant Gen as "GeminiGenerator and Limiter"
    participant RAG as "Hybrid RAG (retrieval.py)"
    participant LLM as "LLM Provider Backend"
    participant TTS as "TTS Engine (tts.py)"

    User->>UI: Gui cau hoi chat theo Role
    UI->>Pool: _queue_chat_task() submit _answer_question_in_background()
    UI-->>User: Hien thi tien trinh cho qua @st.fragment(run_every=1)
    Pool->>Gen: answer_question(question, role, role_analysis, references, history)
    Gen->>Gen: Chuan bi search_references + test_case_summary + chat_instruction

    alt Ollama provider
        Gen->>RAG: search_internal_documents() (pre-search 1 lan)
        RAG-->>Gen: Top matches excerpts
        alt Khong co matches
            Gen-->>Pool: Early return ChatDecision(answerable=false)
        else Co matches
            Gen->>Gen: _call_with_retry(_reserve_request + no APIConnectionError retry)
            Gen->>LLM: chat.completions.create() voi JSON mode
            LLM-->>Gen: JSON hoac plain text
            Gen->>Gen: json.loads fallback raw text + _validate_decision_sources() (fallback verified_sources)
        end
    else Gemini / OpenAI_STU / HuggingFace
        Gen->>Gen: _call_with_retry(_reserve_request + delay 1s, 2s)
        Gen->>LLM: Gui prompt + history + tool search_internal_docs (luot 1)
        LLM-->>Gen: Tra tool_call search_internal_docs(query) hoac JSON cuoi
        loop Toi da 3 vong function_call_rounds
            opt Co tool_call search_internal_docs
                Gen->>RAG: search_internal_documents(query, mode=bm25/embedding/hybrid)
                RAG-->>Gen: Matches + test_case_summary
                Gen->>Gen: _call_with_retry(_reserve_request + delay 1s, 2s)
                Gen->>LLM: Gui function_response ket qua truy xuat
                LLM-->>Gen: Tool_call tiep theo hoac JSON {answerable, answer, sources}
            end
        end
        Gen->>Gen: _parse_chat_decision() + _validate_decision_sources()
    end

    opt answerable=true va enable_tts=true
        Pool->>TTS: synthesize_speech_to_wav(answer, allow_remote_model=online_mode)
        alt online_mode=true va tai duoc facebook/mms-tts-vie
            TTS->>TTS: VITS inference -> ghi data/tts_audio/tts_{hash14}.wav
        else Offline hoac loi tai model
            TTS->>TTS: _synthesize_fallback_waveform() -> ghi WAV 16kHz
        end
        TTS-->>Pool: TTSResult (audio_path, tts_engine)
    end

    Pool-->>UI: Future hoan tat (ChatDecision, tts_meta)
    Note over UI: Tick tiep theo cua _render_pending_chat_task
    UI->>UI: _store_chat_decision() -> cap nhat chat_histories / pending_research
    UI-->>User: st.rerun() hien thi cau tra loi, nguon trich dan va audio WAV
```
