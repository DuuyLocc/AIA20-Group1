import re
import unittest
from datetime import datetime

from scandoc_agent.ui_logging import (
    LOG_LEVELS,
    BatchValidationResult,
    ProgressSnapshot,
    append_terminal_log,
    build_progress_snapshot,
    filter_tester_rows,
    parse_tester_table,
    render_progress_card_html,
    render_status_banner_html,
    render_terminal_html,
    validate_batch_preflight,
)


class TerminalLoggingTests(unittest.TestCase):
    def test_log_levels_constant_contains_expected_levels(self):
        self.assertEqual(LOG_LEVELS, {"INFO", "DONE", "WARN", "ERROR"})

    def test_append_terminal_log_normalizes_level_formats_ts_and_trims(self):
        logs: list[dict[str, str]] = []
        t1 = datetime(2026, 12, 4, 9, 5, 1)
        t2 = datetime(2026, 12, 4, 9, 5, 2)
        t3 = datetime(2026, 12, 4, 9, 5, 3)

        append_terminal_log(logs, "done", "Parsed doc", max_entries=2, now=t1)
        append_terminal_log(logs, "DEBUG", "Unknown becomes INFO", max_entries=2, now=t2)
        returned = append_terminal_log(logs, " warn ", "Slow network", max_entries=2, now=t3)

        self.assertIs(returned, logs)
        self.assertEqual(
            logs,
            [
                {"ts": "09:05:02", "level": "INFO", "msg": "Unknown becomes INFO"},
                {"ts": "09:05:03", "level": "WARN", "msg": "Slow network"},
            ],
        )

    def test_append_terminal_log_handles_non_positive_max_entries(self):
        logs = [{"ts": "09:00:00", "level": "INFO", "msg": "Old"}]
        append_terminal_log(logs, "ERROR", "Dropped", max_entries=0)
        self.assertEqual(logs, [])

    def test_render_terminal_html_empty_and_escaped_xss(self):
        empty_html = render_terminal_html([], empty_text="<empty & safe>")
        self.assertIn('id="scandoc-terminal-log"', empty_html)
        self.assertIn("#0b1220", empty_html)
        self.assertIn("max-height: 185px; overflow-y: auto;", empty_html)
        self.assertIn("font-size: 12px", empty_html)
        self.assertIn("monospace", empty_html)
        self.assertIn("&lt;empty &amp; safe&gt;", empty_html)

        logs = [
            {"ts": "10:00:01", "level": "INFO", "msg": "Init"},
            {"ts": "10:00:02", "level": "DONE", "msg": "Ready"},
            {"ts": "10:00:03", "level": "WARN", "msg": "Check"},
            {"ts": "10:00:04", "level": "ERROR", "msg": '<script>alert("xss")</script>'},
        ]
        rendered = render_terminal_html(logs)
        self.assertIn('id="scandoc-terminal-log"', rendered)
        self.assertIn("[INFO]", rendered)
        self.assertIn("[DONE]", rendered)
        self.assertIn("[WARN]", rendered)
        self.assertIn("[ERROR]", rendered)
        self.assertIn("#38bdf8", rendered)
        self.assertIn("#4ade80", rendered)
        self.assertIn("#fbbf24", rendered)
        self.assertIn("#f87171", rendered)
        self.assertNotIn("<script>", rendered)
        self.assertIn("&lt;script&gt;alert(&quot;xss&quot;)&lt;/script&gt;", rendered)


class ProgressSnapshotTests(unittest.TestCase):
    def test_build_progress_snapshot_clamps_percent_and_formats_elapsed(self):
        over = build_progress_snapshot(10, 4, "Done", elapsed_seconds=3.456, state_kind="success")
        self.assertEqual(over.percent, 100)
        self.assertEqual(over.elapsed_text, "3.5s")
        self.assertEqual(over.state_kind, "success")

        under = build_progress_snapshot(-2, 5, "Start", elapsed_seconds=-1.2, state_kind="idle")
        self.assertEqual(under.percent, 0)
        self.assertEqual(under.elapsed_text, "0.0s")
        self.assertEqual(under.state_kind, "idle")

        zero_total = build_progress_snapshot(3, 0, "Zero", state_kind="running")
        self.assertEqual(zero_total.percent, 0)

    def test_build_progress_snapshot_stages_vi_and_en(self):
        vi_mid = build_progress_snapshot(2, 4, "Đang sinh...", state_kind="running", lang="vi")
        self.assertEqual(
            vi_mid.stages,
            (
                ("Đọc & Chunk", True),
                ("Index Vector", True),
                ("Sinh Role Output", True),
                ("Sẵn sàng", False),
            ),
        )

        en_done = build_progress_snapshot(4, 4, "Complete", state_kind="success", lang="en")
        self.assertEqual(
            en_done.stages,
            (
                ("Parse & Chunk", True),
                ("Vector Index", True),
                ("Generate Roles", True),
                ("Ready", True),
            ),
        )

        vi_idle = build_progress_snapshot(0, 4, "Chờ", state_kind="idle", lang="vi")
        self.assertEqual(
            vi_idle.stages,
            (
                ("Đọc & Chunk", False),
                ("Index Vector", False),
                ("Sinh Role Output", False),
                ("Sẵn sàng", False),
            ),
        )

        en_error = build_progress_snapshot(4, 4, "Failed", state_kind="error", lang="en")
        self.assertFalse(en_error.stages[-1][1])

    def test_render_progress_card_html_structure_escaping_and_min_font_size(self):
        snapshot = ProgressSnapshot(
            percent=65,
            status_text='Processing <img src=x onerror="alert(1)">',
            elapsed_text="4.2s",
            state_kind="running",
            stages=(
                ("Đọc & Chunk", True),
                ("Index Vector", True),
                ("Sinh Role Output", True),
                ("Sẵn sàng", False),
            ),
        )
        rendered = render_progress_card_html(snapshot)

        self.assertIn("border-radius:", rendered)
        self.assertIn("width: 65%;", rendered)
        self.assertIn("65% · 4.2s", rendered)
        self.assertIn('data-state="running"', rendered)
        self.assertIn("✓ Đọc &amp; Chunk", rendered)
        self.assertIn("○ Sẵn sàng", rendered)
        self.assertNotIn("<img", rendered)
        self.assertIn("&lt;img src=x onerror=&quot;alert(1)&quot;&gt;", rendered)

        font_sizes = [int(size) for size in re.findall(r"font-size:\s*(\d+)px", rendered)]
        self.assertTrue(font_sizes)
        self.assertTrue(all(size >= 12 for size in font_sizes))


