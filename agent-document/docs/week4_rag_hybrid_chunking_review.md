# Đánh giá RAG Hybrid và cách chia chunk hiện tại

## Kết luận nhanh

- **Đã có Hybrid search:** BM25 và vector search chạy riêng, sau đó hợp nhất bằng Reciprocal Rank Fusion (RRF).
- **Đã có metadata:** lưu nguồn, đường dẫn, section, loại tài liệu, role và workspace. Có lọc theo workspace và danh sách nguồn được phép.
- **Chưa có bộ lọc metadata theo “khu vực” nội dung một cách linh hoạt:** `doc_kind` có hỗ trợ trong vector store nhưng hybrid caller không truyền bộ lọc này; `section`, `role` và `source_path` cũng không được dùng làm điều kiện lọc trong truy vấn hiện tại.
- **Chunking đang theo section Markdown, không theo số token/ký tự có overlap.** Nội dung mỗi section bị cắt tối đa 1.600 ký tự; conversation log còn được tách thêm theo lượt User.
- Vì vậy, text có trong output vẫn có thể không xuất hiện trong kết quả search/context. Có thể do query không khớp ranking, ngưỡng lọc, giới hạn top-K, hoặc chunk theo section quá rộng/cắt mất đoạn. Không thể xác định nguyên nhân chính xác cho ảnh nếu không có query thực tế và kết quả retrieval/log của lượt đó.

## Vì sao text thấy trong output mà chat lại báo không tìm thấy?

