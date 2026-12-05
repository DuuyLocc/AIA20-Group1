import sys
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch


APP_DIRECTORY = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(APP_DIRECTORY))

import app
from scandoc_agent.context_resolver import CONVERSATION_LOG_LABEL
from scandoc_agent.gemini_client import ChatDecision


class UploadedFileTests(unittest.TestCase):
    def test_batch_limit_is_not_calculated_when_no_roles_are_selected(self):
        with patch.object(app, "max_files_per_batch") as calculate_limit:
            limit = app._max_files_for_roles(
                "gemini-3.5-flash-lite",
                [],
            )

        self.assertIsNone(limit)
        calculate_limit.assert_not_called()

    def test_batch_limit_uses_selected_role_count(self):
        with patch.object(app, "max_files_per_batch", return_value=2) as calculate_limit:
            limit = app._max_files_for_roles(
                "gemini-3.5-flash-lite",
                ["tester", "developer"],
            )

        self.assertEqual(limit, 2)
        calculate_limit.assert_called_once_with(
            "gemini-3.5-flash-lite",
            2,
            app.MAX_FILES_PER_BATCH,
        )

    def test_chat_log_filename_groups_roles_by_source_and_timestamp(self):
        workspace = {
            "source_name": "design_auth_03.md",
            "created_at": "20261120_220745",
        }

        self.assertEqual(
            app._chat_log_filename(workspace, "tester"),
            "design_auth_03_20261120_220745_tester_chat_log.md",
        )
        self.assertEqual(
            app._chat_log_filename(workspace, "ba"),
            "design_auth_03_20261120_220745_ba_chat_log.md",
        )

    def test_chat_question_is_submitted_to_background_executor(self):
        future = object()
        executor = SimpleNamespace(submit=Mock(return_value=future))
        workspace = {
            "model": "gemini-3.5-flash-lite",
            "source_name": "login.md",
            "outputs": {"tester": "# Test cases"},
            "references": (),
        }
        workspaces = {"workspace-1": workspace}

        with (
            patch.object(app, "_get_chat_executor", return_value=executor),
            patch.object(app, "_save_workspaces"),
        ):
            app._queue_chat_task(
                "workspace-1",
                workspace,
                "tester",
                "answer",
                "What happens after login fails?",
                workspaces,
                (("user", "Previous question"),),
            )

        task = workspace["pending_chat_tasks"]["tester"]
        self.assertIs(task["future"], future)
        self.assertEqual(task["kind"], "answer")
        self.assertEqual(task["question"], "What happens after login fails?")
        self.assertIs(executor.submit.call_args.args[0], app._answer_question_in_background)

    def test_background_chat_result_is_added_to_history(self):
        workspace = {
            "chat_histories": {},
            "pending_research": {},
        }
        decision = ChatDecision(
            answerable=True,
            answer="Đăng nhập bị khóa.",
            sources=("login.md#Lockout",),
        )

        app._store_chat_decision(workspace, "tester", "Login error?", decision)

        self.assertEqual(
            workspace["chat_histories"]["tester"],
            [
                {"role": "user", "content": "Login error?"},
                {
                    "role": "assistant",
                    "content": (
                        "Đăng nhập bị khóa.\n\n"
                        "**Nguồn:** `login.md#Lockout`"
                    ),
                },
            ],
        )

    def test_background_chat_result_stores_token_counts(self):
        workspace = {
            "chat_histories": {},
            "pending_research": {},
        }
        decision = ChatDecision(
            answerable=True,
            answer="Hệ thống hỗ trợ 4 đồng tiền thanh toán.",
            sources=("omnipay_srs.md#2.2",),
            prompt_tokens=1520,
            candidates_tokens=45,
            total_tokens=1565,
        )

        app._store_chat_decision(workspace, "developer", "Có những loại tiền nào?", decision)

        self.assertEqual(
            workspace["chat_histories"]["developer"],
            [
                {"role": "user", "content": "Có những loại tiền nào?"},
                {
                    "role": "assistant",
                    "content": (
                        "Hệ thống hỗ trợ 4 đồng tiền thanh toán.\n\n"
                        "**Nguồn:** `omnipay_srs.md#2.2`"
                    ),
                    "prompt_tokens": 1520,
                    "candidates_tokens": 45,
                    "total_tokens": 1565,
                },
            ],
        )

    def test_loads_chat_log_as_separate_supplemental_context(self):
        uploaded_file = SimpleNamespace(
            name="discussion.md",
            getvalue=lambda: b"# Chat log\n## User\nAdd a retry rule.",
        )

        reference = app._load_conversation_log_references([uploaded_file])[0]

        self.assertEqual(reference.label, CONVERSATION_LOG_LABEL)
        self.assertEqual(reference.name, "discussion.md")
        self.assertEqual(
            reference.source_path,
            "uploaded_conversation_logs/discussion.md",
        )
        self.assertIn("Add a retry rule.", reference.content)

    def test_reads_utf8_markdown_and_text_uploads(self):
        for filename in ("design.md", "meeting.txt"):
            uploaded_file = SimpleNamespace(
                name=filename,
                getvalue=lambda: b"Meeting notes",
            )
            self.assertEqual(app._read_uploaded_file(uploaded_file), "Meeting notes")

    def test_rejects_unsupported_or_non_utf8_upload(self):
        with self.assertRaisesRegex(ValueError, "chỉ hỗ trợ .md hoặc .txt"):
            app._read_uploaded_file(
                SimpleNamespace(name="design.pdf", getvalue=lambda: b"data")
            )
        with self.assertRaisesRegex(ValueError, "không phải UTF-8"):
            app._read_uploaded_file(
                SimpleNamespace(name="design.txt", getvalue=lambda: b"\xff")
            )

    def test_rejects_empty_upload(self):
        with self.assertRaisesRegex(ValueError, "đang rỗng"):
            app._read_uploaded_file(
                SimpleNamespace(name="empty.md", getvalue=lambda: b" \n")
            )

    def test_analysis_batch_includes_uploaded_file_in_workspace_references(self):
        uploaded_file = SimpleNamespace(
            name="omnipay_srs.md",
            getvalue=lambda: b"# OmniPay Core SRS\nSystem specs.",
        )
        saved_doc = SimpleNamespace(
            source_path="agent-document/data/uploads/omnipay_srs.md",
            source_name="omnipay_srs.md",
        )
        store = SimpleNamespace(save_upload=Mock(return_value=saved_doc))
        workspaces = {}
        generator = SimpleNamespace(
            generate=Mock(return_value="Output analysis content"),
            last_token_usage={"prompt_tokens": 1200, "candidates_tokens": 300, "total_tokens": 1500},
        )

        with (
            patch.object(app, "load_repository_references", return_value=()),
            patch.object(app, "GeminiGenerator", return_value=generator),
            patch.object(app.st, "progress", return_value=SimpleNamespace(progress=Mock(), empty=Mock())),
            patch.object(app.st, "spinner", return_value=Mock(__enter__=Mock(), __exit__=Mock())),
            patch.object(app, "_save_workspaces"),
        ):
            app._run_analysis_batch(
                uploaded_files=[uploaded_file],
                conversation_log_files=[],
                roles=["developer"],
                model_name="gemini-3.5-flash-lite",
                store=store,
                workspaces=workspaces,
            )

        self.assertEqual(len(workspaces), 1)
        workspace = next(iter(workspaces.values()))
        self.assertIn("omnipay_srs.md", [r.name for r in workspace["references"]])
        first_ref = workspace["references"][0]
        self.assertEqual(first_ref.name, "omnipay_srs.md")
        self.assertEqual(first_ref.content, "# OmniPay Core SRS\nSystem specs.")
        self.assertEqual(
            workspace["token_usage"]["developer"],
            {"prompt_tokens": 1200, "candidates_tokens": 300, "total_tokens": 1500},
        )


