import tempfile
import unittest
from pathlib import Path

from scandoc_agent.storage import DraftDocumentStore


class DraftDocumentStoreTests(unittest.TestCase):
    def test_indexes_repository_and_saves_upload_with_related_links(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            input_dir = root / "input_document"
            common_dir = root / "common_document"
            input_dir.mkdir()
            common_dir.mkdir()
            (input_dir / "design_auth_01.md").write_text(
                "# AUTH_01\nLogin rules.", encoding="utf-8"
            )
            (common_dir / "security.md").write_text(
                "# Security\nJWT rules.", encoding="utf-8"
            )
            store = DraftDocumentStore(
                database_path=root / "agent-document" / "data" / "draft.sqlite3",
                project_root=root,
            )
            self.assertEqual(store.index_repository_documents(), 2)

            upload_content = (
                "# AUTH_03\n"
                "Registration flow relates to AUTH_01.\n"
                "[Login](../input_document/design_auth_01.md)\n"
            )
            draft = store.save_upload("design_auth_03.md", upload_content)
            duplicate = store.save_upload("renamed_auth_03.md", upload_content)
            relations = store.related_documents(draft.id)

            self.assertEqual(draft.status, "draft")
            self.assertTrue((root / draft.source_path).is_file())
            self.assertEqual(duplicate.id, draft.id)
            self.assertEqual(len(store.list_documents()), 3)
            self.assertEqual(
                {relation.source_name for relation in relations},
                {"design_auth_01.md"},
            )
            self.assertEqual(
                {relation.match_kind for relation in relations},
                {"markdown_link", "shared_identifier"},
            )

    def test_accepts_text_and_rejects_unsupported_upload(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            store = DraftDocumentStore(
                database_path=root / "draft.sqlite3",
                project_root=root,
            )

            stored = store.save_upload("meeting-notes.txt", "Logic note.")

            self.assertEqual(stored.source_name, "meeting-notes.txt")
            self.assertTrue((root / stored.source_path).is_file())

            with self.assertRaisesRegex(ValueError, "chỉ hỗ trợ .md hoặc .txt"):
                store.save_upload("spec.pdf", "not supported")


if __name__ == "__main__":
    unittest.main()
