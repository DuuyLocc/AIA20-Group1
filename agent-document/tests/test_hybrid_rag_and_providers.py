import tempfile
import unittest
import wave
from pathlib import Path
from unittest.mock import MagicMock, patch

import httpx
from openai import (
    APIConnectionError,
    AuthenticationError,
    BadRequestError,
    NotFoundError,
    PermissionDeniedError,
)

from scandoc_agent import config
from scandoc_agent.context_resolver import ResolvedReference
from scandoc_agent.embeddings import (
    build_enriched_section_text,
    cosine_distance,
    cosine_similarity,
    embed_text,
    estimate_embedding_tokens,
)
from scandoc_agent.gemini_client import (
    AuthenticationConfigError,
    GeminiGenerator,
    UnsupportedModelError,
)
from scandoc_agent.markdown_parser import parse_markdown
from scandoc_agent.providers import (
    inspect_ollama_service,
    inspect_provider_readiness,
    resolve_provider_connection,
)
from scandoc_agent.retrieval import search_internal_documents
from scandoc_agent.tts import clean_markdown_for_speech, synthesize_speech_to_wav
from scandoc_agent.vector_store_chroma import ChromaVectorStore


class HybridRagAndProvidersTests(unittest.TestCase):
    def test_enriched_embedding_and_token_cost_estimation(self):
        enriched = build_enriched_section_text(
            source_name="design_auth_01.md",
            label="Tài liệu phân tích",
            section_title="Account Lockout",
            content="Tài khoản bị khóa 15 phút sau 5 lần nhập sai mật khẩu.",
            role="tester",
        )
        self.assertIn("Source: design_auth_01.md", enriched)
        self.assertIn("Role: tester", enriched)
        stats = estimate_embedding_tokens([enriched])
        self.assertGreater(stats["total_tokens"], 0)
        self.assertGreaterEqual(stats["estimated_cost_usd"], 0.0)

    def test_semantic_embedding_captures_paraphrased_vietnamese_concepts(self):
        doc_lock = embed_text(
            "Tài khoản người dùng bị tạm ngưng 15 phút sau 5 lần xác thực mật khẩu thất bại."
        )
        query_paraphrase = embed_text("Khi nào bị khóa nick do gõ sai pass?")
        unrelated_doc = embed_text("Danh sách nhóm cộng đồng và tìm kiếm bài viết mới.")

        self.assertLess(
            cosine_distance(query_paraphrase, doc_lock),
            cosine_distance(query_paraphrase, unrelated_doc),
        )
        self.assertGreater(
            cosine_similarity(query_paraphrase, doc_lock),
            cosine_similarity(query_paraphrase, unrelated_doc),
        )

    def test_chromadb_persistent_store_upsert_and_metadata_where_filter(self):
        refs = (
            ResolvedReference(
                label="Tài liệu phân tích",
                name="design_auth_01.md",
                content=(
                    "# Login Specification\n\n"
                    "## Account Lockout\n"
                    "Tài khoản bị khóa 15 phút nếu nhập sai mật khẩu 5 lần liên tiếp.\n\n"
                    "## Session Token\n"
                    "Access token JWT hết hạn sau 15 phút."
                ),
                source_path="input_document/design_auth_01.md",
            ),
            ResolvedReference(
                label="Tài liệu repository",
                name="design_profile.md",
                content=(
                    "# Profile\n\n"
                    "## Privacy\n"
                    "Hồ sơ ở chế độ riêng tư chỉ hiển thị cho bạn bè."
                ),
                source_path="input_document/design_profile.md",
            ),
        )
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp_dir:
            store = ChromaVectorStore(
                persist_directory=Path(tmp_dir) / "chroma_test",
                collection_name="test_sections",
            )
            count = store.index_references(refs, workspace_tag="ws_demo", role="tester")
            self.assertEqual(count, 5)
            self.assertTrue(store.is_native_chromadb)
            self.assertGreaterEqual(store.count(), 5)

            filtered_hits = store.search(
                query="Ai xem được hồ sơ private?",
                workspace_tag="ws_demo",
                allowed_sources=["design_profile.md"],
                doc_kind="repo",
                max_results=3,
            )
            self.assertTrue(filtered_hits)
            self.assertEqual(filtered_hits[0]["source"], "design_profile.md")
            self.assertEqual(filtered_hits[0]["section"], "Privacy")

    def test_metadata_filters_scope_bm25_and_vector_results(self):
        refs = (
            ResolvedReference(
                label="Tài liệu phân tích",
                name="design_auth_01.md",
                content=(
                    "# Login\n\n"
                    "## Account Lockout\n"
                    "AUTH_006 blocks the account after failed password attempts."
                ),
                source_path="input_document/design_auth_01.md",
            ),
            ResolvedReference(
                label="Tài liệu repository",
                name="profile.md",
                content="# Profile\n\n## Privacy\nProfile privacy rules.",
                source_path="common_document/profile.md",
            ),
        )
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp_dir:
            for mode in ("bm25", "embedding", "hybrid"):
                result = search_internal_documents(
                    "AUTH_006 failed password",
                    refs,
                    mode=mode,
                    workspace_tag=f"filter-{mode}",
                    persist_directory=Path(tmp_dir) / mode,
                    metadata_filters={
                        "doc_kind": "dd",
                        "section_path": "Login > Account Lockout",
                    },
                )
                self.assertTrue(result["matches"], mode)
                self.assertEqual(
                    {hit["source"] for hit in result["matches"]},
                    {"design_auth_01.md"},
                )
                self.assertEqual(
                    {hit["section"] for hit in result["matches"]},
                    {"Account Lockout"},
                )

    def test_reindex_removes_stale_chunks_when_source_changes(self):
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp_dir:
            store = ChromaVectorStore(
                persist_directory=Path(tmp_dir) / "chroma_reconcile",
                collection_name="test_reconcile",
            )
            old_ref = ResolvedReference(
                label="Tài liệu phân tích",
                name="design_auth_01.md",
                content="# Login\n\n## Old Rule\nOLD_MARKER account is locked.",
                source_path="input_document/design_auth_01.md",
            )
            new_ref = ResolvedReference(
                label="Tài liệu phân tích",
                name="design_auth_01.md",
                content="# Login\n\n## New Rule\nNEW_MARKER account is active.",
                source_path="input_document/design_auth_01.md",
            )

            old_count = store.index_references((old_ref,), workspace_tag="ws")
            new_count = store.index_references((new_ref,), workspace_tag="ws")

            self.assertEqual(old_count, 2)
            self.assertEqual(new_count, 2)
            self.assertEqual(store.count(), 2)
            self.assertFalse(
                store.search(
                    "OLD_MARKER",
                    workspace_tag="ws",
                    allowed_sources=["design_auth_01.md"],
                    metadata_filters={"section": "Old Rule"},
                )
            )

    def test_retrieval_supports_bm25_embedding_and_hybrid_modes(self):
        refs = (
            ResolvedReference(
                label="Tài liệu phân tích",
                name="design_auth_01.md",
                content=(
                    "# Login\n\n"
                    "## Business Rules\n"
                    "Mã lỗi AUTH_006 trả về khi IP vượt quá giới hạn request. "
                    "Tạm ngưng tài khoản 15 phút sau 5 lần xác thực thất bại."
                ),
                source_path="input_document/design_auth_01.md",
            ),
        )
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp_dir:
            chroma_dir = Path(tmp_dir) / "chroma_hybrid"
            for mode in ("bm25", "embedding", "hybrid"):
                res = search_internal_documents(
                    "khóa nick khi sai pass hoặc mã AUTH_006",
                    refs,
                    mode=mode,
                    workspace_tag="ws_hybrid",
                    persist_directory=chroma_dir,
                )
                if mode != "bm25":
                    self.assertEqual(res["rag_mode"], mode)
                matches = res["matches"]
                self.assertTrue(matches, f"Mode {mode} phải trả về kết quả")
                self.assertEqual(matches[0]["source"], "design_auth_01.md")

    def test_offline_mode_guardrail_blocks_cloud_providers(self):
        with self.assertRaisesRegex(ValueError, "Offline Mode"):
            resolve_provider_connection("openai_stu", online_mode=False)
        with self.assertRaisesRegex(ValueError, "Offline Mode"):
            resolve_provider_connection("gemini", online_mode=False)

        ollama_cfg = resolve_provider_connection("ollama", online_mode=False)
        self.assertEqual(ollama_cfg.provider, "ollama")
        self.assertEqual(ollama_cfg.backend_kind, "openai_compat")
        self.assertFalse(ollama_cfg.online_mode)

    def test_unsupported_model_for_token_raises_friendly_vietnamese_error(self):
        document = parse_markdown("# Login\nApproved flow.", "login.md")
        request = httpx.Request("POST", "https://example.com/v1/chat/completions")
        response = httpx.Response(
            403,
            request=request,
            json={
                "error": {
                    "message": "The requested model 'gemini-3.5-flash-lite' is not available for this API key.",
                    "type": "key_model_access_denied",
                    "param": "model",
                    "code": "403",
                }
            },
        )
        denied_error = PermissionDeniedError(
            "Error code: 403 - key_model_access_denied",
            response=response,
            body=response.json(),
        )

        with (
            patch("scandoc_agent.gemini_client.OpenAI") as openai_cls,
            patch("scandoc_agent.gemini_client.reserve_model_request"),
            patch.object(config, "TOKEN_SUPPORTED_MODELS", {"Gemini-3.5-Flash"}),
        ):
            mock_client = MagicMock()
            mock_client.chat.completions.create.side_effect = denied_error
            openai_cls.return_value = mock_client

            generator = GeminiGenerator(
                model_name="gemini-3.5-flash-lite",
                api_key="sk-test-token",
                base_url="https://example.com/v1",
            )
            with self.assertRaises(UnsupportedModelError) as ctx:
                generator.generate("tester", document, ())

            msg = str(ctx.exception)
            self.assertIn("không hỗ trợ", msg)
            self.assertIn("gemini-3.5-flash-lite", msg)
            self.assertIn("Gemini-3.5-Flash", msg)

    def test_translates_404_and_400_invalid_model_and_401_litellm_key_errors(self):
        document = parse_markdown("# Login\nApproved flow.", "login.md")
        req = httpx.Request("POST", "https://example.com/v1/chat/completions")

        resp_404 = httpx.Response(
            404,
            request=req,
            json={"error": {"message": "The model 'unknown-model' does not exist", "code": "model_not_found"}},
        )
        err_404 = NotFoundError("404 model_not_found", response=resp_404, body=resp_404.json())

        resp_400 = httpx.Response(
            400,
            request=req,
            json={"error": {"message": "Invalid model name passed in model=bad-model", "param": "model"}},
        )
        err_400 = BadRequestError("400 invalid model", response=resp_400, body=resp_400.json())

        resp_401 = httpx.Response(
            401,
            request=req,
            json={
                "error": {
                    "message": "LiteLLM Virtual Key expected. Received=AQ.A****3JBg, expected to start with 'sk-'.",
                    "code": "401",
                }
            },
        )
        err_401 = AuthenticationError(
            "Error code: 401 - LiteLLM Virtual Key expected. Received=AQ.A****3JBg, expected to start with 'sk-'.",
            response=resp_401,
            body=resp_401.json(),
        )

        with (
            patch("scandoc_agent.gemini_client.OpenAI") as openai_cls,
            patch("scandoc_agent.gemini_client.reserve_model_request"),
            patch.object(config, "TOKEN_SUPPORTED_MODELS", {"Gemini-3.5-Flash"}),
        ):
            mock_client = MagicMock()
            openai_cls.return_value = mock_client

            for status_err, bad_model in ((err_404, "unknown-model"), (err_400, "bad-model")):
                mock_client.chat.completions.create.side_effect = status_err
                gen = GeminiGenerator(
                    model_name=bad_model,
                    api_key="sk-test-token",
                    base_url="https://example.com/v1",
                )
                with self.assertRaises(UnsupportedModelError) as ctx_m:
                    gen.generate("tester", document, ())
                self.assertIn(bad_model, str(ctx_m.exception))
                self.assertIn("Gemini-3.5-Flash", str(ctx_m.exception))

            mock_client.chat.completions.create.side_effect = err_401
            gen_auth = GeminiGenerator(
                model_name="Gemini-3.5-Flash",
                api_key="sk-test-token",
                base_url="https://example.com/v1",
            )
            with self.assertRaises(AuthenticationConfigError) as ctx_401:
                gen_auth.generate("tester", document, ())
            self.assertIn("401", str(ctx_401.exception))
            self.assertIn("sk-...", str(ctx_401.exception))

        # Kiểm tra chặn sớm trên Provider khi key không bắt đầu bằng sk-
        with self.assertRaisesRegex(ValueError, "401.*sk-"):
            resolve_provider_connection(
                "openai_stu",
                online_mode=True,
                api_key="AQ.Ab8RN6JBg",
                base_url="https://example.com/v1",
            )

    def test_ollama_unreachable_and_missing_model_errors_are_clear_and_fast(self):
        document = parse_markdown("# Login\nApproved flow.", "login.md")
        req = httpx.Request("POST", "http://127.0.0.1:11434/v1/chat/completions")

        with patch("scandoc_agent.providers.httpx.get", side_effect=httpx.ConnectError("refused")):
            status = inspect_ollama_service("http://127.0.0.1:11434/v1")
            self.assertFalse(status.reachable)
            self.assertIn("ollama serve", status.error_message or "")
            ready, msg = inspect_provider_readiness("ollama", online_mode=False)
            self.assertFalse(ready)
            self.assertIn("Ollama Local", msg or "")

        with (
            patch("scandoc_agent.gemini_client.OpenAI") as openai_cls,
            patch("scandoc_agent.gemini_client.time.sleep") as sleep_mock,
        ):
            mock_client = MagicMock()
            mock_client.chat.completions.create.side_effect = APIConnectionError(request=req)
            openai_cls.return_value = mock_client

            gen = GeminiGenerator(
                model_name="llama3.2:latest",
                provider="ollama",
                online_mode=False,
            )
            with self.assertRaisesRegex(RuntimeError, "Lỗi kết nối Ollama Local.*ollama serve"):
                gen.generate("pm", document, ())
            # Không sleep retry vô ích khi cổng local đóng
            sleep_mock.assert_not_called()

    def test_huggingface_tts_cleans_markdown_and_writes_valid_wav(self):
        markdown_reply = (
            "## Kết quả tra cứu\n\n"
            "Theo `design_auth_01.md`, tài khoản bị **khóa 15 phút** sau 5 lần sai mật khẩu.\n\n"
            "| ID | Type |\n| --- | --- |\n| TC-01 | Happy Path |"
        )
        cleaned = clean_markdown_for_speech(markdown_reply)
        self.assertNotIn("##", cleaned)
        self.assertNotIn("**", cleaned)
        self.assertNotIn("| --- |", cleaned)

        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp_dir:
            tts_result = synthesize_speech_to_wav(
                markdown_reply,
                output_dir=Path(tmp_dir),
                allow_remote_model=False,
            )
            self.assertTrue(tts_result.audio_path.is_file())
            self.assertGreater(len(tts_result.audio_bytes), 1000)
            with wave.open(str(tts_result.audio_path), "rb") as wav_file:
                self.assertEqual(wav_file.getnchannels(), 1)
                self.assertEqual(wav_file.getframerate(), 16000)
                self.assertGreater(wav_file.getnframes(), 16000)


if __name__ == "__main__":
    unittest.main()