class StreamlitUiIntegrationTests(unittest.TestCase):
    def test_background_worker_runs_tts_off_main_thread(self):
        decision = ChatDecision(
            answerable=True,
            answer="Tài khoản bị khóa 15 phút.",
            sources=("design_auth_01.md#Lockout",),
        )
        fake_wav = Path(APP_DIRECTORY / "tests") / "__dummy_tts__.wav"
        fake_tts = SimpleNamespace(audio_path=fake_wav, engine="local_waveform_fallback")
        mock_gen = SimpleNamespace(answer_question=Mock(return_value=decision))

        with (
            patch.object(app, "GeminiGenerator", return_value=mock_gen),
            patch.object(app, "synthesize_speech_to_wav", return_value=fake_tts) as synth,
        ):
            res_decision, tts_meta = app._answer_question_in_background(
                "Gemini-3.5-Flash",
                "Bao lâu?",
                "tester",
                "# Output",
                (),
                (),
                synthesize_tts=True,
            )

        self.assertIs(res_decision, decision)
        synth.assert_called_once()
        self.assertEqual(tts_meta["tts_engine"], "local_waveform_fallback")

    def test_settings_theme_reset_and_shortcuts_clear_stale_widgets(self):
        from streamlit.testing.v1 import AppTest

        at = AppTest.from_file(str(APP_DIRECTORY / "app.py"), default_timeout=15)
        at.session_state["catalog_indexed"] = True
        at.run()
        self.assertEqual(at.exception, [])
        self.assertEqual(at.sidebar.toggle[0].value, True)

        at.segmented_control(key="settings-theme-control").set_value("dark").run()
        at.segmented_control(key="settings-theme-control").set_value("light").run()
        self.assertEqual(at.session_state["theme_mode"], "light")
        self.assertEqual(at.session_state["custom_bg"], "")

        at.color_picker(key="settings-bg-picker").set_value("#112233").run()
        at.color_picker(key="settings-text-picker").set_value("#eeddcc").run()
        self.assertEqual(at.session_state["custom_bg"], "#112233")
        self.assertEqual(at.session_state["custom_text"], "#eeddcc")

        at.button(key="reset-theme-btn").click().run()
        self.assertEqual(at.session_state["theme_mode"], "system")
        self.assertEqual(at.session_state["custom_bg"], "")
        self.assertEqual(at.session_state["custom_text"], "")

        at.text_input(key="sc-toggle-input").set_value("ctrl+k").run()
        at.text_input(key="sc-focus-input").set_value("alt+k").run()
        for btn in at.button:
            if "Khôi phục phím tắt" in btn.label or "Reset Default Shortcuts" in btn.label:
                btn.click().run()
                break
        self.assertEqual(
            at.session_state["shortcuts"], {"toggle_chat": "ctrl+/", "focus_chat": "/"}
        )
        self.assertEqual(at.text_input(key="sc-toggle-input").value, "Ctrl+/")
        self.assertEqual(at.text_input(key="sc-focus-input").value, "/")
        self.assertEqual(at.exception, [])

    def test_populated_workspace_tester_filter_fullview_and_background_tts(self):
        from concurrent.futures import Future
        from streamlit.testing.v1 import AppTest

        decision = ChatDecision(
            answerable=True,
            answer="Tối đa 5 lần sai mật khẩu.",
            sources=("design_auth_01.md#Lockout",),
            prompt_tokens=100,
            candidates_tokens=20,
            total_tokens=120,
        )
        fake_wav = Path(APP_DIRECTORY / "tests") / "__dummy_tts__.wav"
        future: Future = Future()
        future.set_result((decision, {"audio_path": str(fake_wav), "tts_engine": "local_waveform_fallback"}))

        tester_md = (
            "## Test Cases\n\n"
            "| ID | Scenario | Steps | Type |\n"
            "| --- | --- | --- | --- |\n"
            "| TC_1 | Happy login | 1. OK | Happy Path |\n"
            "| TC_2 | SQL injection `' OR 1=1--` | 1. Input `' OR 1=1--`<br>2. Submit | Security |\n"
        )
        workspaces = {
            "ws1": {
                "source_name": "design_auth_01.md",
                "created_at": "20261204_120000",
                "source_path": "docs/design_auth_01.md",
                "model": "Gemini-3.5-Flash",
                "provider": "openai_stu",
                "online_mode": True,
                "rag_mode": "hybrid",
                "enable_tts": True,
                "chroma_chunks": 12,
                "outputs": {"pm": "# PM Summary", "tester": tester_md},
                "output_audios": {},
                "errors": {"developer": "Gateway 503"},
                "token_usage": {},
                "references": (),
                "chat_histories": {
                    "tester": [
                        {"role": "user", "content": "Hi"},
                        {"role": "assistant", "content": "Hello"},
                    ]
                },
                "pending_research": {},
                "pending_chat_tasks": {
                    "tester": {
                        "kind": "answer",
                        "question": "Bao nhiêu lần sai mật khẩu?",
                        "future": future,
                        "started_at": 0.0,
                        "description": "Answering...",
                    }
                },
                "chat_errors": {},
            }
        }

        at = AppTest.from_file(str(APP_DIRECTORY / "app.py"), default_timeout=15)
        at.session_state["catalog_indexed"] = True
        at.session_state["analysis_workspaces"] = workspaces
        at.session_state["active_workspace_id"] = "ws1"
        at.session_state["active_role"] = "tester"
        at.run()

        # Resolved background future cleanly without main-thread TTS call
        self.assertEqual(at.exception, [])
        self.assertEqual(
            at.session_state["analysis_workspaces"]["ws1"]["chat_histories"]["tester"][-1]["tts_engine"],
            "local_waveform_fallback",
        )

        # Filter Tester rows without mangling backticks or <br>
        at.segmented_control(key="tester-filter-ws1").set_value("Security").run()
        md_dump = "\n".join(m.value for m in at.markdown)
        self.assertNotIn("&#x27;", md_dump)
        self.assertNotIn("&lt;br&gt;", md_dump)
        self.assertIn("`' OR 1=1--`", md_dump)

        # Toggle Output Full View, Chat Half View (1/2), Chat Full View, and [-] Collapse + Proxy reopen
        at.button(key="output-fullview-toggle-btn").click().run()
        self.assertTrue(at.session_state["output_full_view"])
        at.button(key="floating-chat-halfview-btn").click().run()
        self.assertEqual(at.session_state["chat_view_mode"], "half")
        self.assertFalse(at.session_state["chat_full_view"])
        at.button(key="floating-chat-fullview-btn").click().run()
        self.assertEqual(at.session_state["chat_view_mode"], "full")
        self.assertTrue(at.session_state["chat_full_view"])
        at.button(key="floating-chat-fullview-btn").click().run()
        self.assertEqual(at.session_state["chat_view_mode"], "compact")
        self.assertFalse(at.session_state["chat_full_view"])
        at.button(key="floating-chat-collapse-btn").click().run()
        self.assertFalse(at.session_state["chat_open"])
        at.button(key="chat-fab-proxy-btn").click().run()
        self.assertTrue(at.session_state["chat_open"])
        self.assertEqual(at.exception, [])


if __name__ == "__main__":
    unittest.main()
