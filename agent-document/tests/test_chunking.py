import unittest

from scandoc_agent.chunking import section_paths, split_markdown_chunks
from scandoc_agent.markdown_parser import parse_markdown


class ChunkingTests(unittest.TestCase):
    def test_long_prose_is_split_with_overlap_without_losing_text(self):
        first = " ".join(f"alpha{i}" for i in range(24))
        second = " ".join(f"beta{i}" for i in range(24))
        chunks = split_markdown_chunks(
            f"{first}\n\n{second}",
            max_tokens=12,
            overlap_tokens=4,
        )

        self.assertGreater(len(chunks), 2)
        self.assertTrue(all(len(chunk.split()) <= 12 for chunk in chunks))
        self.assertTrue(any("alpha23" in chunk for chunk in chunks))
        self.assertTrue(any("beta23" in chunk for chunk in chunks))

    def test_each_table_chunk_repeats_header_and_keeps_all_rows(self):
        rows = [f"| TC-{index:02} | Scenario {index} |" for index in range(1, 13)]
        markdown = "\n".join(
            ["| ID | Scenario |", "| --- | --- |", *rows]
        )
        chunks = split_markdown_chunks(markdown, max_tokens=18, overlap_tokens=0)

        self.assertGreater(len(chunks), 1)
        for chunk in chunks:
            self.assertTrue(chunk.startswith("| ID | Scenario |\n| --- | --- |"))
        for index in range(1, 13):
            self.assertTrue(any(f"TC-{index:02}" in chunk for chunk in chunks))

    def test_section_paths_keep_heading_ancestry(self):
        document = parse_markdown(
            "# Account\n## Login\n### Validation\nRules.",
            "auth.md",
        )

        self.assertEqual(
            section_paths(document.sections),
            ["Account", "Account > Login", "Account > Login > Validation"],
        )


if __name__ == "__main__":
    unittest.main()
