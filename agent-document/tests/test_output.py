import unittest

from scandoc_agent.output import normalize_markdown_output, render_chat_log, render_output


class ChatLogTests(unittest.TestCase):
    def test_marks_research_suggestions_as_unverified(self):
        rendered = render_chat_log(
            "logic.md",
            "pm",
            [
                {"role": "user", "content": "Question"},
                {
                    "role": "assistant",
                    "source_kind": "research",
                    "content": "Possible suggestion.",
                },
            ],
        )

        self.assertIn("File phân tích:** `logic.md`", rendered)
        self.assertIn("## User", rendered)
        self.assertIn("Gemini research suggestion (chưa xác minh)", rendered)

    def test_unwraps_fenced_markdown_tables_and_cleans_br_tags(self):
        raw_llm_output = (
            "```markdown\n"
            "Danh sách test case:\n"
            "    | ID | Scenario | Steps |\n"
            "    | --- | --- | --- |\n"
            "    | 1 | Login | 1. Mở trang<br>2. Nhập pass\n"
        )
        cleaned = normalize_markdown_output(raw_llm_output)
        self.assertNotIn("```markdown", cleaned)
        self.assertNotIn("<br>", cleaned)
        self.assertIn("\n\n| ID | Scenario | Steps |", cleaned)
        self.assertTrue(cleaned.endswith("1. Mở trang · 2. Nhập pass |"))

        full_doc = render_output("tester", "design_auth_01.md", raw_llm_output, ())
        self.assertNotIn("```markdown", full_doc)

        mid_fenced = (
            "Phần mở đầu:\n"
            "```markdown\n"
            "| ID | Type |\n"
            "| --- | --- |\n"
            "| TC-01 | Happy Path |\n"
            "```\n"
            "## Ghi chú bổ sung\n"
            "Nội dung bên dưới không bị biến thành code block."
        )
        cleaned_mid = normalize_markdown_output(mid_fenced)
        self.assertNotIn("```", cleaned_mid)
        self.assertIn("## Ghi chú bổ sung", cleaned_mid)


if __name__ == "__main__":
    unittest.main()
