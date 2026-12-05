"""Structure-aware Markdown chunking shared by lexical and vector retrieval."""

from __future__ import annotations

import re
from collections.abc import Iterable

_TABLE_SEPARATOR_RE = re.compile(r"^:?-{3,}:?$")
_SENTENCE_BOUNDARY_RE = re.compile(r"(?<=[.!?。！？])\s+")
_ENCODER = None


def _token_count(text: str) -> int:
    global _ENCODER
    try:
        import tiktoken

        if _ENCODER is None:
            _ENCODER = tiktoken.get_encoding("cl100k_base")
        return len(_ENCODER.encode(text))
    except ImportError:
        return max(1, (len(text) + 3) // 4) if text else 0


def _is_table_separator(line: str) -> bool:
    if not (line.startswith("|") and line.endswith("|")):
        return False
    cells = line.strip().strip("|").split("|")
    return bool(cells) and all(
        _TABLE_SEPARATOR_RE.fullmatch(cell.strip()) for cell in cells
    )


def _split_oversized_prose(text: str, max_tokens: int) -> list[str]:
    sentences = [part.strip() for part in _SENTENCE_BOUNDARY_RE.split(text) if part.strip()]
    if not sentences:
        sentences = [text.strip()]

    pieces: list[str] = []
    current = ""
    for sentence in sentences:
        if _token_count(sentence) > max_tokens:
            if current:
                pieces.append(current)
                current = ""
            words = sentence.split()
            word_piece = ""
            for word in words:
                candidate = f"{word_piece} {word}".strip()
                if word_piece and _token_count(candidate) > max_tokens:
                    pieces.append(word_piece)
                    word_piece = word
                else:
                    word_piece = candidate
            if word_piece:
                pieces.append(word_piece)
            continue

        candidate = f"{current} {sentence}".strip()
        if current and _token_count(candidate) > max_tokens:
            pieces.append(current)
            current = sentence
        else:
            current = candidate
    if current:
        pieces.append(current)
    return pieces


def _table_chunks(lines: list[str], max_tokens: int) -> list[str]:
    header = lines[:2]
    rows = lines[2:]
    chunks: list[str] = []
    current_rows: list[str] = []

    for row in rows:
        candidate = "\n".join((*header, *current_rows, row))
        if _token_count("\n".join((*header, row))) > max_tokens:
            cells = [cell.strip() for cell in row.strip().strip("|").split("|")]
            header_tokens = _token_count("\n".join(header))
            cell_budget = max(
                1,
                (max_tokens - header_tokens - 2) // max(1, len(cells)),
            )
            cell_pieces = [
                _split_oversized_prose(cell, cell_budget) for cell in cells
            ]
            piece_count = max(map(len, cell_pieces), default=1)
            row_pieces = [
                "| " + " | ".join(
                    pieces[piece_index] if piece_index < len(pieces) else ""
                    for pieces in cell_pieces
                ) + " |"
                for piece_index in range(piece_count)
            ]
        else:
            row_pieces = [row]

        for row_piece in row_pieces:
            candidate = "\n".join((*header, *current_rows, row_piece))
            if current_rows and _token_count(candidate) > max_tokens:
                chunks.append("\n".join((*header, *current_rows)))
                current_rows = []
            current_rows.append(row_piece)

    if current_rows:
        chunks.append("\n".join((*header, *current_rows)))
    if not rows:
        chunks.append("\n".join(header))
    return chunks


def _blocks(markdown: str, max_tokens: int) -> list[tuple[str, bool]]:
    lines = markdown.splitlines()
    blocks: list[tuple[str, bool]] = []
    index = 0

    while index < len(lines):
        if not lines[index].strip():
            index += 1
            continue

        if (
            index + 1 < len(lines)
            and lines[index].startswith("|")
            and _is_table_separator(lines[index + 1])
        ):
            table_lines = [lines[index], lines[index + 1]]
            index += 2
            while index < len(lines) and lines[index].startswith("|"):
                table_lines.append(lines[index])
                index += 1
            blocks.extend(
                (table, True) for table in _table_chunks(table_lines, max_tokens)
            )
            continue

        paragraph_lines = [lines[index]]
        index += 1
        while index < len(lines) and lines[index].strip():
            paragraph_lines.append(lines[index])
            index += 1
        paragraph = "\n".join(paragraph_lines).strip()
        if _token_count(paragraph) <= max_tokens:
            blocks.append((paragraph, False))
        else:
            blocks.extend(
                (piece, False)
                for piece in _split_oversized_prose(paragraph, max_tokens)
            )
    return blocks


def _overlap_tail(text: str, overlap_tokens: int) -> str:
    if overlap_tokens <= 0:
        return ""
    words = text.split()
    tail: list[str] = []
    for word in reversed(words):
        candidate = " ".join((word, *tail))
        if tail and _token_count(candidate) > overlap_tokens:
            break
        tail.insert(0, word)
    return " ".join(tail)


def _bounded_overlap(text: str, next_block: str, max_tokens: int) -> str:
    words = text.split()
    while words:
        overlap = " ".join(words)
        if _token_count(f"{overlap}\n\n{next_block}") <= max_tokens:
            return overlap
        words.pop(0)
    return ""


def split_markdown_chunks(
    markdown: str,
    *,
    max_tokens: int = 450,
    overlap_tokens: int = 60,
) -> list[str]:
    """Split Markdown without truncating sections; table chunks repeat their headers."""
    if max_tokens < 1:
        raise ValueError("max_tokens phải lớn hơn 0.")
    if overlap_tokens < 0:
        raise ValueError("overlap_tokens không được âm.")

    blocks = _blocks(markdown, max_tokens)
    chunks: list[str] = []
    current_parts: list[str] = []
    current_is_table: list[bool] = []

    for block, is_table in blocks:
        current = "\n\n".join(current_parts)
        candidate = "\n\n".join((*current_parts, block))
        if current_parts and _token_count(candidate) > max_tokens:
            chunks.append(current)
            overlap = (
                ""
                if current_is_table[-1]
                else _overlap_tail(current, overlap_tokens)
            )
            if overlap:
                overlap = _bounded_overlap(overlap, block, max_tokens)
            current_parts = [overlap, block] if overlap else [block]
            current_is_table = ([False, is_table] if overlap else [is_table])
        else:
            current_parts.append(block)
            current_is_table.append(is_table)

    if current_parts:
        chunks.append("\n\n".join(current_parts))
    return chunks


def section_paths(sections: Iterable[object]) -> list[str]:
    """Return each Markdown section's ancestor path, retaining the current title."""
    stack: list[tuple[int, str]] = []
    paths: list[str] = []
    for section in sections:
        level = int(getattr(section, "level"))
        title = str(getattr(section, "title"))
        while stack and stack[-1][0] >= level:
            stack.pop()
        stack.append((level, title))
        paths.append(" > ".join(item[1] for item in stack))
    return paths
