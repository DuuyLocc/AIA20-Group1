import unittest

from scandoc_agent.markdown_parser import parse_markdown


class MarkdownParserTests(unittest.TestCase):
    def test_extracts_headings_tables_and_local_markdown_links(self):
        content = """# Login
## Overview
Mục tiêu.
### Fields
| Name | Required |
| --- | --- |
| Email | Yes |
[Common](../common_document/security.md)
[Web](https://example.com)
```md
[Ignored](./ignored.md)
| not | a table |
```
"""
        parsed = parse_markdown(content, "login.md")

        self.assertEqual(parsed.title, "Login")
        self.assertEqual([section.title for section in parsed.sections], ["Login", "Overview", "Fields"])
        self.assertEqual(parsed.tables[0].headers, ("Name", "Required"))
        self.assertEqual(parsed.tables[0].rows, (("Email", "Yes"),))
        self.assertEqual([reference.target for reference in parsed.references], ["../common_document/security.md"])

    def test_rejects_empty_markdown(self):
        with self.assertRaisesRegex(ValueError, "đang rỗng"):
            parse_markdown(" \n", "empty.md")


if __name__ == "__main__":
    unittest.main()
