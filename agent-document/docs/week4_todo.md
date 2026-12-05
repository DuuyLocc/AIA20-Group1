# Week 4 TODO – Chuẩn hóa Embedding, Chunking + Overlap, Metadata Filter & Hybrid RAG

Tham chiếu đánh giá hiện trạng: [week4_rag_hybrid_chunking_review.md](week4_rag_hybrid_chunking_review.md).

## Tiến độ triển khai

- Đã implement chunking dùng chung cho BM25/ChromaDB, metadata pre-filter, 1-hop
  reference expansion, candidate pool rộng hơn và dọn chunk stale khi re-index.
- Đã bổ sung unit tests cho chunking, metadata filter và index reconciliation;
  chưa chạy được trong phiên này vì lệnh test bị từ chối.
- Embedding pretrained và benchmark chất lượng vẫn chưa được cấu hình/đánh giá.

## 1. Môi trường & Embedding Model thực tế (thay Fallback Local Hash)
- [ ] Thiết lập `.venv` trên ổ D (tránh đầy ổ C) bằng Python 3.15 và cài đầy đủ dependencies (`chromadb`, `tiktoken`, `openai`, `google-genai`, `python-dotenv`, `streamlit`...; cân nhắc `torch`/`transformers` nếu chạy HF local).
- [ ] Xác nhận ChromaDB native chạy ở chế độ `PersistentClient (Cosine HNSW)` thay vì rơi về `In-Memory Cosine Store`.
- [ ] Cấu hình Embedding Model hỗ trợ tốt tiếng Việt & kỹ thuật (OpenAI `text-embedding-3-small` hoặc HuggingFace `BAAI/bge-m3` / `intfloat/multilingual-e5-base`) thay cho `_semantic_hash_vector` mặc định.
- [ ] Kiểm tra giới hạn `max_tokens` của Embedding Model đã chọn (mặc định tối ưu 256–512 tokens) làm chuẩn cho bước chunking.

## 2. Nâng cấp Chunking + Overlap & Xử lý Bảng (Table-aware)
- [x] Thay cơ chế cắt cứng `[:1600]` ký tự trong `vector_store_chroma.py` và `retrieval.py` bằng **Structure-first + Token-bounded Chunking**:
  - Chia theo Markdown Heading (`#`, `##`, `###`) trước.
  - Nếu section vượt ngưỡng (~400–500 tokens, tương đương ~1.000–1.400 ký tự tiếng Việt) → tách tiếp thành nhiều chunk con (Recursive split theo đoạn/câu) thay vì cắt cụt phần đuôi.
- [x] Bổ sung **Overlap 10%–20%** (mặc định 60 tokens) cho văn bản xuôi; bảng không overlap hàng mà lặp header.
- [x] **Context Header Injection:** Đính kèm `[Source > Section cha > Mục con]` vào embedding input của mỗi chunk con.
- [x] **Table-aware Chunking:** Bảng tách theo nhóm hàng và lặp lại header trong từng chunk.
- [x] Dùng chung chunker giữa nhánh **BM25** và **ChromaDB Embedding**.

## 3. Hoàn thiện Metadata & Pre-filtering theo khu vực nội dung
- [x] Rà soát schema metadata mỗi chunk: `source_name`, `source_path`, `section`, `section_path`, `doc_kind`, `role`, `workspace_tag`, `chunk_index`, `linked_sources`, `mentioned_ids`.
- [x] Kích hoạt **Pre-filtering (`where`)** ở caller (`retrieval.py`) ngoài `workspace_tag` + `allowed_sources`:
  - Hỗ trợ truyền filter `doc_kind` (`dd`, `common`, `repo`, `chat_log`, `output`), `section` hoặc `role` theo ngữ cảnh câu hỏi.
  - Đảm bảo hành vi lọc `where` đồng nhất giữa ChromaDB native và `_FallbackVectorCollection`.
- [x] Duy trì **Metadata Enrichment** (`Source`, `Category`, `Role`, `Section hierarchy`) ở `embeddings.py`.

## 4. Xử lý liên kết chéo giữa các tài liệu (Cross-Document Linking)
- [x] Tận dụng `ParsedDocument.references` và các mã định danh (`BR-xx`, `AUTH_xx`, `TC-xx`, API/ERR) để lưu `linked_sources` và `mentioned_ids` trong metadata.
- [x] Triển khai **1-Hop Reference Expansion**: lấy thêm kết quả từ tài liệu được link trong top hit, không đệ quy sang hop thứ hai.
- [ ] Bổ sung **Link Text Enrichment** khi parse markdown để giữ tên ngữ nghĩa của đích liên kết thay vì chỉ giữ đường dẫn file thô.
- [ ] (Mở rộng nếu cần) Tạo **Document Summary Chunk** cấp tài liệu ghi rõ phạm vi và danh sách file phụ thuộc để phục vụ câu hỏi tổng hợp nhiều file.

## 5. Tối ưu Hybrid Retrieval, Dọn Index & Observability (Logging)
- [x] Tăng **candidate pool** mỗi nhánh BM25 và Vector tối thiểu top-15 trước khi gộp bằng **RRF (`1 / (60 + rank)`)**.
- [ ] (Tùy chọn / Advanced) Tích hợp thêm **Reranker (Cross-Encoder)** để lọc tinh từ top-20 xuống top-5 đoạn chuẩn nhất trước khi đưa vào LLM.
- [x] **Index Reconciliation:** Xóa chunk cũ trong cùng workspace/index scope khi file thay đổi hoặc bị gỡ khỏi tập references trước khi upsert chunk mới.
- [x] **Structured Retrieval Logging:** Ghi mode, metadata filters, số lượng candidate, top hit và score/similarity ở mức debug.

## 6. Kiểm thử & Đánh giá (Golden Test Set & Metrics)
- [ ] Mở rộng `docs/golden_test_set.md` bổ sung test case cho:
  - Nội dung nằm ở cuối section dài (> 1.600 ký tự) và bảng test case nhiều dòng.
  - Câu hỏi nằm trong `GENERATED_OUTPUT` nhưng diễn đạt khác nguyên văn.
  - Câu hỏi liên kết chéo giữa Detail Design và Common Rules (1-hop cross-document).
  - Câu hỏi ngoài phạm vi tài liệu (kiểm tra guardrail từ chối `answerable=false`, chống Hallucination).
- [ ] Chạy benchmark so sánh **BM25 vs Embedding thật vs Hybrid (RRF)** trên Golden Test Set, ghi nhận `Recall@K`, `MRR`, tỷ lệ từ chối đúng (Faithfulness) và latency.
- [x] Bổ sung unit tests cho chunking + overlap, table splitting, metadata filtering và index cleanup trong `tests/` (chưa chạy trong phiên này).
