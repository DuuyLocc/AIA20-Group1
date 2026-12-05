import re
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urlsplit


_HEADING_RE = re.compile(r"^(#{1,3})[ \t]+(.+?)\s*#*\s*$")
_LINK_RE = re.compile(r"(?<!!)\[([^\]]+)\]\(([^)]+)\)")
_TABLE_SEPARATOR_RE = re.compile(r"^:?-{3,}:?$")


@dataclass(frozen=True)
class MarkdownSection:
    level: int
    title: str
    line_number: int
    content: str


@dataclass(frozen=True)
class MarkdownTable:
    section: str | None
    headers: tuple[str, ...]
    rows: tuple[tuple[str, ...], ...]
    line_number: int


@dataclass(frozen=True)
class MarkdownReference:
    label: str
    target: str
    line_number: int


@dataclass(frozen=True)
class ParsedDocument:
    source_name: str
    content: str
    title: str | None
    sections: tuple[MarkdownSection, ...]
    tables: tuple[MarkdownTable, ...]
    references: tuple[MarkdownReference, ...]


def _is_table_line(line: str) -> bool:
    stripped = line.strip()
    return stripped.startswith("|") and stripped.endswith("|")


def _table_cells(line: str) -> tuple[str, ...]:
    cells = re.split(r"(?<!\\)\|", line.strip().strip("|"))
    return tuple(cell.strip().replace(r"\|", "|") for cell in cells)


def _is_table_separator(line: str) -> bool:
    if not _is_table_line(line):
        return False
    cells = _table_cells(line)
    return bool(cells) and all(_TABLE_SEPARATOR_RE.fullmatch(cell) for cell in cells)


def _link_target(raw_target: str) -> str:
    target = raw_target.strip()
    if target.startswith("<") and ">" in target:
        return target[1 : target.index(">")]
    return target.split(maxsplit=1)[0].strip("\"'")


def _reference_target(target: str) -> str | None:
    parsed = urlsplit(target)
    if parsed.scheme or parsed.netloc or not parsed.path.lower().endswith(".md"):
        return None
    return parsed.path


def parse_markdown(content: str, source_name: str = "document.md") -> ParsedDocument:
    if not content.strip():
        raise ValueError(f"Tài liệu '{source_name}' đang rỗng.")

    lines = content.splitlines(keepends=True)
    headings: list[tuple[int, int, str]] = []
    tables: list[MarkdownTable] = []
    references: list[MarkdownReference] = []
    active_section: str | None = None
    fence_marker: str | None = None
    index = 0

    while index < len(lines):
        line = lines[index]
        stripped = line.lstrip()

        if fence_marker:
            if stripped.startswith(fence_marker):
                fence_marker = None
            index += 1
            continue
        if stripped.startswith("```") or stripped.startswith("~~~"):
            fence_marker = stripped[:3]
            index += 1
            continue

        heading_match = _HEADING_RE.match(line.rstrip("\r\n"))
        if heading_match:
            level = len(heading_match.group(1))
            title = heading_match.group(2).strip()
            headings.append((index, level, title))
            active_section = title

        if (
            index + 1 < len(lines)
            and _is_table_line(line)
            and _is_table_separator(lines[index + 1].rstrip("\r\n"))
        ):
            headers = _table_cells(line)
            rows: list[tuple[str, ...]] = []
            table_start = index + 1
            index += 2
            while index < len(lines) and _is_table_line(lines[index].rstrip("\r\n")):
                row = _table_cells(lines[index])
                if len(row) < len(headers):
                    row += ("",) * (len(headers) - len(row))
                rows.append(row[: len(headers)])
                index += 1
            tables.append(
                MarkdownTable(
                    section=active_section,
                    headers=headers,
                    rows=tuple(rows),
                    line_number=table_start,
                )
            )
            continue

        for match in _LINK_RE.finditer(line):
            target = _link_target(match.group(2))
            if _reference_target(target):
                references.append(
                    MarkdownReference(
                        label=match.group(1).strip(),
                        target=target,
                        line_number=index + 1,
                    )
                )
        index += 1

    sections: list[MarkdownSection] = []
    for heading_index, (start, level, title) in enumerate(headings):
        end = len(lines)
        for next_start, next_level, _ in headings[heading_index + 1 :]:
            if next_level <= level:
                end = next_start
                break
        sections.append(
            MarkdownSection(
                level=level,
                title=title,
                line_number=start + 1,
                content="".join(lines[start + 1 : end]).strip(),
            )
        )

    title = next((heading for _, level, heading in headings if level == 1), None)
    return ParsedDocument(
        source_name=source_name,
        content=content,
        title=title,
        sections=tuple(sections),
        tables=tuple(tables),
        references=tuple(references),
    )


def load_markdown_sources(source_path: str | Path) -> str:
    path = Path(source_path)
    if not path.exists():
        raise FileNotFoundError(f"Không tìm thấy đường dẫn tài liệu: {source_path}")

    if path.is_file():
        if path.suffix.lower() != ".md":
            raise ValueError(f"File '{source_path}' không phải định dạng .md")
        markdown_files = [path]
    elif path.is_dir():
        markdown_files = sorted(
            file_path
            for file_path in path.rglob("*")
            if file_path.is_file() and file_path.suffix.lower() == ".md"
        )
        if not markdown_files:
            raise ValueError(f"Không tìm thấy file .md nào trong thư mục: {source_path}")
    else:
        raise ValueError(f"Đường dẫn không phải file hoặc thư mục: {source_path}")

    documents = []
    for file_path in markdown_files:
        content = file_path.read_text(encoding="utf-8")
        if not content.strip():
            raise ValueError(f"Tài liệu '{file_path}' đang rỗng.")
        documents.append(
            f"--- BẮT ĐẦU TÀI LIỆU: {file_path.name} ---\n"
            f"{content}\n"
            f"--- KẾT THÚC TÀI LIỆU: {file_path.name} ---"
        )
    return "\n\n".join(documents)
