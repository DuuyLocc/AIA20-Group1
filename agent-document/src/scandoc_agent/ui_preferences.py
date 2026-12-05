"""UI localization, theme CSS, and keyboard shortcut helpers for ScanDocAgent."""

from __future__ import annotations

import json
import re
from typing import Final

CHAT_VIEW_MODES: Final[tuple[str, ...]] = ("compact", "half", "full")

UI_TEXT: Final[dict[str, dict[str, str]]] = {
    "vi": {
        "app_title": "ScanDocAgent",
        "app_subtitle": (
            "Tải lên mô tả logic, tạo phân tích theo PM / BA / Developer / Tester "
            "và hỏi đáp đối chiếu theo từng kết quả."
        ),
        "sidebar_title": "Cấu hình Hệ thống",
        "sidebar_subtitle": "AI Provider, RAG & Thư viện",
        "show_sidebar": "Hiện Sidebar",
        "hide_sidebar": "Ẩn Sidebar",
        "provider_section": "AI Provider & RAG",
        "network_mode": "Chế độ hoạt động",
        "online_mode": "Online Mode",
        "offline_mode": "Offline Mode",
        "llm_provider": "LLM Provider",
        "model_label": "Model",
        "rag_mode": "Chế độ truy xuất RAG",
        "auto_tts_label": "Auto TTS (.wav)",
        "auto_tts_help": (
            "Tự động tổng hợp giọng nói tiếng Việt bằng mô hình VITS "
            "(facebook/mms-tts-vie)."
        ),
        "tts_play_btn": "🔊 Đọc (.wav)",
        "system_prompt_btn": "System prompt theo role",
        "library_section": "Thư viện & Vector Store",
        "repo_docs": "Repo Docs",
        "drafts_label": "Bản draft",
        "chunks_label": "ChromaDB Vector Chunks",
        "rescan_repo": "Quét lại tài liệu & Cập nhật ChromaDB",
        "reload_env": "Nạp lại .env & Kiểm tra quyền Token",
        "token_section": "Thống kê Token",
        "input_tokens": "Tokens gửi model (Input)",
        "output_tokens": "Tokens phản hồi (Output)",
        "total_tokens": "Tổng Tokens đã dùng",
        "clear_all_tabs": "Xóa tất cả tab kết quả",
        "confirm_clear_all": "Xóa toàn bộ tab kết quả và lịch sử chat hiện tại?",
        "confirm_btn": "Xác nhận",
        "cancel_btn": "Hủy",
        "terminal_title": "Terminal Log xử lý",
        "clear_terminal": "Xóa log",
        "hide_terminal": "Ẩn",
        "show_terminal": "Hiện",
        "terminal_empty": "[SCAN-DOC] Chưa có log xử lý.",
        "help_btn": "Hướng dẫn",
        "help_title": "Hướng dẫn sử dụng ScanDocAgent",
        "help_step_1": (
            "Bước 1 — Nhập tài liệu: Tải file .md/.txt hoặc chọn nhanh từ "
            "input_document/ (tối đa 3 file mỗi lượt)."
        ),
        "help_step_2": (
            "Bước 2 — Chạy phân tích: Chọn vai trò (PM, BA, Developer, Tester) "
            "rồi bấm Phân tích file. Theo dõi tiến trình và Terminal Log ở Sidebar."
        ),
        "help_step_3": (
            "Bước 3 — Đọc kết quả: Bật ⤢ Full View nếu cần xem bảng rộng hơn "
            "hoặc ẩn Sidebar."
        ),
        "help_step_4": (
            "Bước 4 — Chat & Audio: Khung Chat luôn nổi bám theo màn hình "
            "(bấm ⤢ Full View để phóng to hoặc [-] để thu gọn); bật/tắt "
            "Auto TTS (.wav) trong Sidebar."
        ),
        "help_shortcuts_title": "Phím tắt hiện tại",
        "settings_btn": "Cài đặt",
        "settings_title": "Cài đặt Giao diện & Phím tắt",
        "language_label": "Ngôn ngữ / Language",
        "lang_vi": "Tiếng Việt",
        "lang_en": "English",
        "theme_mode_label": "Chế độ màu (Theme Mode)",
        "theme_system": "Mặc định (Hệ thống)",
        "theme_light": "Sáng (Light)",
        "theme_dark": "Tối (Dark)",
        "custom_bg_label": "Màu nền tùy chỉnh",
        "custom_text_label": "Màu chữ tùy chỉnh",
        "reset_theme_btn": "Khôi phục màu mặc định",
        "shortcuts_heading": "Phím tắt",
        "shortcut_toggle_label": "Bật / tắt khung Chat",
        "shortcut_focus_label": "Focus ô nhập Chat",
        "shortcut_hint": (
            "Nhập tổ hợp phím dạng ctrl+/ hoặc / (hỗ trợ ctrl, alt, shift, meta)."
        ),
        "reset_shortcuts_btn": "Khôi phục phím tắt mặc định",
        "shortcut_conflict_error": "Hai phím tắt không được trùng nhau.",
        "shortcut_empty_error": (
            "Phím tắt không được để trống và phải có phím chính hợp lệ."
        ),
        "section_1_title": "1. Tài liệu đầu vào & Góc nhìn phân tích",
        "dd_files_label": "File Detail Design (.md / .txt)",
        "sample_picker_label": "Hoặc chọn nhanh file mẫu từ input_document/",
        "files_hint": (
            "Chỉ hỗ trợ file UTF-8 .md và .txt. Tối đa 3 file mỗi lượt phân tích."
        ),
        "conv_log_label": "Thêm conversation log Markdown làm context (tùy chọn)",
        "conv_log_hint": (
            "Log chỉ bổ sung context, không sửa DD gốc. Khi dùng log, chọn đúng một DD."
        ),
        "roles_label": "Góc nhìn cần tạo",
        "analyze_btn": "Phân tích file",
        "analyzing_btn": "Đang xử lý...",
        "process_title": "Tiến trình xử lý",
        "error_title": "Lỗi xử lý từ ứng dụng",
        "retry_btn": "Thử lại",
        "dismiss_btn": "Đóng",
        "section_2_title": "2. Kết quả và chat theo từng bản phân tích",
        "context_preview_btn": "Tài liệu repository dùng làm context",
        "full_view": "⤢ Full View",
        "exit_full_view": "⤡ Thu gọn View",
        "half_view": "◧ Half View (1/2)",
        "exit_half_view": "◧ Thoát Half View (1/2)",
        "download_md": "Tải .md",
        "empty_results_info": (
            "Kết quả phân tích và chat riêng theo từng file sẽ hiển thị tại đây."
        ),
        "filter_type_label": "Lọc Type:",
        "filter_all": "Tất cả",
        "filter_happy_path": "Happy Path",
        "filter_validation": "Validation",
        "filter_security": "Security",
        "filter_negative": "Negative",
        "collapse_chat": "[-]",
        "chat_title_prefix": "Chat đối chiếu",
        "send_btn": "Gửi",
        "clear_chat": "Xóa hội thoại này",
        "download_log": "Tải conversation log (.md)",
        "chat_placeholder": "Nhập câu hỏi đối chiếu ({shortcut} để focus)...",
        "chat_empty": "Chưa có tin nhắn nào cho vai trò này.",
        "chat_history_cap": (
            "Model dùng tối đa 12 lượt gần nhất; lịch sử hiển thị và tải xuống "
            "vẫn được giữ nguyên."
        ),
        "research_prompt": (
            "Bạn có muốn gửi câu hỏi này sang Gemini để tìm gợi ý không?"
        ),
        "research_yes": "Có, hỏi Gemini",
        "research_no": "Không",
        "scroll_top": "Lên đầu trang",
        "toggle_chat_tip": "Bật / tắt khung Chat",
    },
    "en": {
        "app_title": "ScanDocAgent",
        "app_subtitle": (
            "Upload logic specs, generate PM / BA / Developer / Tester analyses, "
            "and ask grounded follow-up questions per output."
        ),
        "sidebar_title": "System Settings",
        "sidebar_subtitle": "AI Provider, RAG & Library",
        "show_sidebar": "Show Sidebar",
        "hide_sidebar": "Hide Sidebar",
        "provider_section": "AI Provider & RAG",
        "network_mode": "Operation Mode",
        "online_mode": "Online Mode",
        "offline_mode": "Offline Mode",
        "llm_provider": "LLM Provider",
        "model_label": "Model",
        "rag_mode": "RAG Retrieval Mode",
        "auto_tts_label": "Auto TTS (.wav)",
        "auto_tts_help": (
            "Automatically synthesize Vietnamese speech using VITS "
            "(facebook/mms-tts-vie)."
        ),
        "tts_play_btn": "🔊 Read (.wav)",
        "system_prompt_btn": "System prompt by role",
        "library_section": "Library & Vector Store",
        "repo_docs": "Repo Docs",
        "drafts_label": "Drafts",
        "chunks_label": "ChromaDB Vector Chunks",
        "rescan_repo": "Rescan Repo & Update ChromaDB",
        "reload_env": "Reload .env & Verify Token",
        "token_section": "Token Usage",
        "input_tokens": "Input Tokens",
        "output_tokens": "Output Tokens",
        "total_tokens": "Total Tokens",
        "clear_all_tabs": "Clear all result tabs",
        "confirm_clear_all": (
            "Clear all analysis tabs and current chat histories?"
        ),
        "confirm_btn": "Confirm",
        "cancel_btn": "Cancel",
        "terminal_title": "Process Terminal Log",
        "clear_terminal": "Clear",
        "hide_terminal": "Hide",
        "show_terminal": "Show",
        "terminal_empty": "[SCAN-DOC] No process logs yet.",
        "help_btn": "Guide",
        "help_title": "How to Use ScanDocAgent",
        "help_step_1": (
            "Step 1 — Input Docs: Upload .md/.txt files or pick samples from "
            "input_document/ (up to 3 files per run)."
        ),
        "help_step_2": (
            "Step 2 — Run Analysis: Pick target roles (PM, BA, Developer, "
            "Tester) and click Analyze Files. Track progress and Terminal Log "
            "in the Sidebar."
        ),
        "help_step_3": (
            "Step 3 — Inspect Output: Use ⤢ Full View for wider tables or "
            "collapse the Sidebar."
        ),
        "help_step_4": (
            "Step 4 — Grounded Chat & TTS: The floating Chat pane stays sticky "
            "while scrolling (click ⤢ Full View to expand or [-] to collapse); "
            "toggle Auto TTS (.wav) in the Sidebar."
        ),
        "help_shortcuts_title": "Active Shortcuts",
        "settings_btn": "Settings",
        "settings_title": "Appearance & Shortcuts",
        "language_label": "Language / Ngôn ngữ",
        "lang_vi": "Tiếng Việt",
        "lang_en": "English",
        "theme_mode_label": "Theme Mode",
        "theme_system": "System Default",
        "theme_light": "Light",
        "theme_dark": "Dark",
        "custom_bg_label": "Custom Background",
        "custom_text_label": "Custom Text Color",
        "reset_theme_btn": "Reset to Default Colors",
        "shortcuts_heading": "Keyboard Shortcuts",
        "shortcut_toggle_label": "Toggle Chat Pane",
        "shortcut_focus_label": "Focus Chat Input",
        "shortcut_hint": (
            "Enter a shortcut combo like ctrl+/ or / (supports ctrl, alt, shift, meta)."
        ),
        "reset_shortcuts_btn": "Reset Default Shortcuts",
        "shortcut_conflict_error": "Shortcuts must not conflict with each other.",
        "shortcut_empty_error": (
            "Shortcut cannot be empty and must include a trigger key."
        ),
        "section_1_title": "1. Input Documents & Analysis Roles",
        "dd_files_label": "Detail Design Files (.md / .txt)",
        "sample_picker_label": "Or pick sample files from input_document/",
        "files_hint": (
            "Supports UTF-8 .md and .txt files only. Up to 3 files per batch."
        ),
        "conv_log_label": "Attach Markdown conversation log as context (optional)",
        "conv_log_hint": (
            "Adds context only without modifying the source DD. Select exactly "
            "1 DD when attaching a log."
        ),
        "roles_label": "Target Roles",
        "analyze_btn": "Analyze Files",
        "analyzing_btn": "Processing...",
        "process_title": "Processing Status",
        "error_title": "Application Processing Error",
        "retry_btn": "Retry",
        "dismiss_btn": "Dismiss",
        "section_2_title": "2. Analysis Results & Grounded Chat",
        "context_preview_btn": "Repository Reference Context",
        "full_view": "⤢ Full View",
        "exit_full_view": "⤡ Exit Full View",
        "half_view": "◧ Half View (1/2)",
        "exit_half_view": "◧ Exit Half View (1/2)",
        "download_md": "Download .md",
        "empty_results_info": (
            "Analysis outputs and per-role grounded chat will appear here."
        ),
        "filter_type_label": "Filter Type:",
        "filter_all": "All",
        "filter_happy_path": "Happy Path",
        "filter_validation": "Validation",
        "filter_security": "Security",
        "filter_negative": "Negative",
        "collapse_chat": "[-]",
        "chat_title_prefix": "Grounded Chat",
        "send_btn": "Send",
        "clear_chat": "Clear Chat",
        "download_log": "Export conversation log (.md)",
        "chat_placeholder": "Ask a question grounded in this analysis ({shortcut} to focus)...",
        "chat_empty": "No messages yet for this role.",
        "chat_history_cap": (
            "Model uses up to 12 recent turns; full history remains visible and "
            "downloadable."
        ),
        "research_prompt": (
            "Do you want to send this question to Gemini for general suggestions?"
        ),
        "research_yes": "Yes, ask Gemini",
        "research_no": "No",
        "scroll_top": "Back to top",
        "toggle_chat_tip": "Toggle Chat Pane",
    },
}

