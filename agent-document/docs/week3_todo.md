# Week 3 TODO – ChromaDB + OpenAI SDK (STU) + HuggingFace TTS

## 1. OpenAI SDK (STU Codex) và Provider Abstraction
- [ ] Tích hợp OpenAI SDK (STU Codex) làm provider tạo natural language response cho ScanDocAgent.
- [ ] Cấu hình OpenAI/STU API key bằng biến môi trường, không hard-code key.
- [ ] Thiết kế interface `LLMProvider` (generate/chat) để abstract hóa backend LLM.
- [ ] Implement `OpenAIProvider` dùng OpenAI/STU Codex cho luồng chatbot chính.
- [ ] Giữ `GeminiProvider` để tương thích với tuần 2 (provider hiện tại).
- [ ] Implement `OllamaProvider` (offline, local) nếu giữ lựa chọn offline.
- [ ] Implement `HuggingFaceProvider` (API/local) nếu làm provider text ngoài.
- [ ] Thêm selectbox "LLM Provider" trong Streamlit UI (Gemini / OpenAI-STU / Ollama / HuggingFace).
- [ ] Guardrail: hiển thị lỗi cấu hình (thiếu key, endpoint sai) thay vì fallback im lặng nếu provider không khả dụng.

## 2. Embedding + ChromaDB (RAG mode="embedding")
- [ ] Chọn Hugging Face embedding model (ưu tiên hỗ trợ tiếng Việt).
- [ ] Tạo module `embeddings.py` (embed_text / embed_texts).
- [ ] Cài đặt và cấu hình ChromaDB (local persistent).
- [ ] Tạo module `vector_store_chroma.py` (index_documents / search).
- [ ] Thiết kế schema metadata (project/tag/role/source_file).
- [ ] Tích hợp index khi upload DD + gen output role.
- [ ] Seed mock data (user queries, FAQs, knowledge base) để demo ChromaDB.
- [ ] Kiểm tra tạo collection, thêm record, truy vấn vector và persist dữ liệu.

## 3. Nâng cấp Retrieval Pipeline
- [ ] Mở rộng `retrieval.py` hỗ trợ `mode="bm25" | "embedding" | "hybrid"`.
- [ ] Kết nối `search_internal_docs` với backend mới.
- [ ] Thêm chọn "RAG mode" trong UI.
- [ ] Đảm bảo guardrails (khi không tìm thấy chunk phù hợp).

## 4. Evaluation & Golden Test (Week 3)
- [ ] Mở rộng `docs/golden_test_set.md` với case cho embedding RAG.
- [ ] So sánh kết quả BM25 vs Embedding trên cùng bộ câu hỏi.
- [ ] Ghi nhận độ chính xác nguồn / độ liên quan / latency.
- [ ] Cập nhật `week3_progress_report.md` (sau khi hoàn thành).

## 5. Online/Offline Mode
- [ ] Thêm flag "Online / Offline" trong UI.
- [ ] Offline: chỉ dùng Ollama + ChromaDB, không gọi Gemini/OpenAI/HF/OpenAI-STU API.
- [ ] Online: cho phép OpenAI-STU/Gemini/HF, nhưng vẫn ưu tiên nội bộ docs trước.

## 6. HuggingFace Text-to-Speech
- [ ] Chọn HuggingFace TTS model (ví dụ VITS).
- [ ] Tạo module `tts.py` để chuyển response text thành audio.
- [ ] Lưu hoặc stream file audio `.wav` vào thư mục output.
- [ ] Hiển thị audio player trong Streamlit UI.
- [ ] Xử lý timeout, model chưa tải, ngôn ngữ/charset và lỗi phát sinh.
- [ ] Thêm config bật/tắt voice output để app vẫn hoạt động khi không có TTS.

## 7. Giao diện, Multi-turn Log và Demo
- [ ] Hoàn thiện giao diện web Streamlit hoặc CLI đơn giản.
- [ ] Hỗ trợ ít nhất một luồng hội thoại nhiều lượt và giữ conversation history.
- [ ] Tạo bộ conversation log bằng test để chứng minh multi-turn interaction.
- [ ] Lưu tested conversation log vào `docs/` hoặc `output-log-conversation/`.
- [ ] Chuẩn bị slide/demo chứng minh ChromaDB, OpenAI-STU response và HuggingFace TTS.
- [ ] Ghi lại kết quả, insights và lỗi còn tồn tại trong báo cáo tuần 3.