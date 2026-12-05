# Environment & Deployment Runbook — ScanDocAgent

Tài liệu hướng dẫn thiết lập môi trường, quản lý biến cấu hình, triển khai theo từng profile (Online, Offline Air-Gapped, Container/Production target) và xử lý sự cố vận hành cho **ScanDocAgent** dựa trực tiếp trên cấu hình và mã nguồn tại `agent-document/`.

---

## 1. Phụ thuộc phần mềm & Cấu trúc thư mục vận hành

### 1.1. Yêu cầu Python & Đóng gói (`agent-document/pyproject.toml`)

| Thuộc tính | Giá trị xác minh trong `pyproject.toml` | Ghi chú vận hành |
| --- | --- | --- |
| Phiên bản Python | `requires-python = ">=3.10"` | Code dùng union type hints (`str \| None`) chuẩn Python 3.10+. |
| Build backend | `setuptools>=68` (`setuptools.build_meta`) | Khai báo `[tool.setuptools.packages.find]` với `where = ["src"]`, `include = ["scandoc_agent*"]`. |
| Tên gói | `scandoc-agent` (`version = "0.1.0"`) | Cài editable (`python -m pip install -e .`) để `app.py`, `agent.py` và `tests/` import cùng source `src/scandoc_agent/`. |
| Khai báo dependency | Không nằm trong `pyproject.toml` | `pyproject.toml` không có `[project.dependencies]`; bắt buộc cài `requirements.txt` trước/cùng lúc với `pip install -e .`. |

> [!NOTE]
> Thư mục `agent-document/scandoc_agent/` hiện chỉ còn `__pycache__/` từ cấu trúc cũ; mã nguồn hoạt động nằm tại `agent-document/src/scandoc_agent/`.

### 1.2. Bảng phụ thuộc (`agent-document/requirements.txt`) & Graceful Degradation

| Package (`requirements.txt`) | Ràng buộc phiên bản | Vai trò runtime trong codebase | Cơ chế hạ cấp (Graceful Degradation) khi thiếu hoặc lỗi |
| --- | --- | --- | --- |
| `google-genai` | `>=2.30.0` | SDK chính thức cho provider `gemini` (`genai.Client`, `models.list`, `generate_content`, function calling, JSON schema) trong `config.py`, `gemini_client.py`, `cli.py`, `agent.py`. | Bắt buộc nếu dùng `Google Gemini SDK`; không có fallback nội bộ. |
| `openai` | `>=1.60.0` | Client thống nhất (`backend_kind="openai_compat"`) cho `openai_stu` (STU Gateway) và `ollama` (`http://127.0.0.1:11434/v1`), đồng thời gọi `client.embeddings.create` khi bật OpenAI embedding (`embeddings.py`). | Bắt buộc nếu dùng `openai_stu`, `ollama`, CLI qua gateway hoặc `OPENAI_EMBEDDING_API_KEY`. |
| `python-dotenv` | `>=1.0.0` | Nạp `agent-document/.env` (`load_dotenv`, `dotenv_values`) trong `config.py`, `providers.py`, `agent.py`. | Bắt buộc để khởi chạy app/CLI và hot-reload `.env`. |
| `streamlit` | `>=1.40.0` | Web UI (`app.py`): `@st.fragment(run_every=1)`, `@st.cache_resource`, `@st.dialog`, `st.html`, `st.segmented_control` và `streamlit.testing.v1.AppTest` trong `tests/test_app.py`. | Bắt buộc cho Web UI; CLI (`agent.py`) có thể chạy độc lập không cần Streamlit runtime. |
| `chromadb` | `>=0.6.0` | Persistent Vector DB cục bộ (`chromadb.PersistentClient(path=...)`, collection `scandoc_sections`, `hnsw:space="cosine"`) trong `vector_store_chroma.py`. | **Fallback `_FallbackVectorCollection`** (`vector_store_chroma.py`): nếu `import chromadb` lỗi (`ImportError`) hoặc `PersistentClient` ném ngoại lệ, tự chuyển sang store dict trong RAM (hỗ trợ `upsert`, `where` `$and`/`$or`/`$eq`/`$ne`/`$in`, `cosine_distance`), `is_native_chromadb=False`; Sidebar hiển thị `In-Memory Cosine Store` và dữ liệu **không lưu xuống đĩa** giữa các lần restart. |
| `transformers` | `>=4.45.0` | Nạp `AutoTokenizer` + `VitsModel` (`facebook/mms-tts-vie`) trong `tts.py`; nạp `AutoTokenizer` + `AutoModel` khi đặt `HF_EMBEDDING_MODEL` trong `embeddings.py`. | **TTS (`tts.py`):** `_load_hf_vits_model()` bắt mọi `Exception` và trả về `None`, tự chuyển sang `_synthesize_fallback_waveform()` (`engine="local_waveform_fallback"`, sinh sóng điều chế âm tiết PCM16 16kHz `.wav`). **Embedding (`embeddings.py`):** mặc định (`backend="auto"`, không đặt `HF_EMBEDDING_MODEL`) dùng `_semantic_hash_vector` 384 chiều; **lưu ý** nếu đặt `HF_EMBEDDING_MODEL` mà thiếu `transformers`/`torch`, `_embed_with_hf_transformers()` không bắt `ImportError`. |
| `torch` | `>=2.4.0` | Runtime suy luận PyTorch (`torch.no_grad()`, mean-pooling + L2 normalize) cho VITS TTS (`tts.py`) và HF Embedding (`embeddings.py`). | Giống `transformers`: TTS tự hạ cấp về `local_waveform_fallback` khi thiếu `torch` hoặc tắt `allow_remote_model`; embedding mặc định dùng vector hash NumPy thuần. |
| `huggingface_hub` | `>=0.26.0` | Cung cấp `InferenceClient` cho provider `huggingface` (`gemini_client.py`, mặc định `Qwen/Qwen2.5-72B-Instruct`) và quản lý cache tải trọng số Hugging Face cho `transformers`. | Import lười (`lazy import`) khi chọn provider `huggingface`; không ảnh hưởng nếu dùng `gemini`, `openai_stu` hoặc `ollama`. |
| `scipy` | `>=1.13.0` | Tính `scipy.spatial.distance.cosine` trong `embeddings.py`. | **Fallback NumPy (`embeddings.py`):** nếu `ImportError`, `scipy_distance = None` và tự tính `1.0 - np.dot(arr_a, arr_b) / (np.linalg.norm(arr_a) * np.linalg.norm(arr_b))`. |
| `tiktoken` | `>=0.7.0` | Đếm token chi phí embedding (`estimate_embedding_tokens()`) và giới hạn chunk (`split_markdown_chunks()` trong `chunking.py`) theo `cl100k_base`. | Package đã có trong `requirements.txt`. Nếu thiếu, ước lượng chi phí embedding theo số từ; riêng chunker ước lượng khoảng 1 token / 4 ký tự, nên giới hạn token không còn chính xác. |
| `python-pptx` | `>=1.0.0` | Thư viện phục vụ tài liệu trình bày (`agent-document/presentation/ScanDocAgent_Presentation.pptx`). | Không được import trong `app.py`, `agent.py` hay `src/scandoc_agent/`; thiếu package này không ảnh hưởng runtime Web/CLI. |

