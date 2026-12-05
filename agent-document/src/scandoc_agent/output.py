from datetime import datetime, timezone
import re

from .context_resolver import CONVERSATION_LOG_LABEL, ResolvedReference

_OUTER_MD_FENCE_START_RE = re.compile(
    r"^\s*`{3,}(?:markdown|md|text|plaintext)?\s*\r?\n",
    re.IGNORECASE,
)
_BR_TAG_RE = re.compile(r"<br\s*/?>", re.IGNORECASE)


def normalize_markdown_output(content: str) -> str:
    """Làm sạch các lỗi cú pháp Markdown phổ biến do LLM sinh ra để UI render bảng chuẩn."""
    text = (content or "").strip()
    if not text:
        return ""

    # 1. Gỡ bỏ lớp bọc ```markdown ... ``` ở ngoài cùng (kể cả khi bị cắt cụt chưa đóng ```)
    if _OUTER_MD_FENCE_START_RE.match(text):
        text = _OUTER_MD_FENCE_START_RE.sub("", text, count=1)
        if re.search(r"\r?\n\s*`{3,}\s*$", text):
            text = re.sub(r"\r?\n\s*`{3,}\s*$", "", text, count=1)
        text = text.strip()

    lines = text.splitlines()
    normalized_lines: list[str] = []
    in_code_fence = False
    skipping_md_fence = False
    fence_marker = ""

    for line in lines:
        stripped = line.lstrip()
        if in_code_fence:
            if stripped.startswith(fence_marker):
                in_code_fence = False
                fence_marker = ""
            normalized_lines.append(line)
            continue

        if skipping_md_fence and re.match(r"^`{3,}\s*$", stripped):
            skipping_md_fence = False
            continue

        # Nếu LLM lỡ chèn ```markdown ở giữa tài liệu để bọc bảng Markdown -> bỏ cả mở lẫn đóng
        if re.match(r"^`{3,}(?:markdown|md)\s*$", stripped, re.IGNORECASE):
            skipping_md_fence = True
            continue

        if stripped.startswith("```") or stripped.startswith("~~~"):
            in_code_fence = True
            fence_marker = stripped[:3]
            normalized_lines.append(line)
            continue

        # 2. Bỏ thụt lề thừa trước dòng bảng Markdown và đổi <br> thành phân tách sạch
        if stripped.startswith("|") and stripped.count("|") >= 2:
            row_line = _BR_TAG_RE.sub(" · ", stripped.rstrip())
            if not row_line.endswith("|"):
                row_line = f"{row_line} |"
            # Đảm bảo có dòng trống trước dòng đầu tiên của bảng để GFM nhận diện bảng
            if (
                normalized_lines
                and normalized_lines[-1].strip()
                and not normalized_lines[-1].lstrip().startswith("|")
            ):
                normalized_lines.append("")
            normalized_lines.append(row_line)
        else:
            normalized_lines.append(_BR_TAG_RE.sub("\n", line))

    # Đóng code fence thật (json/sql/bash...) nếu bị cắt dở ở cuối
    if in_code_fence and fence_marker:
        normalized_lines.append(fence_marker)

    return "\n".join(normalized_lines).strip()

OUTPUT_FILENAMES = {
    "pm": "pm_analysis.md",
    "ba": "ba_analysis.md",
    "developer": "dev_summary.md",
    "tester": "test_cases.md",
}
OUTPUT_TITLES = {
    "pm": "Product Manager Analysis",
    "ba": "Business Analyst Analysis",
    "developer": "Developer Summary",
    "tester": "Tester Test Cases",
}


def render_output(
    role: str,
    source_name: str,
    content: str,
    references: tuple[ResolvedReference, ...],
    missing_targets: tuple[str, ...] = (),
) -> str:
    if role not in OUTPUT_FILENAMES or role not in OUTPUT_TITLES:
        raise ValueError(f"Vai trò không được hỗ trợ: {role}")
    title = OUTPUT_TITLES[role]
    generated_at = datetime.now(timezone.utc).isoformat(timespec="seconds")
    reference_names = ", ".join(
        f"`{item.name}`"
        + (
            " (bối cảnh hội thoại)"
            if item.label == CONVERSATION_LOG_LABEL
            else ""
        )
        for item in references
    ) or "Không có"
    missing_names = ", ".join(f"`{target}`" for target in missing_targets) or "Không có"
    cleaned_content = normalize_markdown_output(content)
    return (
        f"# {title}\n\n"
        f"- **Tài liệu nguồn:** `{source_name}`\n"
        f"- **Tài liệu tham chiếu:** {reference_names}\n"
        f"- **Tham chiếu chưa resolve:** {missing_names}\n"
        f"- **Thời điểm tạo (UTC):** `{generated_at}`\n\n"
        f"{cleaned_content}\n"
    )


def render_chat_log(
    source_name: str,
    role: str,
    history: list[dict[str, str]],
) -> str:
    if role not in OUTPUT_FILENAMES or role not in OUTPUT_TITLES:
        raise ValueError(f"Vai trò không được hỗ trợ: {role}")
    title = OUTPUT_TITLES[role]
    lines = [
        f"# Chat log - {title}",
        "",
        f"- **File phân tích:** `{source_name}`",
        "",
    ]
    for message in history:
        if message.get("source_kind") == "research":
            speaker = "Gemini research suggestion (chưa xác minh)"
        elif message["role"] == "user":
            speaker = "User"
        else:
            speaker = "Assistant"
        lines.extend(
            [
                f"## {speaker}",
                "",
                message["content"],
                "",
            ]
        )
    return "\n".join(lines)