DEFAULT_SHORTCUTS: Final[dict[str, str]] = {
    "toggle_chat": "ctrl+/",
    "focus_chat": "/",
}

_MODIFIER_ORDER: Final[tuple[str, ...]] = ("ctrl", "alt", "shift", "meta")
_MODIFIER_ALIASES: Final[dict[str, str]] = {
    "ctrl": "ctrl",
    "control": "ctrl",
    "alt": "alt",
    "option": "alt",
    "shift": "shift",
    "meta": "meta",
    "cmd": "meta",
    "command": "meta",
    "super": "meta",
    "win": "meta",
}
_HEX_COLOR_RE: Final[re.Pattern[str]] = re.compile(r"#[0-9a-fA-F]{6}")
_TRAILING_PLUS_KEY_RE: Final[re.Pattern[str]] = re.compile(r"\+\s*\+$")

THEME_PRESETS: Final[dict[str, dict[str, str]]] = {
    "system": {
        "bg": "#0e1117",
        "sidebar": "#262730",
        "card": "#161b22",
        "text": "#fafafa",
        "muted": "#a3a8b8",
        "border": "#31333f",
        "primary": "#ff4b4b",
        "secondary_bg": "#262730",
    },
    "light": {
        "bg": "#f8fafc",
        "sidebar": "#f1f5f9",
        "card": "#ffffff",
        "text": "#0f172a",
        "muted": "#475569",
        "border": "#cbd5e1",
        "primary": "#dc2626",
        "secondary_bg": "#e2e8f0",
    },
    "dark": {
        "bg": "#0e1117",
        "sidebar": "#161b22",
        "card": "#1c212b",
        "text": "#f1f5f9",
        "muted": "#94a3b8",
        "border": "#334155",
        "primary": "#ff4b4b",
        "secondary_bg": "#262c38",
    },
}