**Phụ thuộc truyền dẫn (transitive dependencies) được import trực tiếp trong runtime:**
- `numpy`: import trực tiếp tại `embeddings.py`, `tts.py`, `vector_store_chroma.py` (cài kéo theo qua `chromadb`/`scipy`/`torch`/`transformers`). Bắt buộc cho fallback cosine, `_semantic_hash_vector` và tạo file `.wav`.
- `httpx`: import trực tiếp tại `providers.py` (`httpx.get` kiểm tra `http://127.0.0.1:11434/api/tags`). Cài kéo theo qua `openai`/`google-genai`/`chromadb`.

### 1.3. Quy tắc `.gitignore` & Cấu trúc thư mục dữ liệu bền vững

File `.gitignore` nằm tại thư mục gốc repository (`ai_application_cdck/.gitignore`, không có `.gitignore` riêng bên trong `agent-document/`) với các quy tắc loại trừ:
- Bí mật & môi trường: `**/.env`, `agent-document/.env`, `**/.venv/`, `**/venv/`, `**/.streamlit/secrets.toml`
- Build & cache: `**/__pycache__/`, `**/*.egg-info/`, `**/.pytest_cache/`, `agent-document/build/`, `agent-document/dist/`
- Toàn bộ dữ liệu runtime: `agent-document/data/`

Sơ đồ các thư mục dữ liệu và tài liệu vận hành đã xác minh trong mã nguồn:

