# Infrastructure & Operations Documentation (`/infra`)

Tài liệu kỹ thuật về nâng cấp kiến trúc, luồng thực thi runtime và hướng dẫn triển khai vận hành cho hệ thống **ScanDocAgent** (`agent-document/`).

## Danh mục tài liệu

- [technical_upgrade_spec.md](./technical_upgrade_spec.md) — Đặc tả kỹ thuật nâng cấp kiến trúc RAG & pipeline phân tích (parser `h1..h6`, content-aware chunking, đồ thị liên tài liệu, namespaced embeddings, RRF/rerank và context budgeter).
- [system_architecture_and_runtime.md](./system_architecture_and_runtime.md) — Kiến trúc hạ tầng & runtime thực tế của ScanDocAgent (topo tiến trình Streamlit/CLI, SQLite catalog, ChromaDB, Multi-Provider LLM, Online/Offline guardrail và TTS).
- [environment_and_deployment_runbook.md](./environment_and_deployment_runbook.md) — Danh mục phụ thuộc, biến môi trường, kịch bản triển khai (Online/Offline/Container đề xuất) và quy trình vận hành, xử lý sự cố.
