import contextlib
import io
import os
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch


PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

import agent
from scandoc_agent import cli, config


class LoadMarkdownSourcesTests(unittest.TestCase):
    def test_loads_repository_auth_document(self):
        source_path = PROJECT_ROOT / "docs" / "design_auth_01.md"

        result = agent.load_markdown_sources(str(source_path))

        self.assertIn("DETAIL DESIGN", result)
        self.assertIn("AUTH_01", result)

    def test_loads_repository_sample_document(self):
        sample_path = PROJECT_ROOT / "docs" / "sample_doc.md"

        result = agent.load_markdown_sources(str(sample_path))

        self.assertIn("Tài liệu Hướng dẫn Nội bộ", result)
        self.assertIn("Chính sách hoàn tiền", result)

    def test_loads_single_markdown_file_with_source_markers(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            markdown_file = Path(temp_dir) / "design.md"
            markdown_file.write_text("# Login\nEmail is required.", encoding="utf-8")

            result = agent.load_markdown_sources(str(markdown_file))

        self.assertIn("--- BẮT ĐẦU TÀI LIỆU: design.md ---", result)
        self.assertIn("# Login\nEmail is required.", result)
        self.assertIn("--- KẾT THÚC TÀI LIỆU: design.md ---", result)

    def test_loads_nested_markdown_files_in_sorted_order_only(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            (root / "b.md").write_text("B", encoding="utf-8")
            (root / "a.md").write_text("A", encoding="utf-8")
            nested = root / "nested"
            nested.mkdir()
            (nested / "c.md").write_text("C", encoding="utf-8")
            (root / "ignored.txt").write_text("Ignore", encoding="utf-8")

            result = agent.load_markdown_sources(str(root))

        self.assertLess(result.index("TÀI LIỆU: a.md"), result.index("TÀI LIỆU: b.md"))
        self.assertLess(result.index("TÀI LIỆU: b.md"), result.index("TÀI LIỆU: c.md"))
        self.assertNotIn("Ignore", result)

    def test_missing_path_raises_file_not_found(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            missing_path = Path(temp_dir) / "missing.md"

            with self.assertRaises(FileNotFoundError):
                agent.load_markdown_sources(str(missing_path))

    def test_non_markdown_file_is_rejected(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            text_file = Path(temp_dir) / "notes.txt"
            text_file.write_text("Not Markdown", encoding="utf-8")

            with self.assertRaises(ValueError):
                agent.load_markdown_sources(str(text_file))

    def test_empty_directory_is_rejected(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            with self.assertRaises(ValueError):
                agent.load_markdown_sources(temp_dir)


class AgentTests(unittest.TestCase):
    def test_cli_defaults_to_repository_auth_document(self):
        with (
            patch.object(agent.sys, "argv", ["agent.py"]),
            patch.object(cli, "run_agent") as run_agent,
        ):
            agent.main()

        run_agent.assert_called_once_with(
            "docs/design_auth_01.md",
            None,
            agent.DEFAULT_MODEL,
        )

    def test_cli_accepts_selected_file_argument(self):
        source_path = "..\\input_document\\design_auth_03.md"
        argv = ["agent.py", "--file", source_path]

        with (
            patch.object(agent.sys, "argv", argv),
            patch.object(cli, "run_agent") as run_agent,
        ):
            agent.main()

        run_agent.assert_called_once_with(
            source_path,
            None,
            agent.DEFAULT_MODEL,
        )

    def test_system_instruction_contains_source_and_grounding_rule(self):
        instruction = agent.build_system_instruction("SOURCE-CONTENT")

        self.assertIn("SOURCE-CONTENT", instruction)
        self.assertIn("Chỉ sử dụng thông tin trong phần", instruction)

    def test_single_question_uses_mocked_gemini_client(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            markdown_file = Path(temp_dir) / "source.md"
            markdown_file.write_text("# Source", encoding="utf-8")
            output = io.StringIO()

            with (
                patch.dict(os.environ, {"GEMINI_API_KEY": "test-key"}),
                patch.object(config, "load_dotenv"),
                patch.object(agent.genai, "Client") as client_factory,
                contextlib.redirect_stdout(output),
            ):
                client = client_factory.return_value
                client.models.generate_content_stream.return_value = [
                    SimpleNamespace(text="mocked answer")
                ]

                agent.run_agent(
                    str(markdown_file),
                    single_question="What is in the source?",
                )

        client_factory.assert_called_once_with(api_key="test-key")
        client.models.generate_content_stream.assert_called_once()
        call = client.models.generate_content_stream.call_args.kwargs
        self.assertEqual(call["model"], agent.DEFAULT_MODEL)
        self.assertEqual(call["contents"], "What is in the source?")
        self.assertIn("mocked answer", output.getvalue())

    def test_loads_env_file_relative_to_agent_script(self):
        with (
            patch.dict(os.environ, {"GEMINI_API_KEY": "test-key"}),
            patch.object(config, "load_dotenv") as load_dotenv,
        ):
            self.assertEqual(config.get_api_key(), "test-key")

        load_dotenv.assert_called_once_with(dotenv_path=config.ENV_FILE)

    def test_rejects_env_example_placeholder_as_missing_api_key(self):
        with (
            patch.dict(os.environ, {"GEMINI_API_KEY": "xxxxx"}),
            patch.object(config, "load_dotenv"),
            self.assertRaisesRegex(ValueError, "Chưa cấu hình GEMINI_API_KEY"),
        ):
            config.get_api_key()

    def test_interactive_chat_uses_mocked_gemini_client(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            markdown_file = Path(temp_dir) / "source.md"
            markdown_file.write_text("# Source", encoding="utf-8")
            output = io.StringIO()

            with (
                patch.dict(os.environ, {"GEMINI_API_KEY": "test-key"}),
                patch.object(config, "load_dotenv"),
                patch.object(agent.genai, "Client") as client_factory,
                patch("builtins.input", side_effect=["What is in the source?", "exit"]),
                contextlib.redirect_stdout(output),
            ):
                client = client_factory.return_value
                chat = client.chats.create.return_value
                chat.send_message_stream.return_value = [
                    SimpleNamespace(text="interactive answer")
                ]

                agent.run_agent(str(markdown_file))

        chat.send_message_stream.assert_called_once_with("What is in the source?")
        self.assertIn("interactive answer", output.getvalue())

    def test_missing_api_key_prints_utf8_error_and_exits_cleanly(self):
        with tempfile.TemporaryFile(mode="w+b") as output_file:
            stdout = io.TextIOWrapper(output_file, encoding="cp1252")

            with (
                patch.object(agent.sys, "stdout", stdout),
                patch.object(agent.sys, "argv", ["agent.py"]),
                patch.object(config, "load_dotenv"),
                patch.dict(os.environ, {"GEMINI_API_KEY": ""}),
                self.assertRaises(SystemExit) as raised,
            ):
                agent.main()

            stdout.flush()
            output_file.seek(0)
            output = output_file.read().decode("utf-8")

        self.assertEqual(raised.exception.code, 1)
        self.assertIn("Chưa cấu hình GEMINI_API_KEY", output)


if __name__ == "__main__":
    unittest.main()