def t(lang: str, key: str, **kwargs: object) -> str:
    """Return a localized UI string with fallback to Vietnamese then ``key``.

    Formats ``kwargs`` safely when provided without raising on partial or extra
    template arguments.
    """
    lang_code = lang.strip().lower() if isinstance(lang, str) else "vi"
    lang_table = UI_TEXT.get(lang_code) or UI_TEXT["vi"]
    template = lang_table.get(key)
    if template is None:
        template = UI_TEXT["vi"].get(key, key)

    if not kwargs:
        return template

    try:
        return template.format(**kwargs)
    except (KeyError, ValueError, IndexError):
        rendered = template
        for kw_key, kw_val in kwargs.items():
            rendered = rendered.replace(f"{{{kw_key}}}", str(kw_val))
        return rendered


def normalize_shortcut_combo(raw: str) -> str:
    """Normalize a shortcut string to ``[ctrl+][alt+][shift+][meta+]<key>``.

    Returns an empty string when ``raw`` is blank or lacks a non-modifier trigger
    key. Preserves ``/`` and strips extra whitespace.
    """
    if not isinstance(raw, str):
        return ""
    cleaned = raw.strip()
    if not cleaned:
        return ""
    if cleaned == "+":
        return "+"

    explicit_plus_key = False
    if _TRAILING_PLUS_KEY_RE.search(cleaned):
        explicit_plus_key = True
        cleaned = _TRAILING_PLUS_KEY_RE.sub("", cleaned).strip()

    modifiers_found: set[str] = set()
    keys_found: list[str] = []

    for token in cleaned.split("+"):
        part = token.strip().lower()
        if not part:
            continue
        canonical_mod = _MODIFIER_ALIASES.get(part)
        if canonical_mod is not None:
            modifiers_found.add(canonical_mod)
        else:
            keys_found.append(part)

    if explicit_plus_key:
        keys_found.append("+")

    if not keys_found:
        return ""

    trigger_key = keys_found[-1]
    ordered_mods = [mod for mod in _MODIFIER_ORDER if mod in modifiers_found]
    return "+".join([*ordered_mods, trigger_key])


