import tempfile
import unittest
from pathlib import Path

from scandoc_agent.context_resolver import (
    load_repository_references,
    resolve_references,
)
from scandoc_agent.markdown_parser import parse_markdown


class ContextResolverTests(unittest.TestCase):
    def test_loads_repository_product_documents_from_allowed_roots(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            input_dir = root / "input_document"
            common_dir = root / "common_document"
            input_dir.mkdir()
            common_dir.mkdir()
            (input_dir / "feature.md").write_text(
                "# Feature\nSource input.", encoding="utf-8"
            )
            (common_dir / "rules.md").write_text(
                "# Rules\nShared rules.", encoding="utf-8"
            )
            (root / "outside.md").write_text(
                "# Outside\nNot in a source directory.", encoding="utf-8"
            )

            references = load_repository_references(root)

        self.assertEqual(
            [reference.name for reference in references],
            ["feature.md", "rules.md"],
        )
        self.assertEqual(
            {reference.source_path for reference in references},
            {"input_document/feature.md", "common_document/rules.md"},
        )

    def test_resolves_auth03_and_its_referenced_documents(self):
        project_root = Path(__file__).resolve().parents[2]
        source_path = project_root / "input_document" / "design_auth_03.md"
        document = parse_markdown(
            source_path.read_text(encoding="utf-8"),
            source_name=source_path.name,
        )

        result = resolve_references(
            document.references,
            source_path=source_path,
            project_root=project_root,
        )

        self.assertEqual(len(result.references), 5)
        self.assertEqual(result.missing_targets, ())

    def test_resolves_project_references_and_reports_missing_files(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            (root / "input_document").mkdir()
            common_dir = root / "common_document"
            common_dir.mkdir()
            (common_dir / "security.md").write_text("# Security", encoding="utf-8")
            document = parse_markdown(
                "[Security](../common_document/security.md)\n"
                "[Missing](../common_document/missing.md)",
                "design.md",
            )

            result = resolve_references(document.references, project_root=root)

        self.assertEqual([item.name for item in result.references], ["security.md"])
        self.assertEqual(result.missing_targets, ("../common_document/missing.md",))

    def test_does_not_read_paths_outside_project_roots(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            (root / "input_document").mkdir()
            (root / "common_document").mkdir()
            document = parse_markdown(
                "[Outside](../../secret.md)",
                "design.md",
            )

            result = resolve_references(document.references, project_root=root)

        self.assertEqual(result.references, ())
        self.assertEqual(result.missing_targets, ("../../secret.md",))


if __name__ == "__main__":
    unittest.main()