```text
ai_application_cdck/
├── .gitignore
├── input_document/                      # Tài liệu Detail Design (*.md); nạp làm repo context & sample picker UI
├── common_document/                     # Tài liệu quy tắc dùng chung (*.md); allowed root cho resolve_references()
├── common_docs/                         # (Tùy chọn) Thư mục tài liệu chung bổ sung được context_resolver & storage quét nếu tồn tại
├── docs/                                # (Tùy chọn) Tài liệu root bổ sung được context_resolver & storage quét nếu tồn tại
├── output-agent-scan/                   # Lưu kết quả xuất mẫu ngoài runtime
├── output-log-conversation/             # Lưu log hội thoại mẫu ngoài runtime
└── agent-document/
    ├── .env                             # Cấu hình bí mật runtime (gitignored, đọc bởi config.py & providers.py)
    ├── .env.example                     # Mẫu cấu hình tối thiểu
    ├── pyproject.toml                   # Editable package scandoc-agent (src/)
    ├── requirements.txt                 # Dependencies runtime
    ├── app.py                           # Streamlit Web UI
    ├── agent.py                         # CLI wrapper tương thích ngược
    ├── docs/                            # Workshop docs (*.md); được DraftDocumentStore.index_repository_documents() quét
    ├── src/scandoc_agent/               # Mã nguồn chính của gói scandoc-agent
    └── data/                            # Thư mục dữ liệu bền vững (gitignored toàn bộ)
        ├── scandocagent.sqlite3         # SQLite catalog: bảng documents, document_sections, document_links (storage.py)
        ├── chromadb/                    # ChromaDB PersistentClient storage cho collection scandoc_sections (vector_store_chroma.py)
        ├── uploads/                     # Bản sao file DD upload dạng <stem>-<sha256[:12]>.<md|txt> (storage.py)
        └── tts_audio/                   # File âm thanh cached dạng tts_<sha256[:14]>.wav (tts.py)
```

> [!IMPORTANT]
> Có một khác biệt nhỏ giữa hai bộ nạp tài liệu: `DraftDocumentStore.index_repository_documents()` (`storage.py`) quét cả `agent-document/docs/`, trong khi `load_repository_references()` (`context_resolver.py`) chỉ quét `input_document/`, `common_document/`, `common_docs/`, `docs/` ở thư mục gốc dự án.

---

## 2. Danh mục Biến môi trường (Environment Variables Matrix)

Tất cả các biến dưới đây được trích xuất trực tiếp từ `.env.example`, `config.py`, `providers.py` và `embeddings.py`.

| Biến môi trường | Có trong `.env.example` | Hỗ trợ trong `sync_env_and_models()` (Hot-reload) | File đọc & Giá trị mặc định | Vai trò & Thứ tự ưu tiên |
| --- | --- | --- | --- | --- |
| `GEMINI_API_KEY` | **Có** (`your_api_key_here`) | **Có** | `config.py` (`get_api_key`) | Key cho Google Gemini SDK (`AIza...`). Cũng là fallback cuối của `openai_stu` sau `OPENAI_API_KEY` và `STU_API_KEY`. Placeholder `""`, `"your_api_key_here"`, `"xxxxx"` bị từ chối. |
| `OPENAI_BASE_URL` | **Có** (đang comment `#`) | **Có** (pop nếu xóa khỏi `.env`) | `config.py` (`get_base_url`) | URL gateway tương thích OpenAI (ví dụ `https://aiportalapi.stu-platform.live/jpe`). Bắt buộc cho provider `openai_stu`; nếu có giá trị + key `sk-...`, `detect_default_provider()` & `cli.py` tự chọn OpenAI SDK. |
| `OPENAI_API_KEY` | Không | **Có** | `config.py` (`get_api_key`) | Ưu tiên #1 cho provider `openai_stu` (LiteLLM Virtual Key dạng `sk-...`). |
| `STU_API_KEY` | Không | **Có** | `config.py` (`get_api_key`) | Ưu tiên #2 cho provider `openai_stu` (alias cho `OPENAI_API_KEY`). |
| `GEMINI_BASE_URL` | Không | **Có** (pop nếu xóa khỏi `.env`) | `config.py` (`get_base_url`) | Fallback URL trong `get_base_url()` nếu `OPENAI_BASE_URL` trống. *Lưu ý:* `genai.Client()` không nhận `base_url`; đặt biến này sẽ khiến `get_base_url()` định tuyến `auto`/model discovery qua OpenAI SDK. |
| `HF_TOKEN` | Không | **Có** | `providers.py` (`resolve_provider_connection`) | Ưu tiên #1 cho Hugging Face Inference API token (`provider="huggingface"`). |
| `OLLAMA_BASE_URL` | Không | **Có** | `providers.py` (mặc định `http://127.0.0.1:11434/v1`) | Endpoint OpenAI-compatible của Ollama Local (`inspect_ollama_service` cắt `/v1` để gọi `/api/tags`). |
| `OLLAMA_MODEL` | Không | **Có** | `providers.py` (mặc định `qwen2.5-local:latest`) | Model mặc định trong `resolve_provider_connection("ollama")`. *Lưu ý:* Sidebar `app.py` dùng danh sách từ `/api/tags` hoặc `DEFAULT_OLLAMA_MODEL` chứ không đọc `OLLAMA_MODEL` trực tiếp. |
| `HUGGINGFACEHUB_API_TOKEN` | Không | **Không (Drift)** | `providers.py` (`resolve_provider_connection`) | Fallback token cho `huggingface` nếu `HF_TOKEN` trống. |
| `HF_LLM_MODEL` | Không | **Không (Drift)** | `providers.py` (mặc định `Qwen/Qwen2.5-72B-Instruct`) | Ghi đè `default_model` trong `resolve_provider_connection("huggingface")`. Sidebar `app.py` giữ ô nhập mặc định `DEFAULT_HF_LLM_MODEL`. |
| `HF_EMBEDDING_MODEL` | Không | **Không (Drift)** | `embeddings.py` (`embed_texts`, mặc định rỗng) | Tên model Hugging Face `AutoModel` để tạo dense vector (nếu `OPENAI_EMBEDDING_API_KEY` trống). |
| `OPENAI_EMBEDDING_API_KEY` | Không | **Không (Drift)** | `embeddings.py` (`embed_texts`, mặc định rỗng) | API key bật backend embedding OpenAI (ưu tiên cao nhất khi `backend="auto"`). |
| `OPENAI_EMBEDDING_BASE_URL` | Không | **Không (Drift)** | `embeddings.py` (`embed_texts`, mặc định rỗng) | Base URL tùy chỉnh cho endpoint OpenAI Embeddings. |
| `OPENAI_EMBEDDING_MODEL` | Không | **Không (Drift)** | `embeddings.py` (mặc định `text-embedding-3-small`) | Tên model truyền vào `client.embeddings.create(model=...)`. |