def validate_shortcut_pair(
    toggle_chat: str,
    focus_chat: str,
    lang: str = "vi",
) -> tuple[bool, str | None]:
    """Validate that both shortcuts are non-empty and distinct after normalization."""
    lang_code = lang.strip().lower() if isinstance(lang, str) else "vi"
    strings = UI_TEXT.get(lang_code) or UI_TEXT["vi"]
    norm_toggle = normalize_shortcut_combo(toggle_chat)
    norm_focus = normalize_shortcut_combo(focus_chat)

    if not norm_toggle or not norm_focus:
        return False, strings["shortcut_empty_error"]
    if norm_toggle == norm_focus:
        return False, strings["shortcut_conflict_error"]
    return True, None


def format_shortcut_display(combo: str) -> str:
    """Format a normalized shortcut combo for UI display (e.g. ``ctrl+/`` -> ``Ctrl+/``)."""
    normalized = normalize_shortcut_combo(combo)
    if not normalized:
        return ""

    display_map = {
        "ctrl": "Ctrl",
        "alt": "Alt",
        "shift": "Shift",
        "meta": "Cmd",
    }
    if normalized == "+":
        return "+"

    parts = ["+"] if normalized.endswith("++") else []
    head = normalized[:-2] if normalized.endswith("++") else normalized
    tokens = [tok for tok in head.split("+") if tok] + parts

    formatted: list[str] = []
    for tok in tokens:
        if tok in display_map:
            formatted.append(display_map[tok])
        elif tok == "/":
            formatted.append("/")
        elif len(tok) == 1:
            formatted.append(tok.upper())
        else:
            formatted.append(tok.capitalize())
    return "+".join(formatted)


def is_valid_hex_color(value: str | None) -> bool:
    """Return True iff ``value`` is a strict ``#RRGGBB`` hex color string."""
    if not isinstance(value, str):
        return False
    return bool(_HEX_COLOR_RE.fullmatch(value))


def resolve_chat_view_mode(
    chat_view_mode: str = "compact",
    *,
    chat_full_view: bool = False,
) -> str:
    """Normalize floating chat view mode across ``compact``, ``half``, and ``full``."""
    normalized = str(chat_view_mode or "compact").strip().lower()
    if normalized in CHAT_VIEW_MODES:
        if normalized == "compact" and chat_full_view:
            return "full"
        return normalized
    return "full" if chat_full_view else "compact"


def _build_floating_chat_css(
    chat_mode: str,
    *,
    overlay_bg: str,
    accent_color: str,
) -> str:
    """Build CSS rules for compact, half-screen (1/2), or full-view chat overlay."""
    if chat_mode == "compact":
        return (
            f".st-key-floating-chat-panel {{\n"
            f"    position: fixed !important;\n"
            f"    bottom: 1rem !important;\n"
            f"    right: 4.75rem !important;\n"
            f"    left: auto !important;\n"
            f"    width: min(440px, calc(100vw - 6rem)) !important;\n"
            f"    max-height: calc(100vh - 2rem) !important;\n"
            f"    overflow-y: auto !important;\n"
            f"    z-index: 1000020 !important;\n"
            f"    background: {overlay_bg} !important;\n"
            f"    border: 2px solid {accent_color} !important;\n"
            f"    border-radius: 14px !important;\n"
            f"    padding: 0.75rem 1rem !important;\n"
            f"    box-shadow: 0 18px 48px rgba(0, 0, 0, 0.45) !important;\n"
            f"}}\n"
            f"@media (max-width: 640px) {{\n"
            f"    .st-key-floating-chat-panel {{\n"
            f"        left: 0.75rem !important;\n"
            f"        right: 0.75rem !important;\n"
            f"        bottom: 7.25rem !important;\n"
            f"        width: auto !important;\n"
            f"        max-height: calc(100vh - 8.5rem) !important;\n"
            f"    }}\n"
            f"}}"
        )

    is_full = chat_mode == "full"
    z_index = 1000025 if is_full else 1000022
    desktop_left = "1rem" if is_full else "auto"
    desktop_width = "auto" if is_full else "min(50vw, calc(100vw - 5.75rem))"
    mobile_top = "0.75rem" if is_full else "auto"
    mobile_height = "calc(100vh - 8rem)" if is_full else "min(50vh, calc(100vh - 8.5rem))"

    # Override both stLayoutWrapper (jm) pixelHeight and inner stVerticalBlock (km)
    return (
        f".st-key-floating-chat-panel {{\n"
        f"    position: fixed !important;\n"
        f"    top: 1rem !important;\n"
        f"    left: {desktop_left} !important;\n"
        f"    right: 4.75rem !important;\n"
        f"    bottom: 1rem !important;\n"
        f"    width: {desktop_width} !important;\n"
        f"    height: calc(100vh - 2rem) !important;\n"
        f"    max-height: none !important;\n"
        f"    box-sizing: border-box !important;\n"
        f"    display: flex !important;\n"
        f"    flex-direction: column !important;\n"
        f"    z-index: {z_index} !important;\n"
        f"    overflow-y: auto !important;\n"
        f"    overflow-x: hidden !important;\n"
        f"    background: {overlay_bg} !important;\n"
        f"    border: 2px solid {accent_color} !important;\n"
        f"    border-radius: 14px !important;\n"
        f"    padding: 1rem 1.25rem !important;\n"
        f"    box-shadow: 0 18px 48px rgba(0, 0, 0, 0.45) !important;\n"
        f"}}\n"
        f".st-key-floating-chat-panel > [data-testid=\"stLayoutWrapper\"]:has(> .st-key-floating-chat-feed) {{\n"
        f"    flex: 1 1 0% !important;\n"
        f"    height: auto !important;\n"
        f"    min-height: 200px !important;\n"
        f"    max-height: none !important;\n"
        f"    overflow: hidden !important;\n"
        f"}}\n"
        f".st-key-floating-chat-panel > [data-testid=\"stLayoutWrapper\"] > .st-key-floating-chat-feed,\n"
        f".st-key-floating-chat-feed {{\n"
        f"    flex: 1 1 0% !important;\n"
        f"    height: auto !important;\n"
        f"    min-height: 200px !important;\n"
        f"    max-height: none !important;\n"
        f"    overflow-y: auto !important;\n"
        f"}}\n"
        f"@media (max-width: 640px) {{\n"
        f"    .st-key-floating-chat-panel {{\n"
        f"        top: {mobile_top} !important;\n"
        f"        left: 0.75rem !important;\n"
        f"        right: 0.75rem !important;\n"
        f"        bottom: 7.25rem !important;\n"
        f"        width: auto !important;\n"
        f"        height: {mobile_height} !important;\n"
        f"        max-height: calc(100vh - 8.5rem) !important;\n"
        f"    }}\n"
        f"}}"
    )


