# Week 1 - Markdown Parsing Library Evaluation

## Requirements

The planned parser must read UTF-8 Markdown, recognize headings and section boundaries, preserve tables and code blocks, extract relative links, and retain enough source information to cite the originating file and section. It must not alter the source text sent to the current Q&A prototype.

## Options Considered

| Option | Strengths | Limitations for this project |
| :--- | :--- | :--- |
| Python-Markdown | Mature Python package; extensions support tables and table of contents; convenient HTML rendering | Primarily renders to HTML rather than exposing a source-oriented token stream; link extraction and source traceability need additional handling |
| `markdown-it-py` | Python implementation of MarkdownIt; exposes block/inline tokens for headings, tables, links, and code; supports CommonMark and configurable extensions | Requires a small adapter to assemble tokens into this project's section/reference model |
| Hand-written regular expressions | No added dependency; quick for a fixed document format | Fragile for nested Markdown, escaped delimiters, links, and fenced code; not recommended as the long-term parser |

## Recommendation

Use `markdown-it-py` for the future structured parser. Its token stream is a better fit than rendered HTML for preserving heading levels, table boundaries, inline links, and code blocks. Configure and test table support against the repository's actual Markdown before adopting it; preserve raw source text alongside parsed tokens for exact prompt context and traceability.

Do not install or add this dependency until the Week 2 parser implementation is approved. The current prototype only reads Markdown as UTF-8 text and does not claim to parse headings, tables, or references.

## Parser Acceptance Cases

- Extract nested headings without depending on their numeric section prefixes.
- Preserve table cell text, inline code, fenced JSON, and line breaks.
- Extract relative Markdown links from References sections while ignoring links inside code fences.
- Resolve paths relative to the source file, constrain resolution to the project document roots, and report missing files.
- Retain source filename and heading context for each parsed section.
- Cover Vietnamese headings and current AUTH_01/AUTH_03 documents in parser tests.

## References

- [markdown-it-py documentation](https://markdown-it-py.readthedocs.io/)
- [CommonMark specification](https://spec.commonmark.org/)
- [ScanDocAgent architecture](scandocagent_architecture.md)