### Các điểm Config Drift & Khoảng trống Hot-Reload đã xác minh

1. **6 biến bị thiếu khỏi cả `.env.example` lẫn `sync_env_and_models()`**:
   `HUGGINGFACEHUB_API_TOKEN`, `HF_LLM_MODEL`, `HF_EMBEDDING_MODEL`, `OPENAI_EMBEDDING_API_KEY`, `OPENAI_EMBEDDING_BASE_URL`, `OPENAI_EMBEDDING_MODEL` chỉ được đọc trực tiếp bằng `os.getenv(...)` trong `providers.py` và `embeddings.py`. Nút **Nạp lại .env & Kiểm tra quyền Token** trên Sidebar **không** cập nhật 6 biến này nếu sửa `.env` khi app đang chạy; cần khởi động lại tiến trình Streamlit.
2. **Xóa biến khỏi `.env` không tự xóa khỏi `os.environ` (trừ URL)**:
   Trong `sync_env_and_models()` (`config.py` dòng 235–238), chỉ `OPENAI_BASE_URL` và `GEMINI_BASE_URL` có nhánh `os.environ.pop(env_key, None)` khi bị xóa/comment khỏi `.env`. Nếu xóa `GEMINI_API_KEY`, `OPENAI_API_KEY`, `STU_API_KEY`, `HF_TOKEN`, `OLLAMA_BASE_URL` hoặc `OLLAMA_MODEL` trong `.env`, giá trị cũ vẫn tồn tại trong `os.environ` cho tới khi restart tiến trình.
3. **`embeddings.py` không tự gọi `load_dotenv()`**:
   Nếu gọi `embed_texts()` độc lập (ví dụ trong script riêng không import `config`/`providers` trước), cần tự nạp `.env` hoặc export biến môi trường trước khi chạy.
4. **Cache vector in-memory (`_VECTOR_CACHE`, `_HF_EMBED_CACHE`, `_INDEXED_SIGNATURES`)**:
   Khi thay đổi `HF_EMBEDDING_MODEL` hoặc `OPENAI_EMBEDDING_MODEL`, phải restart tiến trình và xóa `data/chromadb/` nếu số chiều (dimension) vector thay đổi.

---

## 3. Kịch bản Triển khai (Deployment Profiles)

### Profile A: Local Online Mode (Windows PowerShell + Cloud APIs)

Phù hợp cho phát triển và demo có kết nối Internet sử dụng **OpenAI SDK (STU Gateway)**, **Google Gemini SDK** hoặc **Hugging Face Inference**.

1. **Cài đặt môi trường từ `agent-document/`** (theo `agent-document/README.md`):
   ```powershell
   Set-Location agent-document
   python -m venv .venv
   .\.venv\Scripts\Activate.ps1
   python -m pip install -r requirements.txt
   python -m pip install -e .
   Copy-Item .env.example .env
   ```
2. **Cấu hình `.env` theo đúng loại key & provider**:
   - **Nếu dùng OpenAI SDK (STU Gateway) — `openai_stu`:**
     - Bắt buộc đặt `OPENAI_BASE_URL` (ví dụ `https://aiportalapi.stu-platform.live/jpe`) và key bắt đầu bằng **`sk-...`** trong `OPENAI_API_KEY` (hoặc `STU_API_KEY`).
     - Mã nguồn (`providers.py`, `config.py`) kiểm tra nghiêm ngặt `resolved_key.startswith("sk-")`; key Google hoặc token OAuth (`AQ....`) sẽ bị chặn sớm với lỗi 401 định dạng token.
   - **Nếu dùng Google Gemini SDK — `gemini`:**
     - Đặt Google AI Studio API key (thường bắt đầu bằng **`AIza...`**) vào `GEMINI_API_KEY` và **comment/xóa** `OPENAI_BASE_URL` nếu muốn `detect_default_provider()` hoặc CLI `agent.py` tự nhận diện `gemini`.
     - Key dạng `sk-...` sẽ bị `resolve_provider_connection("gemini")` từ chối ngay; token dạng `AQ....` cũng không hợp lệ với Google Gemini SDK.
   - **Nếu dùng Hugging Face Inference — `huggingface`:**
     - Đặt `HF_TOKEN` trong `.env` (mặc định dùng `Qwen/Qwen2.5-72B-Instruct`).