def build_custom_theme_css(
    theme_mode: str = "system",
    custom_bg: str | None = None,
    custom_text: str | None = None,
    *,
    sidebar_visible: bool = True,
    chat_open: bool = True,
    chat_full_view: bool = False,
    chat_view_mode: str = "compact",
    output_full_view: bool = False,
) -> str:
    """Build a single ``<style>`` block for theme, sidebar, overlays, and quick nav."""
    mode = theme_mode if theme_mode in THEME_PRESETS else "system"
    preset = THEME_PRESETS[mode]

    safe_custom_bg = custom_bg if is_valid_hex_color(custom_bg) else None
    safe_custom_text = custom_text if is_valid_hex_color(custom_text) else None

    overlay_bg = (
        safe_custom_bg
        if safe_custom_bg is not None
        else (
            preset["card"]
            if mode in {"light", "dark"}
            else f"var(--secondary-background-color, {preset['card']})"
        )
    )
    accent_color = preset["primary"]
    fab_bg = (
        preset["card"]
        if mode in {"light", "dark"}
        else f"var(--secondary-background-color, {preset['secondary_bg']})"
    )
    fab_text = (
        safe_custom_text
        if safe_custom_text is not None
        else (
            preset["text"]
            if mode in {"light", "dark"}
            else f"var(--text-color, {preset['text']})"
        )
    )
    fab_border = (
        preset["border"]
        if mode in {"light", "dark"}
        else f"var(--border-color, {preset['border']})"
    )

    css_blocks: list[str] = [
        "html { scroll-behavior: smooth; overflow-y: auto !important; height: auto !important; }",
        "body { overflow-y: auto !important; height: auto !important; }",
        (
            ".stApp,\n"
            "[data-testid=\"stAppViewContainer\"] {\n"
            "    position: relative !important;\n"
            "    top: auto !important;\n"
            "    left: auto !important;\n"
            "    right: auto !important;\n"
            "    bottom: auto !important;\n"
            "    height: auto !important;\n"
            "    min-height: 100vh !important;\n"
            "    overflow: visible !important;\n"
            "}\n"
            "[data-testid=\"stAppViewContainer\"] > div,\n"
            "section[data-testid=\"stMain\"] {\n"
            "    position: relative !important;\n"
            "    top: auto !important;\n"
            "    bottom: auto !important;\n"
            "    height: auto !important;\n"
            "    min-height: 100vh !important;\n"
            "    overflow: visible !important;\n"
            "}"
        ),
        (
            "#scandoc-terminal-log {\n"
            "    max-height: 185px;\n"
            "    overflow-y: auto;\n"
            "    font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace;\n"
            "    font-size: 0.78rem;\n"
            "    line-height: 1.45;\n"
            "}"
        ),
    ]

    # Sidebar visibility & full-height layout rules
    if sidebar_visible:
        css_blocks.append(
            "section[data-testid=\"stSidebar\"] {\n"
            "    height: auto !important;\n"
            "    min-height: 100vh !important;\n"
            "    max-height: none !important;\n"
            "    overflow: visible !important;\n"
            "}\n"
            "section[data-testid=\"stSidebar\"] > div:first-child,\n"
            "[data-testid=\"stSidebarContent\"],\n"
            "[data-testid=\"stSidebarUserContent\"] {\n"
            "    height: auto !important;\n"
            "    max-height: none !important;\n"
            "    overflow: visible !important;\n"
            "}"
        )

    # Theme preset palette rules for explicit light/dark modes
    if mode in {"light", "dark"}:
        effective_bg = safe_custom_bg or preset["bg"]
        effective_text = safe_custom_text or preset["text"]
        css_blocks.append(
            f".stApp,\n"
            f"[data-testid=\"stAppViewContainer\"],\n"
            f"[data-testid=\"stMain\"],\n"
            f"[data-testid=\"stHeader\"] {{\n"
            f"    background-color: {effective_bg} !important;\n"
            f"    color: {effective_text} !important;\n"
            f"}}\n"
            f"section[data-testid=\"stSidebar\"],\n"
            f"section[data-testid=\"stSidebar\"] > div:first-child {{\n"
            f"    background-color: {preset['sidebar']} !important;\n"
            f"    color: {effective_text} !important;\n"
            f"    border-right: 1px solid {preset['border']} !important;\n"
            f"}}\n"
            f".stApp p,\n"
            f".stApp li,\n"
            f".stApp label,\n"
            f".stApp h1,\n"
            f".stApp h2,\n"
            f".stApp h3,\n"
            f".stApp h4,\n"
            f"[data-testid=\"stMarkdownContainer\"] {{\n"
            f"    color: {effective_text} !important;\n"
            f"}}\n"
            f"[data-testid=\"stCaptionContainer\"],\n"
            f".stCaption {{\n"
            f"    color: {preset['muted']} !important;\n"
            f"}}\n"
            f"[data-testid=\"stExpander\"],\n"
            f"[data-testid=\"stMetric\"],\n"
            f"[data-testid=\"stAlertContainer\"],\n"
            f"[data-testid=\"stAlert\"],\n"
            f"[data-testid=\"stChatMessage\"],\n"
            f"[data-testid=\"stFileUploaderDropzone\"] {{\n"
            f"    background-color: {preset['card']} !important;\n"
            f"    color: {effective_text} !important;\n"
            f"    border-color: {preset['border']} !important;\n"
            f"}}\n"
            f"[data-testid=\"stPopoverBody\"],\n"
            f"[data-testid=\"stDialog\"] [role=\"dialog\"],\n"
            f"[data-testid=\"stSelectboxVirtualDropdown\"],\n"
            f"[data-testid=\"stMultiSelectDropdown\"] {{\n"
            f"    background-color: {preset['card']} !important;\n"
            f"    color: {effective_text} !important;\n"
            f"    border-color: {preset['border']} !important;\n"
            f"}}\n"
            f"[data-testid=\"stPopoverBody\"] p,\n"
            f"[data-testid=\"stPopoverBody\"] label,\n"
            f"[data-testid=\"stPopoverBody\"] h3,\n"
            f"[data-testid=\"stDialog\"] [role=\"dialog\"] p,\n"
            f"[data-testid=\"stDialog\"] [role=\"dialog\"] h3,\n"
            f"[data-testid=\"stSelectboxVirtualDropdown\"] *,\n"
            f"[data-testid=\"stMultiSelectDropdown\"] * {{\n"
            f"    color: {effective_text} !important;\n"
            f"}}\n"
            f".stApp input,\n"
            f".stApp textarea,\n"
            f".stApp select,\n"
            f"[data-testid=\"stSelectbox\"],\n"
            f"[data-testid=\"stMultiSelect\"] {{\n"
            f"    background-color: {preset['secondary_bg']} !important;\n"
            f"    color: {effective_text} !important;\n"
            f"    border-color: {preset['border']} !important;\n"
            f"}}\n"
            f".stApp button[kind=\"secondary\"],\n"
            f".stApp button[kind=\"secondaryFormSubmit\"],\n"
            f".stApp button[kind=\"segmented_control\"],\n"
            f"[data-testid=\"stPopoverBody\"] button[kind=\"secondary\"],\n"
            f"[data-testid=\"stPopoverBody\"] button[kind=\"secondaryFormSubmit\"],\n"
            f"[data-testid=\"stPopoverBody\"] button[kind=\"segmented_control\"] {{\n"
            f"    background-color: {preset['card']} !important;\n"
            f"    color: {effective_text} !important;\n"
            f"    border-color: {preset['border']} !important;\n"
            f"}}\n"
            f".stApp button[kind=\"primary\"],\n"
            f".stApp button[kind=\"primaryFormSubmit\"],\n"
            f".stApp button[kind=\"segmented_controlActive\"],\n"
            f"[data-testid=\"stPopoverBody\"] button[kind=\"primary\"],\n"
            f"[data-testid=\"stPopoverBody\"] button[kind=\"primaryFormSubmit\"],\n"
            f"[data-testid=\"stPopoverBody\"] button[kind=\"segmented_controlActive\"] {{\n"
            f"    background-color: {preset['primary']} !important;\n"
            f"    border-color: {preset['primary']} !important;\n"
            f"    color: #ffffff !important;\n"
            f"}}\n"
            f".stApp button[kind=\"primary\"] *,\n"
            f".stApp button[kind=\"primaryFormSubmit\"] *,\n"
            f".stApp button[kind=\"segmented_controlActive\"] *,\n"
            f"[data-testid=\"stPopoverBody\"] button[kind=\"primary\"] *,\n"
            f"[data-testid=\"stPopoverBody\"] button[kind=\"primaryFormSubmit\"] *,\n"
            f"[data-testid=\"stPopoverBody\"] button[kind=\"segmented_controlActive\"] * {{\n"
            f"    color: #ffffff !important;\n"
            f"}}"
        )
    else:
        if safe_custom_bg is not None:
            css_blocks.append(
                f".stApp,\n"
                f"[data-testid=\"stAppViewContainer\"],\n"
                f"[data-testid=\"stMain\"],\n"
                f"[data-testid=\"stHeader\"],\n"
                f"section[data-testid=\"stSidebar\"],\n"
                f"section[data-testid=\"stSidebar\"] > div:first-child,\n"
                f"[data-testid=\"stPopoverBody\"],\n"
                f"[data-testid=\"stDialog\"] [role=\"dialog\"] {{\n"
                f"    background-color: {safe_custom_bg} !important;\n"
                f"}}"
            )
        if safe_custom_text is not None:
            css_blocks.append(
                f".stApp,\n"
                f".stApp p,\n"
                f".stApp li,\n"
                f".stApp label,\n"
                f".stApp h1,\n"
                f".stApp h2,\n"
                f".stApp h3,\n"
                f".stApp h4,\n"
                f"section[data-testid=\"stSidebar\"],\n"
                f"[data-testid=\"stPopoverBody\"],\n"
                f"[data-testid=\"stDialog\"] [role=\"dialog\"],\n"
                f"[data-testid=\"stMarkdownContainer\"],\n"
                f"[data-testid=\"stCaptionContainer\"] {{\n"
                f"    color: {safe_custom_text} !important;\n"
                f"}}"
            )

    # Output pane (normal flow vs full-view modal overlay above stHeader & stSidebar)
    if output_full_view:
        css_blocks.append(
            f".st-key-output-pane-box {{\n"
            f"    position: fixed !important;\n"
            f"    top: 1rem !important;\n"
            f"    left: 1rem !important;\n"
            f"    right: 4.75rem !important;\n"
            f"    bottom: 1rem !important;\n"
            f"    z-index: 1000010 !important;\n"
            f"    overflow-y: auto !important;\n"
            f"    padding: 1rem 1.25rem !important;\n"
            f"    border: 2px solid #ff4b4b !important;\n"
            f"    border-radius: 14px !important;\n"
            f"    box-shadow: 0 18px 48px rgba(0, 0, 0, 0.45) !important;\n"
            f"    background: {overlay_bg} !important;\n"
            f"}}\n"
            f"@media (max-width: 640px) {{\n"
            f"    .st-key-output-pane-box {{\n"
            f"        top: 0.75rem !important;\n"
            f"        left: 0.75rem !important;\n"
            f"        right: 0.75rem !important;\n"
            f"        bottom: 7.25rem !important;\n"
            f"    }}\n"
            f"}}"
        )
    else:
        css_blocks.append(
            ".st-key-output-pane-box {\n"
            "    position: relative;\n"
            "    z-index: auto;\n"
            "}"
        )

    # Floating sticky chat panel (always above stHeader 999990 & stSidebar 999991)
    if not chat_open:
        css_blocks.append(
            ".st-key-floating-chat-panel {\n"
            "    display: none !important;\n"
            "}"
        )
    else:
        resolved_chat_mode = resolve_chat_view_mode(
            chat_view_mode, chat_full_view=chat_full_view
        )
        css_blocks.append(
            _build_floating_chat_css(
                resolved_chat_mode,
                overlay_bg=overlay_bg,
                accent_color=accent_color,
            )
        )

    # Hidden proxy button used by keyboard shortcuts and floating chat FAB
    if safe_custom_text is not None or mode in {"light", "dark"}:
        overlay_text = safe_custom_text or preset["text"]
        css_blocks.append(
            f".st-key-output-pane-box,\n"
            f".st-key-floating-chat-panel {{\n"
            f"    color: {overlay_text} !important;\n"
            f"}}"
        )

    css_blocks.append(
        ".st-key-floating-chat-panel [data-testid=\"stHorizontalBlock\"] button {\n"
        "    padding: 0.25rem 0.45rem !important;\n"
        "    min-height: 2rem !important;\n"
        "    white-space: nowrap !important;\n"
        "}"
    )

    css_blocks.append(
        ".st-key-chat-fab-proxy-btn {\n"
        "    position: fixed !important;\n"
        "    left: -9999px !important;\n"
        "    top: -9999px !important;\n"
        "    width: 1px !important;\n"
        "    height: 1px !important;\n"
        "    opacity: 0 !important;\n"
        "    overflow: hidden !important;\n"
        "}"
    )

    # Bottom-right sticky controls stack (.scandoc-fab-chat above .scandoc-fab-top)
    css_blocks.append(
        f".scandoc-quick-nav {{\n"
        f"    position: fixed;\n"
        f"    right: 1rem;\n"
        f"    bottom: 1rem;\n"
        f"    z-index: 1000030;\n"
        f"    display: flex;\n"
        f"    flex-direction: column;\n"
        f"    gap: 0.5rem;\n"
        f"}}\n"
        f".scandoc-fab-chat,\n"
        f".scandoc-fab-top {{\n"
        f"    display: inline-flex;\n"
        f"    align-items: center;\n"
        f"    justify-content: center;\n"
        f"    width: 2.75rem;\n"
        f"    height: 2.75rem;\n"
        f"    border-radius: 9999px;\n"
        f"    background: {fab_bg};\n"
        f"    color: {fab_text};\n"
        f"    border: 1.5px solid {fab_border};\n"
        f"    box-shadow: 0 4px 16px rgba(0, 0, 0, 0.3);\n"
        f"    font-size: 1.15rem;\n"
        f"    font-weight: 700;\n"
        f"    cursor: pointer;\n"
        f"    text-decoration: none;\n"
        f"}}\n"
        f".scandoc-fab-chat {{\n"
        f"    border-color: {accent_color};\n"
        f"}}\n"
        f".scandoc-fab-chat:hover,\n"
        f".scandoc-fab-top:hover {{\n"
        f"    background: {accent_color};\n"
        f"    border-color: {accent_color};\n"
        f"    color: #ffffff;\n"
        f"}}\n"
        f"@media (max-width: 640px) {{\n"
        f"    .scandoc-quick-nav {{\n"
        f"        right: 0.75rem;\n"
        f"        bottom: 0.75rem;\n"
        f"    }}\n"
        f"}}"
    )

    body = "\n".join(css_blocks)
    return f"<style>\n{body}\n</style>"


