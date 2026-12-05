"""UI logging, progress card, status banner, tester table filter, and batch validation helpers."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
import html
import re
from typing import Literal

LOG_LEVELS: set[str] = {"INFO", "DONE", "WARN", "ERROR"}

_LEVEL_COLORS: dict[str, str] = {
    "INFO": "#38bdf8",
    "DONE": "#4ade80",
    "WARN": "#fbbf24",
    "ERROR": "#f87171",
}

_PROGRESS_STATES: set[str] = {"idle", "running", "success", "error"}
_PROGRESS_STATE_STYLES: dict[str, tuple[str, str]] = {
    "idle": ("#64748b", "rgba(100, 116, 139, 0.24)"),
    "running": ("#38bdf8", "rgba(56, 189, 248, 0.22)"),
    "success": ("#22c55e", "rgba(34, 197, 94, 0.22)"),
    "error": ("#ef4444", "rgba(239, 68, 68, 0.22)"),
}

_BANNER_STYLES: dict[str, tuple[str, str, str, str]] = {
    "error": ("#ef4444", "#fca5a5", "#1f1519", "⛔"),
    "warning": ("#f59e0b", "#fcd34d", "#1f1a12", "⚠️"),
    "info": ("#38bdf8", "#7dd3fc", "#111d29", "ℹ️"),
    "success": ("#22c55e", "#86efac", "#112018", "✅"),
}

_STAGE_LABELS_VI: tuple[str, str, str, str] = (
    "Đọc & Chunk",
    "Index Vector",
    "Sinh Role Output",
    "Sẵn sàng",
)
_STAGE_LABELS_EN: tuple[str, str, str, str] = (
    "Parse & Chunk",
    "Vector Index",
    "Generate Roles",
    "Ready",
)

_TABLE_SEPARATOR_CELL_RE = re.compile(r"^:?-{3,}:?$")
_ESCAPED_PIPE_RE = re.compile(r"(?<!\\)\|")
_MD_FENCE_START_RE = re.compile(r"^\s*`{3,}(?:markdown|md)\s*$", re.IGNORECASE)


@dataclass(frozen=True)
class ProgressSnapshot:
    """Immutable view model for the batch/pipeline progress card."""

    percent: int
    status_text: str
    elapsed_text: str
    state_kind: Literal["idle", "running", "success", "error"]
    stages: tuple[tuple[str, bool], ...]


@dataclass(frozen=True)
class TesterTableData:
    """Parsed Markdown test-case table and unique test case types."""

    headers: tuple[str, ...]
    rows: tuple[dict[str, str], ...]
    types: tuple[str, ...]


@dataclass(frozen=True)
class BatchValidationResult:
    """Outcome of preflight validation before running a batch analysis."""

    ok: bool
    kind: Literal["warning", "error"] | None = None
    message: str | None = None


def _normalize_log_level(level: str) -> str:
    normalized = str(level or "").strip().upper()
    return normalized if normalized in LOG_LEVELS else "INFO"


def append_terminal_log(
    logs: list[dict[str, str]],
    level: str,
    message: str,
    *,
    max_entries: int = 80,
    now: datetime | None = None,
) -> list[dict[str, str]]:
    """Normalize a log level, prepend a HH:MM:SS timestamp, append, and trim to max_entries."""
    timestamp = (now or datetime.now()).strftime("%H:%M:%S")
    entry = {
        "ts": timestamp,
        "level": _normalize_log_level(level),
        "msg": "" if message is None else str(message),
    }
    target_logs = logs if isinstance(logs, list) else list(logs or [])
    target_logs.append(entry)
    if max_entries <= 0:
        target_logs.clear()
    elif len(target_logs) > max_entries:
        del target_logs[:-max_entries]
    return target_logs


def render_terminal_html(
    logs: list[dict[str, str]],
    empty_text: str = "[SCAN-DOC] Chưa có log xử lý.",
) -> str:
    """Render an escaped, scrollable dark-surface terminal log panel."""
    container_style = (
        "background: #0b1220; color: #e2e8f0; border: 1px solid #1e293b; "
        "border-radius: 10px; padding: 10px 12px; "
        "font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, "
        "'Liberation Mono', 'Courier New', monospace; "
        "font-size: 12px; line-height: 1.5; max-height: 185px; overflow-y: auto; "
        "box-sizing: border-box;"
    )
    if not logs:
        body = (
            f'<div style="color: #94a3b8; font-size: 12px;">'
            f"{html.escape(empty_text)}"
            "</div>"
        )
    else:
        rows_html: list[str] = []
        for entry in logs:
            raw_ts = str(entry.get("ts", "")).strip()
            level = _normalize_log_level(str(entry.get("level", "INFO")))
            color = _LEVEL_COLORS[level]
            msg = html.escape(str(entry.get("msg", "")))
            ts_html = (
                f'<span style="color: #94a3b8;">[{html.escape(raw_ts)}]</span> '
                if raw_ts
                else ""
            )
            rows_html.append(
                '<div style="padding: 2px 0; white-space: pre-wrap; '
                'word-break: break-word; font-size: 12px;">'
                f"{ts_html}"
                f'<span style="color: {color}; font-weight: 700;">[{level}]</span> '
                f'<span style="color: #e2e8f0;">{msg}</span>'
                "</div>"
            )
        body = "".join(rows_html)

    return (
        f'<div id="scandoc-terminal-log" role="log" aria-live="polite" '
        f'style="{container_style}">{body}</div>'
    )


def build_progress_snapshot(
    completed_steps: int,
    total_steps: int,
    status_text: str,
    elapsed_seconds: float = 0.0,
    state_kind: str = "running",
    lang: str = "vi",
) -> ProgressSnapshot:
    """Build a clamped ProgressSnapshot with localized 4-stage pipeline status."""
    normalized_state = state_kind.strip().casefold() if state_kind else "running"
    if normalized_state not in _PROGRESS_STATES:
        normalized_state = "running"

    if total_steps <= 0:
        percent = 0
    else:
        raw_percent = round((completed_steps / total_steps) * 100)
        percent = max(0, min(100, raw_percent))

    safe_elapsed = max(0.0, float(elapsed_seconds))
    elapsed_text = f"{safe_elapsed:.1f}s"

    stage_labels = (
        _STAGE_LABELS_VI
        if (lang or "vi").strip().casefold().startswith("vi")
        else _STAGE_LABELS_EN
    )

    if normalized_state == "idle":
        flags = (False, False, False, False)
    elif normalized_state == "success" or (
        normalized_state == "running" and percent >= 100
    ):
        flags = (True, True, True, True)
    elif normalized_state == "error":
        flags = (
            percent > 0,
            percent >= 25,
            percent >= 50,
            False,
        )
    else:  # running with 0 <= percent < 100
        flags = (
            True,
            percent >= 25,
            percent >= 50,
            False,
        )

    stages = tuple(zip(stage_labels, flags))
    return ProgressSnapshot(
        percent=percent,
        status_text=status_text,
        elapsed_text=elapsed_text,
        state_kind=normalized_state,  # type: ignore[arg-type]
        stages=stages,
    )


def render_progress_card_html(snapshot: ProgressSnapshot) -> str:
    """Render an escaped HTML progress card with dot, bar fill, and stage pills."""
    percent = max(0, min(100, int(snapshot.percent)))
    state_key = (
        snapshot.state_kind
        if snapshot.state_kind in _PROGRESS_STATE_STYLES
        else "running"
    )
    accent, soft_tint = _PROGRESS_STATE_STYLES[state_key]

    escaped_status = html.escape(snapshot.status_text)
    escaped_elapsed = html.escape(snapshot.elapsed_text)
    escaped_state = html.escape(state_key)

    pills: list[str] = []
    for stage_label, done in snapshot.stages:
        escaped_label = html.escape(stage_label)
        if done:
            pill_style = (
                "display: inline-flex; align-items: center; gap: 4px; "
                "font-size: 12px; font-weight: 600; padding: 3px 10px; "
                f"border-radius: 999px; background: {soft_tint}; color: #f8fafc; "
                f"border: 1px solid {accent};"
            )
            marker = "✓"
        else:
            pill_style = (
                "display: inline-flex; align-items: center; gap: 4px; "
                "font-size: 12px; font-weight: 500; padding: 3px 10px; "
                "border-radius: 999px; background: #1e293b; color: #94a3b8; "
                "border: 1px solid #334155;"
            )
            marker = "○"
        pills.append(f'<span style="{pill_style}">{marker} {escaped_label}</span>')

    card_style = (
        "background: #0f172a; color: #f1f5f9; border: 1px solid #1e293b; "
        "border-radius: 12px; padding: 12px 14px; "
        "font-family: system-ui, -apple-system, sans-serif; "
        "font-size: 13px; box-sizing: border-box;"
    )
    return (
        f'<div class="scandoc-progress-card" data-state="{escaped_state}" '
        f'style="{card_style}">'
        '<div style="display: flex; justify-content: space-between; '
        'align-items: center; gap: 12px;">'
        '<div style="display: flex; align-items: center; gap: 8px; min-width: 0;">'
        f'<span style="width: 10px; height: 10px; border-radius: 50%; '
        f'background: {accent}; display: inline-block; flex-shrink: 0;"></span>'
        f'<span style="font-weight: 600; font-size: 13px; color: #f8fafc;">'
        f"{escaped_status}</span>"
        "</div>"
        '<span style="font-size: 12px; color: #cbd5e1; white-space: nowrap;">'
        f"{percent}% · {escaped_elapsed}</span>"
        "</div>"
        '<div style="width: 100%; height: 8px; border-radius: 999px; '
        'background: #1e293b; overflow: hidden; margin: 10px 0;">'
        f'<div style="width: {percent}%; height: 100%; border-radius: 999px; '
        f'background: {accent}; transition: width 0.25s ease;"></div>'
        "</div>"
        f'<div style="display: flex; flex-wrap: wrap; gap: 6px;">{"".join(pills)}</div>'
        "</div>"
    )


def render_status_banner_html(
    title: str,
    message: str,
    *,
    kind: str = "error",
    source_hint: str | None = None,
) -> str:
    """Render an escaped HTML status callout for workspace, sidebar, or chat alerts."""
    normalized_kind = (kind or "error").strip().casefold()
    if normalized_kind == "warn":
        normalized_kind = "warning"
    if normalized_kind not in _BANNER_STYLES:
        normalized_kind = "info"

    accent, title_color, bg_color, icon = _BANNER_STYLES[normalized_kind]
    safe_title = html.escape(title)
    safe_message = html.escape(message)
    safe_kind = html.escape(normalized_kind)

    hint_html = ""
    if source_hint and source_hint.strip():
        hint_html = (
            '<div style="margin-top: 6px; font-size: 12px; color: #cbd5e1; '
            "font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, "
            'monospace; word-break: break-word;">'
            f"{html.escape(source_hint.strip())}"
            "</div>"
        )

    banner_style = (
        f"background: {bg_color}; color: #f1f5f9; border: 1px solid #334155; "
        f"border-left: 4px solid {accent}; border-radius: 10px; padding: 10px 14px; "
        "font-family: system-ui, -apple-system, sans-serif; "
        "font-size: 13px; line-height: 1.45; box-sizing: border-box;"
    )
    return (
        f'<div class="scandoc-status-banner" role="alert" data-kind="{safe_kind}" '
        f'style="{banner_style}">'
        f'<div style="font-weight: 700; font-size: 14px; color: {title_color}; '
        'margin-bottom: 4px;">'
        f"{icon} {safe_title}"
        "</div>"
        f'<div style="font-size: 13px; color: #f1f5f9; white-space: pre-wrap; '
        'word-break: break-word;">'
        f"{safe_message}"
        "</div>"
        f"{hint_html}"
        "</div>"
    )


def _is_pipe_row(line: str) -> bool:
    stripped = line.strip()
    return stripped.startswith("|") and "|" in stripped[1:]


def _split_pipe_cells(line: str) -> list[str]:
    stripped = line.strip()
    if stripped.startswith("|"):
        stripped = stripped[1:]
    if stripped.endswith("|") and not stripped.endswith(r"\|"):
        stripped = stripped[:-1]
    return _ESCAPED_PIPE_RE.split(stripped)


def _clean_table_cell(raw_cell: str) -> str:
    cell = raw_cell.strip().replace(r"\|", "|")
    if len(cell) >= 2 and cell.startswith("`") and cell.endswith("`"):
        inner = cell.strip("`").strip()
        if "`" not in inner:
            return inner
    return cell


def _is_separator_row(line: str) -> bool:
    if not _is_pipe_row(line):
        return False
    cells = [cell.strip() for cell in _split_pipe_cells(line)]
    return bool(cells) and all(
        _TABLE_SEPARATOR_CELL_RE.fullmatch(cell) for cell in cells
    )


def parse_tester_table(markdown_text: str) -> TesterTableData | None:
    """Extract the first valid Markdown pipe table and unique Type column values."""
    if not markdown_text or not markdown_text.strip():
        return None

    lines = markdown_text.splitlines()
    in_opaque_fence = False
    skipping_md_fence = False
    fence_marker = ""
    index = 0

    while index < len(lines):
        line = lines[index]
        stripped = line.lstrip()

        if in_opaque_fence:
            if stripped.startswith(fence_marker):
                in_opaque_fence = False
                fence_marker = ""
            index += 1
            continue

        if skipping_md_fence and re.match(r"^`{3,}\s*$", stripped):
            skipping_md_fence = False
            index += 1
            continue

        if _MD_FENCE_START_RE.match(stripped):
            skipping_md_fence = True
            index += 1
            continue

        if stripped.startswith("```") or stripped.startswith("~~~"):
            in_opaque_fence = True
            fence_marker = stripped[:3]
            index += 1
            continue

        if (
            index + 1 < len(lines)
            and _is_pipe_row(line)
            and _is_separator_row(lines[index + 1])
        ):
            raw_headers = [_clean_table_cell(c) for c in _split_pipe_cells(line)]
            raw_sep = _split_pipe_cells(lines[index + 1])
            if len(raw_headers) != len(raw_sep) or not raw_headers:
                index += 1
                continue

            headers = tuple(raw_headers)
            rows: list[dict[str, str]] = []
            index += 2
            while index < len(lines) and _is_pipe_row(lines[index]):
                cells = [_clean_table_cell(c) for c in _split_pipe_cells(lines[index])]
                if len(cells) < len(headers):
                    cells.extend([""] * (len(headers) - len(cells)))
                row_dict = {
                    header: value
                    for header, value in zip(headers, cells[: len(headers)])
                }
                rows.append(row_dict)
                index += 1

            type_header = next(
                (h for h in headers if h.strip().casefold() == "type"),
                None,
            )
            unique_types: list[str] = []
            seen_types: set[str] = set()
            if type_header is not None:
                for row in rows:
                    type_value = row.get(type_header, "").strip()
                    if not type_value:
                        continue
                    key = type_value.casefold()
                    if key not in seen_types:
                        seen_types.add(key)
                        unique_types.append(type_value)

            return TesterTableData(
                headers=headers,
                rows=tuple(rows),
                types=tuple(unique_types),
            )

        index += 1

    return None


def filter_tester_rows(
    table: TesterTableData,
    type_filter: str = "ALL",
) -> tuple[dict[str, str], ...]:
    """Filter parsed tester rows by exact case-insensitive Type match or 'ALL'."""
    normalized_filter = (type_filter or "").strip()
    if not normalized_filter or normalized_filter.casefold() == "all":
        return table.rows

    type_header = next(
        (h for h in table.headers if h.strip().casefold() == "type"),
        None,
    )
    if type_header is None:
        return ()

    target = normalized_filter.casefold()
    return tuple(
        row
        for row in table.rows
        if row.get(type_header, "").strip().casefold() == target
    )


def validate_batch_preflight(
    *,
    file_count: int,
    selected_roles: list[str] | tuple[str, ...],
    has_conversation_log: bool,
    max_files_allowed: int | None,
    provider_ready: bool,
    provider_error: str | None = None,
    model_supported: bool = True,
    unsupported_model_message: str | None = None,
) -> BatchValidationResult:
    """Validate batch analysis inputs in the exact preflight order used by app.py."""
    if file_count <= 0:
        return BatchValidationResult(
            ok=False,
            kind="warning",
            message="Hãy tải lên hoặc chọn ít nhất một file .md / .txt.",
        )
    if not selected_roles or max_files_allowed is None:
        return BatchValidationResult(
            ok=False,
            kind="warning",
            message="Hãy chọn ít nhất một role.",
        )
    if has_conversation_log and file_count != 1:
        return BatchValidationResult(
            ok=False,
            kind="error",
            message=(
                "Khi dùng conversation log làm context, hãy chọn đúng một file DD "
                "cho mỗi lượt phân tích."
            ),
        )
    if not provider_ready:
        return BatchValidationResult(
            ok=False,
            kind="error",
            message=provider_error or "Provider hiện tại chưa sẵn sàng.",
        )
    if not model_supported:
        return BatchValidationResult(
            ok=False,
            kind="error",
            message=(
                unsupported_model_message
                or "Model hiện tại không được Token hỗ trợ."
            ),
        )
    if file_count > max_files_allowed:
        return BatchValidationResult(
            ok=False,
            kind="error",
            message=(
                f"Mỗi lượt tối đa {max_files_allowed} file để giữ số request "
                "trong giới hạn model."
            ),
        )
    return BatchValidationResult(ok=True, kind=None, message=None)