Luồng hỏi đáp thêm output của role hiện tại vào `search_references` dưới dạng `GENERATED_OUTPUT_LABEL` — xem [`gemini_client.py`](../src/scandoc_agent/gemini_client.py#L571). Prompt yêu cầu model dùng đoạn trích lấy qua `search_internal_docs` trước khi kết luận, kể cả khi câu hỏi liên quan output — xem [`prompts.py`](../src/scandoc_agent/prompts.py#L132).

Trong ảnh, đoạn text được tô sáng nằm trong output đang xem. Việc nó hiện trên trang không bảo đảm nó được retrieval trả về: model cần gọi tool bằng một query; retrieval chỉ trả một số section đứng đầu. Nếu section chứa câu đó không nằm trong top-K hoặc bị lọc ở một nhánh retrieval, model bị prompt yêu cầu trả lời `answerable=false` thay vì tự dùng phần đang hiển thị trên UI.

> Có thể kiểm tra cụ thể một lần chat bằng log `[TOOL] Gọi search_internal_docs(query=...)`, số đoạn `[TOOL] Tìm thấy ...`, rồi so sánh `matches` với source/section được trả về. Ảnh hiện tại không cho thấy query do model tạo hay payload tool, nên chưa thể quy kết chắc chắn là lỗi metadata, ranking hay prompt.

Các yếu tố trong code có thể làm mất hit:

1. **Query BM25 khá khắt khe.** Tokenizer bỏ stopwords; BM25 yêu cầu tối thiểu một/tối đa hai term khớp tùy độ dài query và bỏ score thấp hơn 40% score tốt nhất — xem [`retrieval.py`](../src/scandoc_agent/retrieval.py#L78), [`retrieval.py`](../src/scandoc_agent/retrieval.py#L293).
2. **Vector search có giới hạn lấy ứng viên.** Mặc định gọi tối đa `max_results * 2` (ít nhất 5), rồi loại similarity dưới `0.16` và gộp trùng theo source+section — xem [`vector_store_chroma.py`](../src/scandoc_agent/vector_store_chroma.py#L318).
3. **Hybrid nhận tối đa 5 hit từ mỗi nhánh rồi chỉ trả tối đa 5 kết quả RRF.** Kết quả được gộp theo đúng cặp `(source, section)`; hai nhánh cùng tìm thấy section sẽ cộng điểm — xem [`retrieval.py`](../src/scandoc_agent/retrieval.py#L393), [`retrieval.py`](../src/scandoc_agent/retrieval.py#L420).
4. **Model có thể tạo query khác nguyên văn câu đang bôi sáng.** Search không chạy kiểu substring search toàn văn bản; nó dùng token BM25 và embedding.
5. **Index Chroma có khả năng giữ chunk cũ.** ID chunk chứa hash nội dung mới và code `upsert` bản mới, nhưng luồng index này không xóa ID cũ trước khi upsert. Với cùng `source_name`/section, kết quả cũ có thể còn trong collection; dedup chỉ giữ hit đầu tiên theo khoảng cách — xem [`vector_store_chroma.py`](../src/scandoc_agent/vector_store_chroma.py#L234), [`vector_store_chroma.py`](../src/scandoc_agent/vector_store_chroma.py#L309), [`vector_store_chroma.py`](../src/scandoc_agent/vector_store_chroma.py#L368). Đây là rủi ro code hiện tại, không khẳng định nó gây ra đúng ảnh.

### Lưu ý về nội dung source

Output được đưa vào retrieval cho câu hỏi chat hiện tại, nhưng chỉ trong bộ `references` đang truyền vào `answer_question`. Search không tự quét mọi nội dung đang mở trên trình duyệt. Nếu đoạn text chỉ nằm trong trang/UI hoặc output khác không nằm trong references của workspace/role hiện tại thì search không thể thấy nó.

## Hybrid hiện đang đánh metadata thế nào?

### Metadata lưu cho mỗi chunk

Với chunk section, Chroma lưu:

```python
{
    "source_name": reference.name,
    "source_path": reference.source_path,
    "section": section.title,
    "doc_kind": doc_kind,
    "role": role,
    "workspace_tag": workspace_tag,
}
```

Đoạn tạo metadata nằm trong [`vector_store_chroma.py`](../src/scandoc_agent/vector_store_chroma.py#L262). `doc_kind` được phân loại thành `output`, `chat_log`, `dd`, `common` hoặc mặc định `repo` theo label/tên/đường dẫn — xem [`vector_store_chroma.py`](../src/scandoc_agent/vector_store_chroma.py#L37). Giá trị role mặc định khi index là `shared`; workspace được truyền riêng.

Ngoài metadata dạng field, text embedding được “làm giàu” bằng `Source`, `Category`, `Role`, `Section`, `Content` — xem [`embeddings.py`](../src/scandoc_agent/embeddings.py#L145). Phần này ảnh hưởng embedding similarity; nó không tự tạo bộ lọc cứng.

### Metadata thực sự được dùng làm filter

`ChromaVectorStore.search` luôn lọc `workspace_tag`; có thể lọc `doc_kind` nếu caller truyền; và lọc `source_name` theo `$eq` hoặc `$in` khi có `allowed_sources` — xem [`vector_store_chroma.py`](../src/scandoc_agent/vector_store_chroma.py#L334).

Nhánh embedding gọi search với `allowed_sources` bằng tên của toàn bộ references hiện tại — xem [`retrieval.py`](../src/scandoc_agent/retrieval.py#L365). Do đó filter thực tế trong hybrid là **workspace + tập source được phép**. `doc_kind` không được truyền từ nhánh này; `section`, `role` và `source_path` hiện là metadata lưu kèm, không phải filter truy vấn.

BM25 hoàn toàn tìm trên `references` được truyền vào, không đọc metadata của Chroma. Sau đó RRF hợp nhất thứ hạng hai nhánh — xem [`retrieval.py`](../src/scandoc_agent/retrieval.py#L434).

## Chunking hiện tại

### BM25

Parser tạo section từ các heading Markdown — xem [`markdown_parser.py`](../src/scandoc_agent/markdown_parser.py#L76). BM25 lấy direct content của từng section, dừng ở heading con kế tiếp (trừ conversation log), rồi cắt excerpt tối đa 1.600 ký tự. Tiêu đề section được tính trọng số gấp đôi khi token hóa — xem [`retrieval.py`](../src/scandoc_agent/retrieval.py#L94) và [`retrieval.py`](../src/scandoc_agent/retrieval.py#L190).

### Embedding/Chroma

Index mỗi section Markdown thành một chunk. Nội dung body tối đa 1.600 ký tự; không thấy cấu hình chunk theo token, cửa sổ trượt hay overlap trong đường code này — xem [`vector_store_chroma.py`](../src/scandoc_agent/vector_store_chroma.py#L204) và [`vector_store_chroma.py`](../src/scandoc_agent/vector_store_chroma.py#L247). Với chat log, code index section và index thêm từng lượt bắt đầu bằng `## User`; body lượt cũng bị giới hạn 1.600 ký tự — xem [`vector_store_chroma.py`](../src/scandoc_agent/vector_store_chroma.py#L276).

**Tác động:** section dài có thể bị cắt cụt; section ngắn có thể quá ít ngữ cảnh; section chứa nhiều bảng/hàng test case có thể gom nhiều chủ đề vào cùng một vector. Không có overlap nên câu bị chia ranh giới section khó được tìm bằng chunk lân cận.

## Đánh giá theo yêu cầu cải thiện

| Yêu cầu | Hiện trạng | Đánh giá |
|---|---|---|
| Hybrid BM25 + embedding | Có, RRF trên top hits của hai nhánh | Đáp ứng mức nền |
| Metadata nguồn/workspace/loại/section/role | Được lưu | Có dữ liệu nền để cải thiện |
| Metadata giới hạn khu vực tìm kiếm | Workspace và allowed source có filter; doc_kind được hỗ trợ nhưng chưa được caller dùng; không có filter section/role | Chưa đáp ứng đầy đủ |
| Chunking có kích thước/overlap kiểm soát | Chunk theo Markdown heading, cắt cứng 1.600 ký tự, không overlap | Chưa đáp ứng nếu cần retrieval ổn định cho tài liệu dài/bảng dày |
| Giải thích một hit bị bỏ ở bước nào | Có log query và số hit tổng, không log hit/score/filter từng nhánh | Chưa đủ để debug chính xác từ UI |

## Ba chế độ RAG và thử trên `design_auth_01.md`

### Ý nghĩa và đánh giá kỹ thuật

| Chế độ | Cách chạy trong code | Đánh giá kỹ thuật và hiệu quả dự kiến |
|---|---|---|
| **BM25 Lexical** | Tách tài liệu thành section; token hóa, bỏ stopwords, tính BM25 với `k1=1.5`, `b=0.75`; tăng trọng số title bằng cách lặp token title 2 lần. | Đây là triển khai BM25 theo section hợp lý cho từ khóa, mã lỗi, endpoint và tên field. Tokenizer/stopwords là custom nên query viết tắt/sai chính tả có thể miss. Mỗi lần query vẫn quét lại sections để tính tần suất; tốt cho bộ tài liệu nhỏ, chưa phải inverted index tối ưu cho corpus lớn. Xem [`retrieval.py`](../src/scandoc_agent/retrieval.py#L78) và [`retrieval.py`](../src/scandoc_agent/retrieval.py#L190). |
| **Embedding Semantic** | Lập vector section, cosine search, lấy ứng viên rồi lọc similarity tối thiểu `0.16`; Chroma native được cấu hình cosine nếu có. | Luồng vector/cosine là cách làm hợp lệ. Tuy nhiên môi trường benchmark lần này không có package ChromaDB, không có biến cấu hình HF/OpenAI embedding; vì vậy thực tế dùng fallback in-memory và `_semantic_hash_vector` 384 chiều (hash từ, bigram, character trigram và concept thủ công), không phải pretrained multilingual embedding. Có thể chạy được offline nhưng khả năng hiểu paraphrase chưa tương đương model embedding đã huấn luyện. Xem [`embeddings.py`](../src/scandoc_agent/embeddings.py#L185), [`embeddings.py`](../src/scandoc_agent/embeddings.py#L254), [`vector_store_chroma.py`](../src/scandoc_agent/vector_store_chroma.py#L78). |
| **Hybrid** | Chạy BM25 và embedding riêng, lấy tối đa 5 hit mỗi nhánh rồi hợp nhất theo Reciprocal Rank Fusion: `1 / (60 + rank)`; cùng source+section thì cộng điểm. | RRF là phương pháp rank fusion đúng và phù hợp khi score của hai nhánh không cùng thang đo. Đây là baseline hợp lý, không bảo đảm luôn tốt hơn từng nhánh: candidate pool nhỏ, embedding fallback yếu, hai nhánh có thể trả section trùng và hiện không có reranker. Xem [`retrieval.py`](../src/scandoc_agent/retrieval.py#L393). |

Trong phiên benchmark, module không tìm thấy native ChromaDB, `HF_EMBEDDING_MODEL` và `OPENAI_EMBEDDING_API_KEY` không được cấu hình. Do đó kết quả dưới đây là **BM25 vs local semantic-hash vector vs RRF**, không phải đánh giá Chroma HNSW hoặc model Hugging Face/OpenAI. UI cũng có thể báo `In-Memory Cosine Store` ở chế độ fallback. Nếu cấu hình backend khác, chất lượng/latency embedding sẽ khác.

### Kết quả retrieval thực nghiệm

Chạy cùng 5 câu hỏi có căn cứ trong bản [`design_auth_01.md`](design_auth_01.md) qua cả ba mode; mỗi mode dùng cùng một `ResolvedReference`, `max_results=5` mặc định và cùng workspace tag. Đánh dấu hit đúng khi kết quả chứa section có bằng chứng cho câu hỏi.

| Câu hỏi thử | Section kỳ vọng | BM25 | Embedding | Hybrid |
|---|---|---:|---:|---:|
| BR-02: Sai mật khẩu quá 5 lần thì tạm khóa bao lâu? | `5. Xử lý ngoại lệ & Quy tắc nghiệp vụ` | Hạng 1 | Hạng 1 | Hạng 1 |
| Diễn đạt lại: “Khi nào bị khóa nick do gõ sai pass?” | `5. Xử lý ngoại lệ & Quy tắc nghiệp vụ` | Hạng 1 | Hạng 1 | Hạng 1 |
| Email không tồn tại hoặc mật khẩu sai thì hiện thông báo gì? | `5. Xử lý ngoại lệ & Quy tắc nghiệp vụ` | Hạng 1 | Hạng 1 | Hạng 1 |
| Quên mật khẩu điều hướng sang đâu? | `3. Đặc tả giao diện & Trường dữ liệu` | Hạng 1 | Hạng 1 | Hạng 1 |
| API login dùng endpoint nào? | `6. Đặc tả API` | Hạng 1 | Hạng 1 | Hạng 1 |

Với **5/5 câu hỏi có đáp án**, cả ba chế độ trả section liên quan ở hạng đầu trong lần chạy này. Đây là kết quả retrieval trên một tài liệu ngắn có 7 section (tính cả heading tiêu đề cấp 1), không phải đánh giá câu trả lời cuối của LLM; không đo latency, precision/recall trên bộ lớn hoặc độ ổn định qua nhiều lần chạy. Bộ test tự động hiện có cũng kiểm tra mode bằng một fixture tổng hợp cho truy vấn đăng nhập, nhưng không phải benchmark trên toàn bộ câu hỏi của `design_auth_01.md` — xem [`test_hybrid_rag_and_providers.py`](../tests/test_hybrid_rag_and_providers.py#L118).

Thử thêm câu ngoài tài liệu **“Có hỗ trợ đăng nhập bằng Google không?”**: cả ba retriever vẫn trả các section gần nhất (ví dụ tiêu đề/tổng quan/UI), thay vì trả rỗng. Đây không tự động là lỗi: retrieval xếp hạng ứng viên, không quyết định câu hỏi có trả lời được hay không. Nhưng nó có nghĩa hệ thống phải dựa vào prompt và bước answerability để từ chối; nên đánh giá riêng tỷ lệ từ chối đúng cho các câu ngoài phạm vi. Golden set hiện có các case ngoài phạm vi như TC-04/TC-05 — xem [`golden_test_set.md`](golden_test_set.md#L34).

### Kết luận theo use case

- **Từ khóa/mã chính xác** (`BR-02`, `AUTH_01`, `POST /api/v1/auth/login`, error code): BM25 có nền tảng phù hợp và nhẹ; vector đơn lẻ không có lợi thế rõ ràng.
- **Cách hỏi diễn đạt lại** (ví dụ “khóa nick”, “gõ sai pass”): cả ba tìm đúng section trong lần thử này, nhưng embedding hiện là local hash có concept thủ công, nên chưa đủ chứng minh semantic search tổng quát tốt. Cần chạy cùng câu hỏi với embedding multilingual pretrained để so sánh công bằng.
- **Hybrid** hữu ích khi BM25 và embedding bổ sung hit khác nhau. Trong bộ nhỏ này nó vẫn đúng nhưng chưa chứng minh vượt trội: cả ba đã xếp đúng section ở hạng 1.
- **Câu hỏi ngoài phạm vi** phải chấm ở lớp trả lời/guardrail, không chỉ nhìn hit retrieval. Test một vài query ngoài tài liệu cho thấy top-k vẫn có kết quả gần nhất.

## Hướng cải thiện đề xuất

1. **Thêm scope/filter vào API search** (ví dụ `doc_kind`, source cụ thể, role, tag/project) và truyền filter rõ từ workspace/role. Không dùng metadata chỉ để “đánh dấu”; phải truyền điều kiện vào `where` và kiểm tra hành vi giống nhau giữa Chroma native và fallback.
2. **Tách chunk có giới hạn token và overlap**, nhưng giữ heading/source metadata cho mỗi chunk. Với bảng test case, cân nhắc chunk theo hàng hoặc nhóm hàng và giữ header bảng trong từng chunk để mỗi case có đủ ngữ cảnh.
3. **Cho phép candidate pool lớn hơn trước RRF**, sau đó rerank hoặc lọc theo scope; hiện top-5 mỗi nhánh làm giới hạn recall.
4. **Ghi log retrieval có cấu trúc:** query, mode, từng nhánh BM25/vector, source+section, score/similarity, metadata filter, lý do loại hit, danh sách cuối. Điều này mới phân biệt được “không có trong index”, “bị filter”, “dưới ngưỡng” và “rớt top-K”.
5. **Dọn/reconcile chunk cũ khi nội dung source đổi hoặc bị xóa**, hoặc dùng namespace/index generation mới rồi thay thế atomically để tránh trộn chunk cũ và mới.
6. **Thêm golden cases cho đoạn text có thật trong generated output và bảng dài**, so sánh BM25/embedding/hybrid, kiểm tra recall@k và source accuracy trước khi đổi ngưỡng hoặc chunk strategy.

## Phạm vi kiểm tra

Đánh giá này dựa trên source hiện có trong `agent-document/src/scandoc_agent/` và `agent-document/app.py`. Chưa chạy truy vấn trên chính output trong ảnh vì ảnh không cung cấp query/tool payload, và output runtime có thể không tồn tại thành file trong repository.

## Pinecone và LangChain đã được áp dụng chưa?

### Kết luận

**Chưa thấy Pinecone hoặc LangChain được áp dụng trong source hiện tại.** Tìm toàn workspace không thấy dependency/import/API call tương ứng; `requirements.txt` khai báo `chromadb`, `transformers`, `google-genai`, `openai`, nhưng không có `pinecone-client`/`pinecone` hay package `langchain-*` — xem [`requirements.txt`](../requirements.txt#L1).

Vector store đang tích hợp là **ChromaDB local**, còn orchestration/RAG là code nội bộ của dự án. ChromaDB có trong requirements nhưng interpreter benchmark hiện tại không import được package, nên code tự rơi về fallback in-memory cosine store. Có thể kiểm tra `app.py` sidebar: nó hiển thị `PersistentClient (Cosine HNSW)` khi native store hoạt động, nếu không thì hiển thị `In-Memory Cosine Store` — xem [`app.py`](../app.py#L1377).

### Bằng chứng code đang dùng ChromaDB

1. UI khởi tạo `ChromaVectorStore` trực tiếp — [`app.py`](../app.py#L198).
2. Lúc mở app, repository references được index vào collection `repo_catalog`; khi tạo workspace, app index tài liệu và generated reference theo workspace — [`app.py`](../app.py#L1636), [`app.py`](../app.py#L779).
3. Store thử import `chromadb`; nếu có thì tạo `PersistentClient`, collection dùng cosine distance/HNSW — [`vector_store_chroma.py`](../src/scandoc_agent/vector_store_chroma.py#L27), [`vector_store_chroma.py`](../src/scandoc_agent/vector_store_chroma.py#L165).
4. Nếu native Chroma không dùng được, `_FallbackVectorCollection` giữ vector trong bộ nhớ và query bằng cosine — [`vector_store_chroma.py`](../src/scandoc_agent/vector_store_chroma.py#L78).
5. Hybrid search là pipeline tự triển khai: `search_internal_documents` gọi BM25/embedding rồi RRF — [`retrieval.py`](../src/scandoc_agent/retrieval.py#L420). Chat gọi provider SDK trực tiếp và chuyển function tool `search_internal_docs` vào retrieval — [`gemini_client.py`](../src/scandoc_agent/gemini_client.py#L624), [`gemini_client.py`](../src/scandoc_agent/gemini_client.py#L691).
6. Embedding tự chọn OpenAI API, Hugging Face Transformers hoặc local semantic-hash dựa trên cấu hình môi trường — [`embeddings.py`](../src/scandoc_agent/embeddings.py#L254). Đây không phải LangChain `Embeddings`/`VectorStore` wrapper.

### Phân biệt với kiến trúc Pinecone/LangChain

| Công nghệ | Tình trạng dự án | Bằng chứng/giải thích |
|---|---|---|
| Pinecone | Chưa tích hợp | Không có SDK, dependency, `Pinecone` client/index hoặc cấu hình Pinecone trong source. Thay vào đó là Chroma local. |
| LangChain | Chưa tích hợp | Không có package/import `langchain` hoặc chain/retriever của LangChain. Parser, chunking, BM25, embedding orchestration, vector-store adapter và RRF đều do dự án tự viết. |
| ChromaDB | Đã tích hợp trong code | `PersistentClient` + collection cosine/HNSW khi package khả dụng; có fallback in-memory nếu không khả dụng. |
| Google/OpenAI-compatible SDK | Đang dùng trực tiếp | Gemini dùng `google-genai`; provider tương thích OpenAI dùng `openai`; function calling gọi retrieval nội bộ. |

Vì vậy, khi thuyết trình không nên nói “dự án đang dùng Pinecone/LangChain”. Cách mô tả chính xác là: **“Prototype dùng custom RAG pipeline, ChromaDB local làm vector store (có in-memory fallback), kết hợp BM25 + embedding + RRF; LLM kết nối trực tiếp qua SDK.”**

### Dàn ý slide có thể dùng

**Slide: RAG stack hiện tại — Custom pipeline + ChromaDB local**

```text
Markdown references / generated output
        ↓ parse section + enrich metadata
BM25 lexical search ───────┐
                           ├─ RRF → top sections → LLM function calling → cited answer
Embedding → ChromaDB local ┘
```

- **Vector store:** ChromaDB `PersistentClient`, cosine/HNSW; fallback in-memory cosine nếu ChromaDB không cài được.
- **Retrieval:** BM25 + vector search; hợp nhất thứ hạng bằng RRF.
- **Orchestration:** code nội bộ (`retrieval.py`, `vector_store_chroma.py`), không dùng LangChain.
- **Pinecone:** chưa tích hợp; hiện không có managed vector database bên ngoài.
- **Embedding:** cấu hình được OpenAI/Hugging Face; mặc định local semantic-hash khi không có cấu hình API/model.
- **Lưu ý demo:** runtime benchmark hiện tại không có native ChromaDB và không có cấu hình HF/OpenAI embedding, nên demo đang dùng fallback in-memory/local hash. Trước khi trình bày như một stack triển khai production, cần cài và xác nhận cấu hình backend thực tế.

**Talk track ngắn:** “Hiện nhóm chưa triển khai Pinecone hay LangChain. Nhóm tự viết lớp retrieval để nhìn rõ từng bước, dùng ChromaDB local cho vector search, BM25 cho truy vấn từ khóa và RRF để hợp nhất. Thiết kế này phù hợp prototype/offline; nếu cần scale hoặc quản lý dịch vụ vector tập trung, có thể thay adapter Chroma bằng Pinecone sau này, nhưng đó là hướng mở rộng chứ chưa phải trạng thái hiện tại.”

---

## Tổng hợp & hệ thống hóa kiến thức RAG (bổ sung & mở rộng)

Phần này chuẩn hóa lại toàn bộ bức tranh kiến thức RAG theo dòng chảy thực tế và liên hệ trực tiếp với trạng thái hiện tại của `ScanDocAgent`.

### 1. Bức tranh toàn cảnh: Xâu chuỗi luồng chạy thực tế (2 pha)

Một hệ thống RAG chuẩn vận hành theo **2 pha nối tiếp nhau**:

* **Pha 1 – Nạp dữ liệu (Ingestion / Indexing Pipeline):**
  1. Tài liệu gốc đi qua **Parser + Chunking (+ Overlap)** và gắn **Metadata** (`source_name`, `section`, `doc_kind`, `role`, `workspace`...). Có thể làm thêm **Metadata Enrichment** (ghép tên file/section vào nội dung chunk).
  2. Nếu dùng Hybrid Search, dữ liệu được lập chỉ mục song song ở 2 nhánh:
     * **Nhánh ngữ nghĩa:** qua **Embedding Model** thành **Dense Vector** → lưu vào **Vector DB** (Pinecone, ChromaDB, Qdrant...).
     * **Nhánh từ khóa:** qua **Tokenizer** → lập **BM25 / Sparse Index**.

* **Pha 2 – Truy vấn & Trả lời (Retrieval & Generation Pipeline):**
  1. Câu hỏi User đi qua **Pre-filtering Metadata** (`WHERE` theo workspace, loại tài liệu, nguồn...) để khoanh vùng tìm kiếm.
  2. Chạy **Hybrid Search** song song:
     * **Vector Search:** câu hỏi qua Embedding Model thành vector để đo tương đồng ngữ nghĩa.
     * **Keyword Search (BM25):** dùng tokens gốc của câu hỏi để bắt chính xác mã lỗi, tên hàm, endpoint.
  3. Hợp nhất thứ hạng 2 nhánh bằng **RRF** (và lọc tinh qua **Reranker** nếu có) để chọn ra **Top-K chunks** chuẩn nhất.
  4. Bộ điều phối (LangChain hoặc SDK trực tiếp) ghép Top-K chunks vào Prompt với **Strict Grounding** → **LLM** sinh câu trả lời kèm **Citation**, hoặc từ chối (`answerable=false`) nếu ngoài phạm vi tài liệu để tránh **Hallucination**.

```text
[PHA 1: INGESTION / INDEXING]
Tài liệu gốc ──▶ Parser + Chunking (+ Overlap) + Metadata
                    ├──▶ (Enrichment) ──▶ Embedding Model ──▶ Dense Vector ──▶ Vector DB (HNSW/ANN)
                    └──▶ Tokenizer ──────────────────────────▶ BM25 / Sparse Index

[PHA 2: RETRIEVAL & GENERATION]
Câu hỏi User ──▶ Pre-filter Metadata (WHERE)
                    ├──▶ Embedding Model ──▶ Vector Search ─┐
                    └──▶ Tokens gốc ──────▶ BM25 Search ────┴─▶ RRF (+ Reranker) ─▶ Top-K Chunks
                                                                                         │
                 Trả lời có Citation / Từ chối ◀── Grounding Guardrail ◀── LLM ◀───────┘
```

**Đối chiếu stack minh họa vs thực tế dự án:**

| Thành phần trong luồng | Stack Cloud phổ biến (Minh họa) | Thực tế trong `ScanDocAgent` |
|---|---|---|
| **Điều phối (Orchestration)** | LangChain / LlamaIndex / LangGraph | Custom Python pipeline + Direct SDK (`google-genai`, `openai`) |
| **Chunking** | Recursive / Token-based + Overlap 10–20% | Markdown Heading-based (cắt cứng 1.600 ký tự, chưa có overlap) |
| **Vector DB** | Pinecone (Cloud SaaS) | ChromaDB local (`PersistentClient`, fallback In-Memory) |
| **Hybrid Search** | Dense + Sparse vector trên Pinecone | BM25 tự viết + Vector Search → gộp bằng RRF (`1/(60+rank)`) |
| **Cơ chế gọi RAG** | Fixed Pipeline (luôn search 1 lần) | Agentic-style qua Function Calling (`search_internal_docs`) |

### 2. Bảng hệ thống hóa khái niệm cốt lõi

| Khái niệm | Bản chất / Phân loại | Vai trò cụ thể trong hệ thống | Điểm dễ nhầm lẫn |
|---|---|---|---|
| **RAG** | Kiến trúc / Kỹ thuật | Luồng kết hợp **Tìm kiếm tài liệu (Retrieval)** + **LLM (Generation)** để trả lời chính xác dựa trên dữ liệu ngoài/nội bộ. | Không phải tên một thư viện cụ thể; khác với Fine-tuning (train lại trọng số model). |
| **Chunking** | Kỹ thuật tiền xử lý | Chia nhỏ tài liệu lớn (Markdown, PDF, Code) thành các đoạn nhỏ (chunks) vừa ngữ cảnh để model embed và LLM đọc hiệu quả. | Chia quá to sẽ loãng vector & nhiễu prompt; chia quá nhỏ sẽ mất ngữ cảnh. Trong dự án đang chia theo section Markdown (tối đa 1.600 ký tự). |
| **Overlap** | Tham số của Chunking | Phần nội dung gối đầu/lặp lại giữa 2 chunk liền kề (thường 10%–20%) để tránh cắt đứt câu, bảng hoặc quy tắc ở ranh giới chunk. | Là kỹ thuật phụ trợ bên trong Chunking, không đứng độc lập. Chunking theo heading hiện tại của dự án chưa dùng overlap. |
| **Metadata** | Dữ liệu đi kèm (Nhãn) | Thông tin phụ mô tả chunk (`source_name`, `section`, `doc_kind`, `role`, `workspace_tag`...) dùng để lọc cứng và trích dẫn nguồn. | Thường dùng để lọc cứng (**Pre-filtering** giống `WHERE` trong SQL) chứ không tính similarity; tuy nhiên nếu làm **Metadata Enrichment** (ghép tên file/section vào text trước khi embed như `embeddings.py`) thì sẽ ảnh hưởng tới vector ngữ nghĩa. |
| **Embedding** | Mô hình / Kỹ thuật mã hóa | Biến đổi văn bản (chunk hoặc query) thành **Dense Vector** (mảng số thực) sao cho các câu đồng nghĩa nằm gần nhau trong không gian vector. | Khác với Vector DB: Embedding là **bộ mã hóa** biến text thành số, còn Vector DB là **kho lưu trữ & truy vấn** các vector đó. |
| **Vector DB** | Loại cơ sở dữ liệu | Hệ quản trị CSDL chuyên lưu hàng triệu/tỷ vector + metadata và hỗ trợ tìm kiếm láng giềng gần nhất siêu nhanh (**ANN / HNSW**). | Là khái niệm chung (giống RDBMS); gồm nhiều đại diện như Pinecone, ChromaDB, Qdrant, Milvus, Weaviate, pgvector. |
| **Pinecone** | Sản phẩm cụ thể (SaaS) | Một Vector DB chạy hoàn toàn trên cloud (managed service), tự động scale, hỗ trợ Metadata filtering và Hybrid Search mà không cần tự dựng hạ tầng. | Chỉ là một lựa chọn cloud trong nhóm Vector DB, không phải bắt buộc. Dự án hiện dùng **ChromaDB local** (`PersistentClient`) thay vì Pinecone. |
| **ChromaDB** | Vector DB mã nguồn mở | Vector DB gọn nhẹ chạy local/embedded hoặc client-server, phù hợp prototype/offline; mặc định dùng HNSW + cosine. | Không thay thế hoàn toàn hạ tầng cloud phân tán quy mô lớn như Pinecone/Milvus khi cần multi-tenant lớn, nhưng rất hợp dev local. |
| **BM25** | Thuật toán Lexical / Keyword Search | Tìm kiếm theo từ khóa chính xác dựa trên tần suất từ (TF), độ hiếm từ (IDF) và chuẩn hóa độ dài đoạn (bản nâng cấp của TF-IDF). | Không hiểu từ đồng nghĩa/paraphrase; bù lại bắt cực chuẩn mã lỗi (`BR-02`, `AUTH_01`), endpoint và tên field. |
| **Hybrid Search** | Kỹ thuật tìm kiếm kết hợp | Chạy song song **Vector Search** (ngữ nghĩa) + **BM25** (từ khóa), sau đó hợp nhất kết quả để khắc phục điểm yếu của từng nhánh. | Không phải tự động chạy hay luôn thắng mọi case; cần bước hợp nhất hạng như **RRF** để dung hòa 2 thang điểm khác nhau. |
| **RRF (Reciprocal Rank Fusion)** | Thuật toán gộp thứ hạng | Hợp nhất danh sách từ nhiều bộ tìm kiếm bằng công thức `1 / (k + rank)` (thường `k = 60`), chỉ dựa vào thứ hạng nên không cần chuẩn hóa điểm thô. | Không hiểu nội dung sâu hơn; chỉ thưởng điểm cao cho kết quả xuất hiện ổn định ở top của nhiều nhánh. |
| **LangChain** | Framework điều phối (Orchestration) | Thư viện cung cấp chuẩn chung để nối chuỗi các bước (Loader → Splitter → Embedding → Vector DB → Retriever → LLM/Agent). | Chỉ là công cụ code để tăng tốc làm PoC; có thể thay bằng LlamaIndex hoặc viết custom pipeline gọi trực tiếp SDK (`google-genai`, `openai`) như dự án hiện tại. |
| **Hallucination** | Rủi ro / Hiện tượng của LLM | Hiện tượng LLM tự tin bịa thông tin, API, số liệu hoặc suy diễn vượt ra ngoài tài liệu nguồn. | RAG giúp giảm nhưng không tự triệt tiêu Hallucination nếu retrieval tìm sai chunk, top-K chứa đoạn nhiễu hoặc prompt không ép từ chối khi thiếu dữ liệu. |

### 3. Các thuật ngữ quan trọng khác để hoàn thiện bản đồ kiến thức RAG (từ cơ bản đến Production)

#### Nhóm 1: Toán học & Tìm kiếm (Retrieval Mechanics)
* **Cosine Similarity / Dot Product / Euclidean (L2):** Các công thức đo khoảng cách/độ tương đồng giữa 2 vector để biết chunk nào gần câu hỏi nhất. Text embedding thường dùng Cosine (không phụ thuộc độ dài văn bản); khi vector đã chuẩn hóa L2 (như OpenAI/HF), Cosine và Dot Product cho kết quả tương đương.
* **ANN (Approximate Nearest Neighbor) & HNSW:** Thuật toán đánh chỉ mục (đồ thị nhiều tầng HNSW) giúp Vector DB tìm vector gần đúng trong vài mili-giây trên hàng triệu vector thay vì quét tuần tự từng vector một.
* **BM25 / Sparse Vector vs. Dense Vector:** Dense vector (384–3072 chiều) mã hóa ngữ nghĩa từ Embedding model; Sparse vector (như BM25, SPLADE) biểu diễn tần suất từ khóa. Kết hợp cả hai qua **RRF** tạo thành Hybrid Search.
* **Upsert & Index Reconciliation:** Cơ chế cập nhật vector theo ID và dọn dẹp chunk cũ khi tài liệu gốc sửa hoặc xóa. Nếu chỉ upsert ID hash mới mà không xóa ID cũ, index sẽ trộn lẫn bản cũ và mới.

#### Nhóm 2: Tối ưu độ chính xác (Advanced RAG)
* **Pre-filtering vs. Post-filtering & Metadata Enrichment:** *Pre-filter* lọc metadata (`where`) trước khi tìm vector để đảm bảo đủ Top-K trong đúng phạm vi; *Post-filter* lọc sau dễ bị rỗng kết quả. *Metadata Enrichment* nhồi tên file/section vào text trước khi embed để tăng ngữ cảnh.
* **Top-K & Similarity Threshold:** `Top-K` giới hạn số lượng ứng viên lấy ra; `Threshold` (vd `0.16`) loại bỏ kết quả quá xa về nghĩa. Top-K luôn trả kết quả gần nhất kể cả với câu ngoài tài liệu nên vẫn cần bước kiểm tra tính trả lời được.
* **Reranking (Cross-Encoder):** Bước lọc tinh sau khi Vector DB/Hybrid trả về Top-20–50 ứng viên; dùng model chuyên biệt (như Cohere Rerank, BGE-Reranker) đọc đồng thời cặp `[Câu hỏi, Chunk]` để chấm điểm lại và chốt Top-3–5 đoạn chuẩn nhất. (Embedding là *Bi-Encoder* nhanh để lọc thô; Reranker là *Cross-Encoder* chính xác để chốt tinh).
* **Query Transformation (Query Rewriting / HyDE / Multi-Query):** Dùng LLM viết lại câu hỏi ngắn/mơ hồ của user cho rõ nghĩa hơn, tách câu hỏi phức tạp thành nhiều truy vấn con (*Multi-Query*), hoặc tạo câu trả lời giả định rồi lấy nó đi search vector (*HyDE*).
* **Parent-Child Chunking (Small-to-Big):** Index và search trên chunk nhỏ (Child) để bắt đúng ý hẹp/từ khóa, nhưng khi đưa vào LLM thì lấy đoạn cha lớn hơn bao quanh nó (Parent) để đủ ngữ cảnh.

#### Nhóm 3: Kiểm soát đầu ra & Đánh giá (Guardrails & Evaluation)
* **Context Window & Lost in the Middle:** Giới hạn token tối đa của LLM (vd `num_ctx`) và hiện tượng LLM dễ bỏ sót thông tin nằm ở giữa prompt quá dài — lý do không nên nhồi quá nhiều chunk thô vào prompt.
* **Grounding, Citation & Temperature:** Ép LLM chỉ trả lời từ bằng chứng tìm được, trích dẫn nguồn (`file#section`), đặt `temperature` thấp (`0.0–0.2`) và từ chối (`answerable=false`) khi thiếu bằng chứng.
* **Golden Test Set & Retrieval Metrics (`Recall@K`, `Precision@K`, `MRR`):** Tập test chuẩn gồm cả câu *trong tài liệu* và *ngoài phạm vi*. `Recall@K` đo xem Top-K có chứa đoạn chứa đáp án không; `MRR` đo vị trí xếp hạng của đoạn đúng.
* **RAGAS / TruLens:** Các framework đánh giá RAG end-to-end dựa trên 4 chỉ số vàng: **Faithfulness** (có bịa đặt ngoài context không), **Answer Relevance** (trả lời có đúng trọng tâm không), **Context Precision** (top-K có nhiều đoạn rác không), và **Context Recall** (retrieval có lấy đủ bằng chứng cần thiết không).

#### Nhóm 4: Kiến trúc thế hệ mới
* **Agentic RAG:** Thay vì tìm kiếm 1 lần cố định, AI Agent (xây bằng Function Calling / Tool Use hoặc framework như LangGraph) tự quyết định khi nào cần search, tự đặt query, tự đánh giá kết quả đã đủ chưa và tìm lại với từ khóa khác nếu thiếu.
* **GraphRAG:** Kết hợp Vector DB với Knowledge Graph (như Neo4j) để lưu thực thể và mối quan hệ, giải quyết tốt các câu hỏi suy luận bắc cầu nhiều bước (*multi-hop*) hoặc tổng hợp toàn cục qua nhiều tài liệu liên kết nhau.

### 4. Ánh xạ trực tiếp vào dự án `ScanDocAgent`

| Khái niệm | Trạng thái trong `ScanDocAgent` | Ghi chú kỹ thuật thực tế |
|---|---|---|
| **RAG Architecture** | Agentic-style Custom RAG | Dùng Function Calling (`search_internal_docs`) trong `gemini_client.py` để LLM tự truy vấn khi chat. |
| **Chunking & Overlap** | Markdown Section-based, cắt cứng 1.600 ký tự, chưa có Overlap | Chia theo heading trong `markdown_parser.py`; log chat chia thêm theo lượt `## User`. |
| **Embedding** | Tự chọn backend (OpenAI / HF / Local Hash 384d) | Định nghĩa trong `embeddings.py`. Có làm giàu text bằng `Source`, `Category`, `Role`, `Section`. |
| **Vector DB** | ChromaDB local (`PersistentClient`, Cosine HNSW) + In-Memory fallback | Triển khai ở `vector_store_chroma.py`. Chưa dùng Pinecone. |
| **Metadata** | Đã lưu 6 trường, mới filter 2 trường | Lưu `source_name`, `source_path`, `section`, `doc_kind`, `role`, `workspace_tag`; hiện chỉ lọc theo `workspace_tag` + `allowed_sources`. |
| **Hybrid Search** | BM25 + Vector + RRF (`1/(60+rank)`) | Tự viết trong `retrieval.py`; lấy top-5 mỗi nhánh rồi hợp nhất. Chưa có Reranker. |
| **Orchestration** | Custom Code + Direct SDK (`google-genai`, `openai`) | Tự kiểm soát toàn bộ luồng. Chưa dùng LangChain / LangGraph. |
| **Chống Hallucination & Eval** | Strict Prompt + JSON `answerable` + Citation + Golden Test Set | Ép dùng đoạn trích từ tool trước khi kết luận; dùng `golden_test_set.md` để kiểm tra cả case ngoài phạm vi. |