3. **Khởi chạy Web UI**:
   ```powershell
   Set-Location agent-document
   python -m streamlit run app.py --server.address 127.0.0.1
   ```
   Trong Sidebar giữ **Chế độ hoạt động = `Online Mode`**. Có thể chọn RAG mode `hybrid`, `embedding` hoặc `bm25`, và bật `Auto TTS (.wav)` (tải `facebook/mms-tts-vie` từ Hugging Face Hub ở lần chạy đầu).

### Profile B: Local Offline Air-Gapped Mode (Ollama + ChromaDB + Local Fallbacks)

Phù hợp cho môi trường nội bộ không ra Internet hoặc không được phép gửi tài liệu lên cloud.

1. **Cơ chế Guardrail trong mã nguồn (`providers.py`, `app.py`)**:
   - Khi chuyển Sidebar sang **`Offline Mode`** (`online_mode=False`), `inspect_provider_readiness()` và `resolve_provider_connection()` **chặn cứng** mọi provider cloud (`openai_stu`, `gemini`, `huggingface`). Chỉ cho phép `Ollama (Local Offline)` (`ollama`) + `ChromaDB` nội bộ.
2. **Khởi chạy và nạp model Ollama cục bộ**:
   ```powershell
   # Terminal 1: Khởi chạy dịch vụ Ollama trên cổng mặc định 11434
   ollama serve

   # Terminal 2: Tải sẵn model khi còn kết nối mạng (hoặc import từ máy khác)
   ollama pull qwen2.5-local:latest
   # Hoặc model nhẹ được gợi ý trong thông báo lỗi của providers.py:
   ollama pull llama3.2
   ```
   - Địa chỉ mặc định trong `providers.py`: `OLLAMA_BASE_URL=http://127.0.0.1:11434/v1` (có thể trỏ tới máy LAN khác trong `.env`).
   - Khi chạy với `provider="ollama"`, `gemini_client.py` tự động áp dụng cấu hình tiết kiệm tài nguyên cho CPU/local: `num_ctx=4096`, `num_predict=750` (generate) / `512` (chat), `repeat_penalty=1.18`, cắt gọn tài liệu chính còn `6000` ký tự kèm top-2 đoạn trích RAG (`450` ký tự/đoạn), và dùng 1 lượt truy vấn RAG + JSON thay cho multi-turn function calling.
3. **Đảm bảo vận hành hoàn toàn offline cho Embedding & TTS**:
   - **Embedding mặc định không cần mạng**: Khi không đặt `OPENAI_EMBEDDING_API_KEY` và `HF_EMBEDDING_MODEL`, `embeddings.py` dùng `_semantic_hash_vector` (384 chiều, `blake2b` + cụm từ đồng nghĩa Việt–Anh `_SEMANTIC_CONCEPT_CLUSTERS`), không gọi mạng và không tải model. Lưu ý `embed_texts(backend="auto")` ưu tiên OpenAI embedding key rồi mới tới HF model; retrieval hiện chưa truyền cờ `online_mode` xuống embedding layer, nên không đặt hai biến này nếu yêu cầu air-gapped nghiêm ngặt.
   - **TTS không gọi mạng trong Offline Mode**: `app.py` truyền `allow_remote_model=online_mode` (`False` khi Offline) vào `synthesize_speech_to_wav()`. Khi `allow_remote_model=False`, `tts.py` bỏ qua `_load_hf_vits_model()` và dùng trực tiếp `_synthesize_fallback_waveform()` (`local_waveform_fallback`) để xuất file `.wav` cục bộ vào `agent-document/data/tts_audio/`.
   - **Nếu muốn dùng HF Embedding/VITS thật trong môi trường air-gapped**: Cần tải trước model vào cache Hugging Face (`HF_HOME` / `TRANSFORMERS_CACHE`) từ máy có mạng và copy sang, đồng thời thiết lập `HF_HUB_OFFLINE=1` và `TRANSFORMERS_OFFLINE=1` ở cấp OS (tính năng của `huggingface_hub`/`transformers`).
   - **Lưu ý giới hạn CLI (`agent.py` / `cli.py`)**: `cli.py` hiện chỉ hỗ trợ `OpenAI` gateway (`base_url` + key `sk-...`) hoặc `genai.Client`; chưa hỗ trợ cờ `--provider ollama` hay guardrail Offline Mode như Streamlit Web UI.