class StatusBannerTests(unittest.TestCase):
    def test_render_status_banner_html_escapes_and_handles_source_hint(self):
        banner = render_status_banner_html(
            "Lỗi <Provider>",
            "Token không hợp lệ & hết hạn",
            kind="error",
            source_hint="file: .env -> OPENAI_API_KEY",
        )
        self.assertIn('role="alert"', banner)
        self.assertIn('data-kind="error"', banner)
        self.assertIn("Lỗi &lt;Provider&gt;", banner)
        self.assertIn("Token không hợp lệ &amp; hết hạn", banner)
        self.assertIn("file: .env -&gt; OPENAI_API_KEY", banner)

        warn_banner = render_status_banner_html(
            "Cảnh báo",
            "Chưa chọn file",
            kind="warn",
            source_hint="   ",
        )
        self.assertIn('data-kind="warning"', warn_banner)
        self.assertNotIn("margin-top: 6px", warn_banner)


class TesterTableParserTests(unittest.TestCase):
    def test_parse_tester_table_and_filter_rows(self):
        from scandoc_agent.ui_logging import TesterTableData

        md = """
# Tester Test Cases

```json
{"not": "a table | pipe"}
```

```markdown
| ID | Scenario | Pre-condition | Steps | Expected Result | Type | Source |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| `TC-001` | Đăng nhập thành công | Tài khoản hợp lệ | 1. Nhập `email`<br>2. Nhấn Login | Chuyển về `/home` | `Happy Path` | `auth.md#2.1` |
| `TC-002` | Sai mật khẩu | | 1. Nhập sai pass \\| thử lại | Báo lỗi 401 | `Validation` |  |
| `TC-003` | Tài khoản bị khóa | Đã sai 5 lần | 1. Đăng nhập | Thông báo khóa 15 phút | `happy path` | `auth.md#2.3` |
| `TC-004` | Vượt quá giới hạn ký tự | | 1. Nhập 256 ký tự | Báo lỗi độ dài | Boundary | `auth.md#2.4` |
```

## Notes
Done.
"""
        parsed = parse_tester_table(md)
        self.assertIsInstance(parsed, TesterTableData)
        assert parsed is not None

        self.assertEqual(
            parsed.headers,
            ("ID", "Scenario", "Pre-condition", "Steps", "Expected Result", "Type", "Source"),
        )
        self.assertEqual(len(parsed.rows), 4)
        self.assertEqual(parsed.rows[0]["ID"], "TC-001")
        self.assertEqual(parsed.rows[0]["Steps"], "1. Nhập `email`<br>2. Nhấn Login")
        self.assertEqual(parsed.rows[0]["Type"], "Happy Path")
        self.assertEqual(parsed.rows[1]["Pre-condition"], "")
        self.assertEqual(parsed.rows[1]["Steps"], "1. Nhập sai pass | thử lại")
        self.assertEqual(parsed.rows[1]["Source"], "")
        self.assertEqual(parsed.types, ("Happy Path", "Validation", "Boundary"))

        self.assertEqual(len(filter_tester_rows(parsed, "ALL")), 4)
        self.assertEqual(len(filter_tester_rows(parsed, "all")), 4)
        happy_rows = filter_tester_rows(parsed, "  HAPPY PATH ")
        self.assertEqual([r["ID"] for r in happy_rows], ["TC-001", "TC-003"])
        boundary_rows = filter_tester_rows(parsed, "boundary")
        self.assertEqual([r["ID"] for r in boundary_rows], ["TC-004"])
        self.assertEqual(filter_tester_rows(parsed, "Security"), ())

    def test_parse_tester_table_returns_none_when_no_valid_table(self):
        self.assertIsNone(parse_tester_table(""))
        self.assertIsNone(parse_tester_table("# Only heading\n\nNo table here."))
        self.assertIsNone(
            parse_tester_table("| Col1 | Col2 |\n| not-a-separator | row |\n| a | b |")
        )
        self.assertIsNone(
            parse_tester_table("```python\n| A | B |\n|---|---|\n| 1 | 2 |\n```")
        )

    def test_filter_tester_rows_without_type_column(self):
        table = parse_tester_table("| ID | Scenario |\n| --- | --- |\n| TC-1 | Basic |")
        assert table is not None
        self.assertEqual(table.types, ())
        self.assertEqual(len(filter_tester_rows(table, "ALL")), 1)
        self.assertEqual(filter_tester_rows(table, "Happy Path"), ())