def _json_js_string(value: str) -> str:
    """Serialize a string safely for embedding inside a ``<script>`` tag."""
    return (
        json.dumps(value)
        .replace("<", "\\u003c")
        .replace(">", "\\u003e")
        .replace("&", "\\u0026")
    )


def build_keyboard_shortcuts_js(
    toggle_shortcut: str,
    focus_shortcut: str,
) -> str:
    """Build a deduplicated ``<script>`` listener on ``window.parent.document``."""
    toggle_json = _json_js_string(normalize_shortcut_combo(toggle_shortcut))
    focus_json = _json_js_string(normalize_shortcut_combo(focus_shortcut))

    script_body = f"""(function() {{
  const toggleShortcut = {toggle_json};
  const focusShortcut = {focus_json};
  const hostWin = window.parent || window;
  const doc = (window.parent && window.parent.document) || document;

  function hideChatEnterHint() {{
    const panel = doc.querySelector(".st-key-floating-chat-panel");
    if (!panel) return;
    panel.querySelectorAll('[data-testid="InputInstructions"]').forEach(function(el) {{
      if ((el.textContent || "").includes("Press Enter to submit form")) {{
        el.style.setProperty("display", "none", "important");
      }}
    }});
  }}

  hideChatEnterHint();
  if (hostWin.__scandocHintObserver) {{
    hostWin.__scandocHintObserver.disconnect();
  }}
  hostWin.__scandocHintObserver = new hostWin.MutationObserver(hideChatEnterHint);
  hostWin.__scandocHintObserver.observe(doc.body, {{ childList: true, subtree: true }});

  if (hostWin.__scandocKeyHandler) {{
    doc.removeEventListener("keydown", hostWin.__scandocKeyHandler, true);
  }}
  if (hostWin.__scandocClickHandler) {{
    doc.removeEventListener("click", hostWin.__scandocClickHandler, true);
  }}

  function eventToCombo(e) {{
    const ignored = new Set(["Control", "Shift", "Alt", "Meta"]);
    if (!e || ignored.has(e.key)) return "";
    const parts = [];
    if (e.ctrlKey) parts.push("ctrl");
    if (e.altKey) parts.push("alt");
    if (e.shiftKey) parts.push("shift");
    if (e.metaKey) parts.push("meta");
    let key = e.key || "";
    if (e.code === "Slash" && !e.shiftKey) {{
      key = "/";
    }} else if (key === " ") {{
      key = "space";
    }} else {{
      key = key.toLowerCase();
    }}
    parts.push(key);
    return parts.join("+");
  }}

  function isEditableElement(el) {{
    if (!el) return false;
    const tag = (el.tagName || "").toUpperCase();
    if (tag === "INPUT" || tag === "TEXTAREA" || tag === "SELECT") {{
      return true;
    }}
    return Boolean(el.isContentEditable);
  }}

  function hasChatPanel() {{
    return Boolean(doc.querySelector(".st-key-floating-chat-panel"));
  }}

  function isChatOpen() {{
    const panel = doc.querySelector(".st-key-floating-chat-panel");
    if (!panel) return false;
    return hostWin.getComputedStyle(panel).display !== "none";
  }}

  function triggerChatToggle() {{
    if (!hasChatPanel()) return;
    if (isChatOpen()) {{
      const collapseBtn = doc.querySelector(".st-key-floating-chat-collapse-btn button");
      if (collapseBtn) {{
        collapseBtn.click();
        return;
      }}
    }}
    const proxyBtn = doc.querySelector(".st-key-chat-fab-proxy-btn button");
    proxyBtn?.click();
  }}

  function focusChatInputWhenReady(attemptsLeft) {{
    const inputSelector =
      '.st-key-floating-chat-panel input[type="text"], .st-key-floating-chat-panel textarea';
    if (isChatOpen()) {{
      const inputEl = doc.querySelector(inputSelector);
      if (inputEl) {{
        inputEl.focus();
        return;
      }}
    }}
    if (attemptsLeft > 0) {{
      hostWin.setTimeout(function() {{
        focusChatInputWhenReady(attemptsLeft - 1);
      }}, 60);
    }}
  }}

  const keyHandler = function(e) {{
    const combo = eventToCombo(e);
    if (!combo) return;

    if (toggleShortcut && combo === toggleShortcut) {{
      if (!hasChatPanel()) return;
      e.preventDefault();
      e.stopPropagation();
      triggerChatToggle();
      return;
    }}

    if (focusShortcut && combo === focusShortcut) {{
      if (isEditableElement(doc.activeElement) || isEditableElement(e.target)) {{
        return;
      }}
      if (!hasChatPanel()) return;
      e.preventDefault();
      e.stopPropagation();
      if (!isChatOpen()) {{
        doc.querySelector(".st-key-chat-fab-proxy-btn button")?.click();
        focusChatInputWhenReady(20);
      }} else {{
        focusChatInputWhenReady(5);
      }}
    }}
  }};

  const clickHandler = function(e) {{
    const target = e.target;
    if (!target || typeof target.closest !== "function") return;

    if (target.closest(".scandoc-fab-top")) {{
      e.preventDefault();
      if (typeof hostWin.scrollTo === "function") {{
        hostWin.scrollTo({{ top: 0, behavior: "smooth" }});
      }}
      const containers = doc.querySelectorAll(
        'section[data-testid="stMain"], [data-testid="stAppViewContainer"]'
      );
      containers.forEach(function(el) {{
        if (typeof el.scrollTo === "function") {{
          el.scrollTo({{ top: 0, behavior: "smooth" }});
        }} else {{
          el.scrollTop = 0;
        }}
      }});
      return;
    }}

    if (target.closest(".scandoc-fab-chat")) {{
      e.preventDefault();
      if (!hasChatPanel()) return;
      doc.querySelector(".st-key-chat-fab-proxy-btn button")?.click();
    }}
  }};

  hostWin.__scandocKeyHandler = keyHandler;
  hostWin.__scandocClickHandler = clickHandler;
  doc.addEventListener("keydown", keyHandler, true);
  doc.addEventListener("click", clickHandler, true);
}})();"""
    return f"<script>\n{script_body}\n</script>"