### Profile C: Kiến trúc Container hóa / Production Readiness (Đề xuất mục tiêu)

> [!WARNING]
> **Trạng thái hiện tại:** Repository **chưa có** `Dockerfile`, `docker-compose.yml` hay manifest triển khai production. Phần dưới đây là **kiến trúc mục tiêu được đề xuất** dựa trên các ràng buộc thực tế của mã nguồn hiện tại.

1. **Tách dịch vụ (Multi-container Docker Compose / Kubernetes Pod)**:
   - **`scandoc-app` (Streamlit Container)**:
     - Base image `python:3.10-slim`, cài `requirements.txt` và `pip install -e .` trong `/app/agent-document`.
     - Entrypoint: `python -m streamlit run app.py --server.address 0.0.0.0 --server.port 8501` (local README hiện bind `127.0.0.1`).
     - Mount volume bền vững tại `/app/agent-document/data` (lưu `scandocagent.sqlite3`, `chromadb/`, `uploads/`, `tts_audio/`) và mount read-only cho `input_document/`, `common_document/`.
   - **`ollama` (hoặc `vllm` OpenAI-compatible Sidecar/Service)**:
     - Container riêng chạy `ollama serve` (expose nội bộ cổng `11434`, mount volume model `/root/.ollama`), cấu hình cho app qua `OLLAMA_BASE_URL=http://ollama:11434/v1` (hoặc `OPENAI_BASE_URL` nếu dùng vLLM).
   - **Embedding / TTS Cache hoặc Service riêng**:
     - Gắn shared read-only volume `HF_HOME` chứa sẵn trọng số `facebook/mms-tts-vie` (và model embedding nếu dùng `HF_EMBEDDING_MODEL`) để tránh cold-start tải hàng trăm MB khi container khởi động, hoặc tách endpoint embedding riêng cấu hình qua `OPENAI_EMBEDDING_BASE_URL` + `OPENAI_EMBEDDING_API_KEY`.
2. **Nâng cấp lưu trữ & trạng thái để scale ngang (Các điểm nghẽn hiện tại cần xử lý trước khi lên Production)**:
   - **Vector DB:** Hiện dùng `chromadb.PersistentClient` nhúng cùng tiến trình (`agent-document/data/chromadb/`) và cache `_CLIENT_CACHE` / `_INDEXED_SIGNATURES` trong RAM. Khi chạy nhiều replica cần chuyển sang Chroma Server (`HttpClient`) hoặc vector DB tập trung (pgvector/Qdrant).
   - **Database & Session:** `DraftDocumentStore` dùng SQLite file đơn (`scandocagent.sqlite3`), còn `workspaces`, `terminal_logs` và `ModelRequestLimiter` (RPD/RPM) đang giữ trong bộ nhớ tiến trình Streamlit. Triển khai đa người dùng thực tế cần PostgreSQL, Redis/distributed rate limiter và cơ chế dọn dẹp `data/uploads/`, `data/tts_audio/`, `workspace_tag` UUID cũ.
   - **Quản lý Secrets:** Không COPY `.env` vào Docker image; truyền qua Docker Secrets / `--env-file` / Kubernetes Secret lúc runtime, và lưu ý mọi thay đổi 6 biến env ngoài danh sách `sync_env_and_models()` đòi hỏi rolling restart container.

---

## 4. Vận hành, Reset Index & Xử lý Sự cố (Operations & Troubleshooting Runbook)

### 4.1. Lệnh kiểm tra sức khỏe & vận hành chuẩn

Thực thi các lệnh từ thư mục `agent-document/` (sau khi đã kích hoạt `.venv`):

```powershell
Set-Location agent-document

# 1. Chạy bộ kiểm thử tự động (toàn bộ API LLM được mock, không tốn quota/key)
python -m unittest discover -s tests -v
# Hoặc dùng pytest:
pytest -q tests

# 2. Khởi chạy Web UI cục bộ (mặc định bind 127.0.0.1:8501)
python -m streamlit run app.py --server.address 127.0.0.1

# 3. Chạy CLI hỏi đáp đơn lẻ hoặc tương tác (mặc định --file docs/design_auth_01.md, --model gemini-3.5-flash-lite)
python agent.py --file ..\input_document\design_auth_03.md --question "Endpoint đăng ký là gì?"
python agent.py --file ..\input_document\design_auth_01.md --model gemini-3.5-flash-lite

# 4. Kiểm tra nhanh Ollama Local đang chạy & danh sách model đã tải (nếu dùng Offline Mode)
Invoke-RestMethod http://127.0.0.1:11434/api/tags
```

