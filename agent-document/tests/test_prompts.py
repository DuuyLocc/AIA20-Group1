import unittest

from scandoc_agent.context_resolver import (
    CONVERSATION_LOG_LABEL,
    GENERATED_OUTPUT_LABEL,
    ResolvedReference,
)
from scandoc_agent.markdown_parser import parse_markdown
from scandoc_agent.prompts import (
    build_chat_instruction,
    build_document_context,
    build_role_instruction,
)


class SupplementalContextPromptTests(unittest.TestCase):
    def test_document_context_marks_conversation_log_as_unverified_context(self):
        document = parse_markdown("# Login\nApproved login flow.", "login.md")
        conversation_log = ResolvedReference(
            label=CONVERSATION_LOG_LABEL,
            name="login-chat.md",
            content="## User\nAdd account lockout.\n## Assistant\nUse 5 attempts.",
            source_path="uploaded_conversation_logs/login-chat.md",
        )

        context = build_document_context(document, (conversation_log,))

        self.assertIn("Tài liệu chính: login.md", context)
        self.assertIn("Bối cảnh hội thoại bổ sung: login-chat.md", context)
        self.assertIn("không phải đặc tả đã phê duyệt", context)
        self.assertIn("chưa được xác minh", context)

    def test_analysis_and_chat_prompts_distinguish_log_claims(self):
        analysis_instruction = build_role_instruction("ba")
        chat_instruction = build_chat_instruction(
            "ba",
            "# Analysis",
            ("login.md", "login-chat.md"),
            ("login-chat.md",),
        )

        self.assertIn("Assistant và gợi ý Gemini research", analysis_instruction)
        self.assertIn("`login-chat.md`", chat_instruction)
        self.assertIn("chưa được xác minh", chat_instruction)

    def test_chat_prompt_identifies_generated_output_as_searchable_evidence(self):
        generated_output = ResolvedReference(
            label=GENERATED_OUTPUT_LABEL,
            name="test_cases.md",
            content="# Test cases\n## TC_LOGIN_02",
            source_path="generated_outputs/test_cases.md",
        )

        instruction = build_chat_instruction(
            "tester",
            generated_output.content,
            ("test_cases.md",),
            references=(generated_output,),
        )

        self.assertIn("`test_cases.md`", instruction)
        self.assertIn("output được tạo", instruction)
        self.assertIn("trích dẫn heading của output", instruction)


if __name__ == "__main__":
    unittest.main()
