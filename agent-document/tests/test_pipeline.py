import unittest

from scandoc_agent.context_resolver import ContextResolution
from scandoc_agent.markdown_parser import parse_markdown
from scandoc_agent.pipeline import analyze_document


class FakeGenerator:
    def __init__(self):
        self.roles = []

    def generate(self, role, document, references):
        self.roles.append(role)
        return f"# {role} result"


class PipelineTests(unittest.TestCase):
    def test_generates_only_selected_role_and_renders_metadata(self):
        document = parse_markdown("# Login\n## Overview\nLogin feature.", "login.md")
        context = ContextResolution(references=(), missing_targets=())
        generator = FakeGenerator()

        outputs = analyze_document(document, context, ["developer"], generator)

        self.assertEqual(generator.roles, ["developer"])
        self.assertIn("login.md", outputs["developer"])
        self.assertIn("# developer result", outputs["developer"])

    def test_supports_all_four_analysis_roles(self):
        document = parse_markdown("# Social feature\nSource.", "feature.md")
        context = ContextResolution(references=(), missing_targets=())
        generator = FakeGenerator()

        outputs = analyze_document(
            document,
            context,
            ["pm", "ba", "developer", "tester"],
            generator,
        )

        self.assertEqual(
            set(outputs),
            {"pm", "ba", "developer", "tester"},
        )
        self.assertEqual(generator.roles, ["pm", "ba", "developer", "tester"])
        self.assertTrue(outputs["pm"].startswith("# Product Manager Analysis"))
        self.assertTrue(outputs["ba"].startswith("# Business Analyst Analysis"))

    def test_requires_at_least_one_role(self):
        document = parse_markdown("# Login", "login.md")
        with self.assertRaisesRegex(ValueError, "ít nhất một vai trò"):
            analyze_document(document, ContextResolution((), ()), [], FakeGenerator())


if __name__ == "__main__":
    unittest.main()