**Dấu hiệu hệ thống khỏe mạnh trên UI Sidebar (`Thư viện & Vector Store`):**
- `Repo Docs` > 0 và `Chunks` > 0.
- Dòng trạng thái hiển thị `Vector: PersistentClient (Cosine HNSW) · SQLite: scandocagent.sqlite3` (nếu hiện `In-Memory Cosine Store` nghĩa là `chromadb` đang bị fallback về RAM).
- Khi chọn `Ollama (Local Offline)`, hiển thị `✅ Dịch vụ Ollama đang hoạt động tại http://127.0.0.1:11434 (<N> model cục bộ).`

### 4.2. Quy trình Reset dữ liệu & Re-index an toàn

| Tình huống | Quy trình an toàn | Lý do kỹ thuật trong mã nguồn |
| --- | --- | --- |
| **Cập nhật/thêm/xóa file `.md` trong `input_document/`, `common_document/`, `common_docs/`, `docs/`** (giữ nguyên embedding backend) | Bấm **Quét lại tài liệu & Cập nhật ChromaDB** trên Sidebar UI (`btn-rescan-repo`). | `DraftDocumentStore.index_repository_documents()` cập nhật SQLite catalog; khi references được index lại, `ChromaVectorStore.index_references()` xóa chunk stale trong đúng `workspace_tag` + `index_scope` rồi upsert chunk hiện hành. |
| **Triển khai phiên bản chunker mới** (giữ nguyên embedding backend/dimension) | Khởi động lại app và quét lại repository; với tài liệu upload, chạy lại phân tích hoặc truy vấn `embedding`/`hybrid` để index lại references của workspace đó. | Chunk IDs mới được đối chiếu với dữ liệu hiện có trong cùng workspace và scope, nên chunk cũ được thay thế khi scope được index lại. Workspace UUID cũ không được tự dọn khi tab bị đóng/xóa; dữ liệu của nó có thể còn trong `data/chromadb/` cho tới khi reset toàn bộ Chroma. |
| **Đổi mô hình/chiều Embedding** (ví dụ bật `HF_EMBEDDING_MODEL` hoặc `OPENAI_EMBEDDING_API_KEY`) hoặc **dọn chunk UUID mồ côi** (`workspace_tag`) | 1. Dừng Streamlit (`Ctrl+C`).<br>2. Sao lưu nếu cần, rồi xóa thư mục `agent-document/data/chromadb/`.<br>3. Khởi động lại Streamlit để tạo lại index. | Collection vẫn là `scandoc_sections` dùng chung, không có namespace theo backend/model/dimension. Chroma có thể từ chối vector sai dimension (vd. 384-d so với 1536-d); các workspace UUID cũ cũng không có thao tác dọn riêng trên UI. |
| **Reset toàn bộ dữ liệu ứng dụng (Fresh State)** | 1. Dừng Streamlit (`Ctrl+C`).<br>2. Sao lưu nếu cần, rồi xóa `agent-document/data/scandocagent.sqlite3`, `data/chromadb/`, `data/uploads/`, `data/tts_audio/`.<br>3. Khởi động lại Streamlit. | Giải phóng SQLite file lock, xóa draft uploads/audio cache và mọi vector workspace còn lưu; schema SQLite và index repository được dựng lại từ đầu. |
| **Chỉ dọn cache file âm thanh TTS** | Xóa các file `tts_*.wav` trong `agent-document/data/tts_audio/`. | File `.wav` được đặt tên theo hash nội dung và tạo lại tự động khi bật TTS hoặc bấm `🔊 Đọc (.wav)`. |

### 4.3. Ma trận xử lý sự cố (Troubleshooting Matrix)