class BatchPreflightValidationTests(unittest.TestCase):
    def test_validation_order_and_messages(self):
        # 1) No files takes precedence over everything else
        res1 = validate_batch_preflight(
            file_count=0,
            selected_roles=[],
            has_conversation_log=True,
            max_files_allowed=None,
            provider_ready=False,
            provider_error="Missing key",
            model_supported=False,
        )
        self.assertEqual(
            res1,
            BatchValidationResult(
                ok=False,
                kind="warning",
                message="Hãy tải lên hoặc chọn ít nhất một file .md / .txt.",
            ),
        )

        # 2) Missing roles or max_files_allowed is None
        res2a = validate_batch_preflight(
            file_count=2,
            selected_roles=[],
            has_conversation_log=True,
            max_files_allowed=3,
            provider_ready=False,
        )
        self.assertEqual(res2a.kind, "warning")
        self.assertEqual(res2a.message, "Hãy chọn ít nhất một role.")

        res2b = validate_batch_preflight(
            file_count=1,
            selected_roles=("pm",),
            has_conversation_log=False,
            max_files_allowed=None,
            provider_ready=True,
        )
        self.assertEqual(res2b.kind, "warning")
        self.assertEqual(res2b.message, "Hãy chọn ít nhất một role.")

        # 3) Conversation log requires exactly 1 DD file
        res3 = validate_batch_preflight(
            file_count=2,
            selected_roles=["pm"],
            has_conversation_log=True,
            max_files_allowed=3,
            provider_ready=False,
        )
        self.assertEqual(
            res3,
            BatchValidationResult(
                ok=False,
                kind="error",
                message=(
                    "Khi dùng conversation log làm context, hãy chọn đúng một file DD "
                    "cho mỗi lượt phân tích."
                ),
            ),
        )

        # 4) Provider readiness (custom & fallback message)
        res4_custom = validate_batch_preflight(
            file_count=1,
            selected_roles=["tester"],
            has_conversation_log=True,
            max_files_allowed=3,
            provider_ready=False,
            provider_error="Ollama chưa chạy.",
            model_supported=False,
        )
        self.assertEqual(
            res4_custom,
            BatchValidationResult(ok=False, kind="error", message="Ollama chưa chạy."),
        )

        res4_default = validate_batch_preflight(
            file_count=1,
            selected_roles=["tester"],
            has_conversation_log=False,
            max_files_allowed=3,
            provider_ready=False,
        )
        self.assertEqual(
            res4_default,
            BatchValidationResult(
                ok=False,
                kind="error",
                message="Provider hiện tại chưa sẵn sàng.",
            ),
        )

        # 5) Unsupported model (custom & fallback message)
        res5_custom = validate_batch_preflight(
            file_count=4,
            selected_roles=["tester"],
            has_conversation_log=False,
            max_files_allowed=3,
            provider_ready=True,
            model_supported=False,
            unsupported_model_message="Token không hỗ trợ model X.",
        )
        self.assertEqual(
            res5_custom,
            BatchValidationResult(
                ok=False,
                kind="error",
                message="Token không hỗ trợ model X.",
            ),
        )

        res5_default = validate_batch_preflight(
            file_count=1,
            selected_roles=["tester"],
            has_conversation_log=False,
            max_files_allowed=3,
            provider_ready=True,
            model_supported=False,
        )
        self.assertEqual(
            res5_default,
            BatchValidationResult(
                ok=False,
                kind="error",
                message="Model hiện tại không được Token hỗ trợ.",
            ),
        )

        # 6) Exceeds max_files_allowed
        res6 = validate_batch_preflight(
            file_count=4,
            selected_roles=["pm", "ba"],
            has_conversation_log=False,
            max_files_allowed=2,
            provider_ready=True,
            model_supported=True,
        )
        self.assertEqual(
            res6,
            BatchValidationResult(
                ok=False,
                kind="error",
                message="Mỗi lượt tối đa 2 file để giữ số request trong giới hạn model.",
            ),
        )

        # 7) Success
        res_ok = validate_batch_preflight(
            file_count=1,
            selected_roles=["pm", "tester"],
            has_conversation_log=True,
            max_files_allowed=3,
            provider_ready=True,
            model_supported=True,
        )
        self.assertEqual(res_ok, BatchValidationResult(ok=True, kind=None, message=None))


if __name__ == "__main__":
    unittest.main()