| Triệu chứng / Thông báo lỗi (verified từ code) | Nguyên nhân gốc (`file` tham chiếu) | Cách khắc phục |
| --- | --- | --- |
| `Lỗi xác thực 401 (Sai định dạng Token cho STU Gateway)` / `LiteLLM Virtual Key expected... expected to start with 'sk-'` | Chọn `openai_stu` nhưng key trong `.env` không bắt đầu bằng `sk-` (`config.py`, `providers.py`, `gemini_client.py`). | Điền Virtual Key `sk-...` vào `OPENAI_API_KEY` hoặc `STU_API_KEY` trong `.env`, rồi bấm **Nạp lại .env & Kiểm tra quyền Token**; hoặc đổi Provider sang `Google Gemini SDK`. |
| `Lỗi xác thực API Key: Key hiện tại không hợp lệ cho Google Gemini SDK` / `API key hiện tại có dạng 'sk-...'` | Chọn `gemini` nhưng key đang là `sk-...` của STU hoặc token OAuth/Vertex `AQ....` (`config.py`, `providers.py`). | Nếu dùng key `sk-...`, chuyển Provider sang `OpenAI SDK (STU Gateway)` kèm `OPENAI_BASE_URL`; nếu dùng Gemini trực tiếp, lấy key `AIza...` từ Google AI Studio gán vào `GEMINI_API_KEY`. |
| `Lỗi quyền truy cập Model (403)` / `key_model_access_denied` / `400 invalid model` / `404 model_not_found` | Token STU/LiteLLM hiện tại không được cấp quyền truy cập model đã chọn (`config.py`, `gemini_client.py`, `app.py`). | Xem danh sách `✅ Model Token hỗ trợ` ngay dưới dropdown Model trên Sidebar (từ `TOKEN_SUPPORTED_MODELS`) và chọn model có dấu `✅`, hoặc cập nhật token mới trong `.env` và reload. |
| Cảnh báo `Token Discovery Error` trên Sidebar | `fetch_available_models()` thất bại khi khởi động hoặc reload `.env` (`LAST_MODEL_DISCOVERY_ERROR` trong `config.py`, `app.py`). | Kiểm tra kết nối tới `OPENAI_BASE_URL` / Gemini API và tính hợp lệ của key trong `.env`, sau đó bấm **Nạp lại .env & Kiểm tra quyền Token**. |
| `Không phát hiện dịch vụ Ollama Local tại http://127.0.0.1:11434` / `Lỗi kết nối Ollama Local` | Chưa cài hoặc chưa chạy `ollama serve`, hoặc sai cổng `OLLAMA_BASE_URL` (`providers.py` probe `/api/tags` timeout `0.6s`; `gemini_client.py` fail-fast không retry). | Mở terminal chạy `ollama serve` (hoặc bật Ollama Desktop), kiểm tra `Invoke-RestMethod http://127.0.0.1:11434/api/tags`, hoặc chuyển sang `Online Mode`. |
| `Lỗi Model Ollama (404)` / `Dịch vụ Ollama đang chạy ... nhưng chưa có model nào được tải` | Ollama đang chạy nhưng chưa pull model yêu cầu (`providers.py`, `gemini_client.py`). | Chạy `ollama pull <tên_model>` (ví dụ `ollama pull llama3.2` hoặc `ollama pull qwen2.5-local:latest`) rồi chọn lại model trên Sidebar. |
| `Đang bật Offline Mode: không được phép gọi cloud provider ...` | Bật `Offline Mode` nhưng vẫn để Provider là `gemini`, `openai_stu` hoặc `huggingface` (`providers.py`, `app.py`). | Chuyển LLM Provider sang `Ollama (Local Offline)` hoặc bật lại `Online Mode`. |
| `Gemini đang quá tải (503)` / `Model gateway đang quá tải (500/502/503/504)` | Lỗi tạm thời phía API server sau 2 lần retry cách nhau 1s và 2s (`_CHAT_RETRY_DELAYS_SECONDS = (1, 2)` trong `gemini_client.py`). | Đợi vài phút rồi thử lại, hoặc chọn model nhẹ hơn / provider khác. |
| `Model ... đã đạt giới hạn X request trong 1 phút / 24 giờ` | Vượt bộ đếm quota in-memory `ModelRequestLimiter` trong `config.py` (vd. `gemini-3.8-flash`: 20 RPD / 5 RPM; `gemini-3.5-flash-lite`: 500 RPD / 15 RPM). | Đợi hết cửa sổ 1 phút (với RPM), đổi model khác, hoặc restart tiến trình app để reset bộ đếm cục bộ (lưu ý không reset quota phía Google). |
| Đã sửa `HF_EMBEDDING_MODEL` / `OPENAI_EMBEDDING_*` / `HF_LLM_MODEL` trong `.env` và bấm Reload nhưng không có tác dụng | `sync_env_and_models()` chỉ hot-reload 8 biến LLM chính, bỏ qua 6 biến embedding/HF phụ (`config.py`). | Khởi động lại hoàn toàn tiến trình Streamlit (`Ctrl+C` rồi `streamlit run app.py`). Nếu đổi loại embedding, xóa `agent-document/data/chromadb/` trước khi khởi chạy lại. |
| Sidebar hiển thị `Vector: In-Memory Cosine Store` | Thiếu gói `chromadb` hoặc `chromadb.PersistentClient(path=...)` lỗi quyền ghi/hỏng dữ liệu (`vector_store_chroma.py`). | Kiểm tra `pip show chromadb` trong `.venv`, kiểm tra quyền ghi tại `agent-document/data/chromadb/`, hoặc xóa thư mục `chromadb/` bị hỏng rồi khởi động lại. |
| Audio phát ra tiếng sóng tone (`⚠️ Voice Output: Local Waveform Fallback (.wav)`) | Đang ở `Offline Mode` (`allow_remote_model=False`), thiếu `transformers`/`torch`, hoặc không tải được `facebook/mms-tts-vie` (`tts.py`, `app.py`). | Chuyển sang `Online Mode` (hoặc đảm bảo `transformers` + `torch` đã cài và model `facebook/mms-tts-vie` đã được cache sẵn trong Hugging Face cache). |
