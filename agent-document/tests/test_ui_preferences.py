"""Unit tests for UI localization, theming, layout CSS, and shortcut helpers."""

from __future__ import annotations

import os
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from scandoc_agent.ui_preferences import (
    DEFAULT_SHORTCUTS,
    THEME_PRESETS,
    UI_TEXT,
    build_custom_theme_css,
    build_keyboard_shortcuts_js,
    format_shortcut_display,
    is_valid_hex_color,
    normalize_shortcut_combo,
    resolve_chat_view_mode,
    t,
    validate_shortcut_pair,
)


def _extract_css_block(css_html: str, selector_prefix: str) -> str:
    """Return the first CSS rule body matching ``selector_prefix``."""
    pattern = re.compile(
        re.escape(selector_prefix) + r"\s*\{([^}]*)\}",
        re.DOTALL,
    )
    match = pattern.search(css_html)
    return match.group(1) if match else ""


def _extract_z_index(rule_body: str) -> int | None:
    """Parse integer ``z-index`` from a CSS declaration block."""
    match = re.search(r"z-index\s*:\s*(\d+)", rule_body)
    return int(match.group(1)) if match else None


class UiTextAndTranslationTests(unittest.TestCase):
    def test_ui_text_has_vi_and_en_with_exact_key_parity(self):
        self.assertIn("vi", UI_TEXT)
        self.assertIn("en", UI_TEXT)
        self.assertEqual(set(UI_TEXT["vi"].keys()), set(UI_TEXT["en"].keys()))

        required_keys = {
            "sidebar_title",
            "sidebar_subtitle",
            "provider_section",
            "rag_mode",
            "auto_tts_label",
            "show_sidebar",
            "hide_sidebar",
            "help_btn",
            "help_title",
            "settings_btn",
            "settings_title",
            "terminal_title",
            "clear_terminal",
            "hide_terminal",
            "show_terminal",
            "full_view",
            "exit_full_view",
            "collapse_chat",
            "chat_title_prefix",
            "send_btn",
            "clear_chat",
            "download_log",
            "scroll_top",
            "toggle_chat_tip",
            "process_title",
            "error_title",
            "retry_btn",
            "dismiss_btn",
            "shortcut_hint",
            "language_label",
            "theme_mode_label",
            "custom_bg_label",
            "custom_text_label",
            "filter_type_label",
        }
        self.assertTrue(required_keys.issubset(set(UI_TEXT["vi"].keys())))
        self.assertEqual(UI_TEXT["vi"]["auto_tts_label"], "Auto TTS (.wav)")
        self.assertEqual(UI_TEXT["en"]["auto_tts_label"], "Auto TTS (.wav)")
        self.assertEqual(UI_TEXT["vi"]["collapse_chat"], "[-]")
        self.assertEqual(UI_TEXT["en"]["collapse_chat"], "[-]")

    def test_ui_text_contains_no_empty_or_prototype_labels(self):
        forbidden_substrings = ("ui mới", "phác thảo", "wireframe", "v2")
        for lang, table in UI_TEXT.items():
            for key, value in table.items():
                self.assertIsInstance(value, str, f"{lang}.{key} must be str")
                self.assertTrue(value.strip(), f"{lang}.{key} must not be empty")
                lowered = value.casefold()
                for forbidden in forbidden_substrings:
                    self.assertNotIn(
                        forbidden,
                        lowered,
                        f"Prototype label {forbidden!r} found in {lang}.{key}",
                    )

    def test_t_helper_fallback_and_safe_formatting(self):
        self.assertEqual(t("vi", "show_sidebar"), UI_TEXT["vi"]["show_sidebar"])
        self.assertEqual(t("en", "show_sidebar"), UI_TEXT["en"]["show_sidebar"])
        self.assertEqual(t("EN", "hide_sidebar"), UI_TEXT["en"]["hide_sidebar"])
        self.assertEqual(t("fr", "show_sidebar"), UI_TEXT["vi"]["show_sidebar"])
        self.assertEqual(t("en", "non_existent_key"), "non_existent_key")

        formatted = t("en", "chat_placeholder", shortcut="/")
        self.assertIn("/", formatted)
        self.assertNotIn("{shortcut}", formatted)

        # Missing or extra kwargs must not raise KeyError/ValueError
        self.assertIn("{shortcut}", t("vi", "chat_placeholder"))
        self.assertEqual(t("en", "send_btn", unused="ignored"), UI_TEXT["en"]["send_btn"])

        with patch.dict(UI_TEXT["en"], {}, clear=False):
            # Missing key in en falls back to vi when key exists in vi
            en_copy = dict(UI_TEXT["en"])
            en_copy.pop("show_sidebar", None)
            with patch.dict(UI_TEXT, {"vi": UI_TEXT["vi"], "en": en_copy}):
                self.assertEqual(
                    t("en", "show_sidebar"),
                    UI_TEXT["vi"]["show_sidebar"],
                )


class ShortcutHelperTests(unittest.TestCase):
    def test_default_shortcuts_constant(self):
        self.assertEqual(
            DEFAULT_SHORTCUTS,
            {"toggle_chat": "ctrl+/", "focus_chat": "/"},
        )

    def test_normalize_shortcut_combo(self):
        self.assertEqual(normalize_shortcut_combo("ctrl+/"), "ctrl+/")
        self.assertEqual(normalize_shortcut_combo("  Ctrl + /  "), "ctrl+/")
        self.assertEqual(normalize_shortcut_combo("/"), "/")
        self.assertEqual(normalize_shortcut_combo("  /  "), "/")
        self.assertEqual(
            normalize_shortcut_combo("Shift + Meta + Alt + Ctrl + k"),
            "ctrl+alt+shift+meta+k",
        )
        self.assertEqual(
            normalize_shortcut_combo("Control + Cmd + ctrl + M"),
            "ctrl+meta+m",
        )
        self.assertEqual(normalize_shortcut_combo("ctrl++"), "ctrl++")
        self.assertEqual(normalize_shortcut_combo("+"), "+")
        self.assertEqual(normalize_shortcut_combo(""), "")
        self.assertEqual(normalize_shortcut_combo("   "), "")
        self.assertEqual(normalize_shortcut_combo("ctrl+shift"), "")
        self.assertEqual(normalize_shortcut_combo("ctrl+"), "")

    def test_validate_shortcut_pair(self):
        self.assertEqual(validate_shortcut_pair("ctrl+/", "/"), (True, None))
        self.assertEqual(
            validate_shortcut_pair("Shift+Ctrl+K", "alt+/"),
            (True, None),
        )

        ok, err = validate_shortcut_pair("Ctrl + /", "ctrl+/")
        self.assertFalse(ok)
        self.assertIsNotNone(err)

        ok_order, err_order = validate_shortcut_pair("shift+ctrl+k", "Ctrl+Shift+K")
        self.assertFalse(ok_order)
        self.assertIsNotNone(err_order)

        ok_empty, err_empty = validate_shortcut_pair("", "/")
        self.assertFalse(ok_empty)
        self.assertIsNotNone(err_empty)

        ok_mod_only, err_mod_only = validate_shortcut_pair("ctrl+/", "ctrl+alt")
        self.assertFalse(ok_mod_only)
        self.assertIsNotNone(err_mod_only)

    def test_format_shortcut_display(self):
        self.assertEqual(format_shortcut_display("ctrl+/"), "Ctrl+/")
        self.assertEqual(format_shortcut_display("/"), "/")
        self.assertEqual(
            format_shortcut_display("shift+ctrl+k"),
            "Ctrl+Shift+K",
        )
        self.assertEqual(format_shortcut_display("meta+alt+space"), "Alt+Cmd+Space")
        self.assertEqual(format_shortcut_display(""), "")


class ThemeAndCssTests(unittest.TestCase):
    def test_theme_presets_structure_and_valid_hex_colors(self):
        expected_keys = {
            "bg",
            "sidebar",
            "card",
            "text",
            "muted",
            "border",
            "primary",
            "secondary_bg",
        }
        self.assertEqual(set(THEME_PRESETS.keys()), {"system", "light", "dark"})
        for mode, palette in THEME_PRESETS.items():
            self.assertEqual(set(palette.keys()), expected_keys, mode)
            for color_key, color_val in palette.items():
                self.assertTrue(
                    is_valid_hex_color(color_val),
                    f"{mode}.{color_key}={color_val!r} must be #RRGGBB",
                )

    def test_is_valid_hex_color_accepts_strict_rrggbb_and_rejects_xss(self):
        self.assertTrue(is_valid_hex_color("#000000"))
        self.assertTrue(is_valid_hex_color("#FFFFFF"))
        self.assertTrue(is_valid_hex_color("#0f172a"))
        self.assertTrue(is_valid_hex_color("#ff4b4b"))

        invalid_inputs = [
            None,
            "",
            "   ",
            "#fff",
            "#ffffffff",
            "0f172a",
            "#12345g",
            " #0f172a ",
            "#123456\n",
            "#123456; background: url(javascript:alert(1))",
            "#123456 } body { display: none; }",
            "</style><script>alert(1)</script>",
            "red",
        ]
        for bad in invalid_inputs:
            self.assertFalse(is_valid_hex_color(bad), f"Expected False for {bad!r}")

    def test_css_z_index_hierarchy_and_solid_backgrounds(self):
        css = build_custom_theme_css(
            "dark",
            sidebar_visible=True,
            chat_open=True,
            chat_full_view=False,
            output_full_view=True,
        )
        self.assertTrue(css.startswith("<style>"))
        self.assertTrue(css.endswith("</style>"))

        output_rule = _extract_css_block(css, ".st-key-output-pane-box")
        chat_rule = _extract_css_block(css, ".st-key-floating-chat-panel")
        nav_rule = _extract_css_block(css, ".scandoc-quick-nav")

        output_z = _extract_z_index(output_rule)
        chat_z = _extract_z_index(chat_rule)
        nav_z = _extract_z_index(nav_rule)

        self.assertEqual(output_z, 1000010)
        self.assertEqual(chat_z, 1000020)
        self.assertEqual(nav_z, 1000030)
        self.assertGreater(chat_z, output_z)
        self.assertGreater(nav_z, chat_z)
        self.assertGreater(output_z, 999991)
        self.assertLess(nav_z, 1000059)

        self.assertIn("position: fixed !important", output_rule)
        self.assertIn("border: 2px solid #ff4b4b !important", output_rule)
        self.assertIn(f"background: {THEME_PRESETS['dark']['card']} !important", output_rule)

        self.assertIn("position: fixed !important", chat_rule)
        self.assertIn(f"background: {THEME_PRESETS['dark']['card']} !important", chat_rule)
        self.assertIn("flex-direction: column;", nav_rule)
        self.assertIn(".scandoc-fab-chat", css)
        self.assertIn(".scandoc-fab-top", css)

    def test_css_chat_full_view_and_closed_chat_states(self):
        self.assertEqual(resolve_chat_view_mode("compact", chat_full_view=False), "compact")
        self.assertEqual(resolve_chat_view_mode("compact", chat_full_view=True), "full")
        self.assertEqual(resolve_chat_view_mode("half", chat_full_view=False), "half")
        self.assertEqual(resolve_chat_view_mode("HALF"), "half")
        self.assertEqual(resolve_chat_view_mode("unknown", chat_full_view=False), "compact")

        full_chat_css = build_custom_theme_css(
            "light",
            chat_open=True,
            chat_full_view=True,
            output_full_view=False,
        )
        chat_full_rule = _extract_css_block(full_chat_css, ".st-key-floating-chat-panel")
        output_normal_rule = _extract_css_block(full_chat_css, ".st-key-output-pane-box")

        self.assertEqual(_extract_z_index(chat_full_rule), 1000025)
        self.assertIn(".st-key-floating-chat-feed", full_chat_css)
        self.assertIn('[data-testid="stLayoutWrapper"]:has(> .st-key-floating-chat-feed)', full_chat_css)
        self.assertIn("display: flex !important", chat_full_rule)
        self.assertIn("flex-direction: column !important", chat_full_rule)
        self.assertIn("height: calc(100vh - 2rem) !important", chat_full_rule)
        self.assertIn("top: 1rem !important", chat_full_rule)
        self.assertIn("left: 1rem !important", chat_full_rule)
        self.assertIn("right: 4.75rem !important", chat_full_rule)
        self.assertIn("bottom: 1rem !important", chat_full_rule)
        self.assertIn("max-height: none !important", chat_full_rule)
        self.assertIn("overflow-y: auto !important", chat_full_rule)
        self.assertNotIn("position: fixed", output_normal_rule)

        half_chat_css = build_custom_theme_css(
            "dark",
            chat_open=True,
            chat_view_mode="half",
            output_full_view=False,
        )
        chat_half_rule = _extract_css_block(half_chat_css, ".st-key-floating-chat-panel")
        self.assertEqual(_extract_z_index(chat_half_rule), 1000022)
        self.assertIn("width: min(50vw, calc(100vw - 5.75rem)) !important", chat_half_rule)
        self.assertIn("left: auto !important", chat_half_rule)
        self.assertIn("right: 4.75rem !important", chat_half_rule)
        self.assertIn("height: calc(100vh - 2rem) !important", chat_half_rule)
        self.assertIn('[data-testid="stLayoutWrapper"]:has(> .st-key-floating-chat-feed)', half_chat_css)
        self.assertIn("min(50vh, calc(100vh - 8.5rem))", half_chat_css)

        closed_chat_css = build_custom_theme_css(
            "system",
            chat_open=False,
            chat_full_view=True,
        )
        closed_chat_rule = _extract_css_block(closed_chat_css, ".st-key-floating-chat-panel")
        self.assertIn("display: none !important", closed_chat_rule)

    def test_css_sidebar_visibility_and_no_100dvh_trap(self):
        for mode in ("system", "light", "dark"):
            for sidebar_visible in (True, False):
                for chat_open in (True, False):
                    css = build_custom_theme_css(
                        mode,
                        sidebar_visible=sidebar_visible,
                        chat_open=chat_open,
                        chat_full_view=chat_open,
                        output_full_view=True,
                    )
                    self.assertNotIn("max-height: 100dvh", css)
                    self.assertNotIn("100dvh", css)

        visible_css = build_custom_theme_css("system", sidebar_visible=True)
        self.assertIn('[data-testid="stAppViewContainer"]', visible_css)
        self.assertIn('section[data-testid="stMain"]', visible_css)
        self.assertIn('section[data-testid="stSidebar"]', visible_css)
        self.assertIn('section[data-testid="stSidebar"] > div:first-child', visible_css)
        self.assertIn('[data-testid="stSidebarUserContent"]', visible_css)
        self.assertIn("max-height: none !important", visible_css)
        self.assertIn("overflow: visible !important", visible_css)
        self.assertIn("#scandoc-terminal-log", visible_css)
        self.assertIn("max-height: 185px;", visible_css)
        self.assertIn("overflow-y: auto;", visible_css)

        hidden_css = build_custom_theme_css("system", sidebar_visible=False)
        self.assertNotIn('[data-testid="stExpandSidebarButton"]', hidden_css)
        self.assertNotIn("section[data-testid=\"stSidebar\"]", hidden_css)

        light_css = build_custom_theme_css("light")
        self.assertIn('[data-testid="stSelectboxVirtualDropdown"]', light_css)
        self.assertIn('button[kind="primaryFormSubmit"]', light_css)
        self.assertNotIn("data-baseweb", light_css)

    def test_css_custom_color_overrides_and_xss_rejection(self):
        valid_css = build_custom_theme_css(
            "system",
            custom_bg="#123456",
            custom_text="#abcdef",
        )
        self.assertIn("#123456", valid_css)
        self.assertIn("#abcdef", valid_css)

        malicious_bg = "#123456; } body { display: none; } </style><script>alert(1)</script>"
        malicious_text = "expression(alert(1))"
        sanitized_css = build_custom_theme_css(
            "dark",
            custom_bg=malicious_bg,
            custom_text=malicious_text,
        )
        self.assertNotIn("alert(1)", sanitized_css)
        self.assertNotIn("<script>", sanitized_css)
        self.assertNotIn("expression(", sanitized_css)
        self.assertEqual(sanitized_css.count("<style>"), 1)
        self.assertEqual(sanitized_css.count("</style>"), 1)


class KeyboardShortcutsJsTests(unittest.TestCase):
    def test_js_contains_required_hooks_and_safe_serialization(self):
        js_html = build_keyboard_shortcuts_js("Ctrl + /", "/")
        self.assertTrue(js_html.startswith("<script>"))
        self.assertTrue(js_html.endswith("</script>"))
        self.assertIn("window.parent.document", js_html)
        self.assertIn("__scandocKeyHandler", js_html)
        self.assertIn('"ctrl+/"', js_html)
        self.assertIn('"/"', js_html)
        self.assertIn(".st-key-chat-fab-proxy-btn button", js_html)
        self.assertIn(".st-key-floating-chat-collapse-btn button", js_html)
        self.assertIn(".st-key-floating-chat-panel", js_html)
        self.assertIn(".scandoc-fab-top", js_html)
        self.assertIn(".scandoc-fab-chat", js_html)
        self.assertIn('section[data-testid="stMain"]', js_html)
        self.assertIn('[data-testid="stAppViewContainer"]', js_html)
        self.assertIn('behavior: "smooth"', js_html)

    def test_js_escapes_script_closing_and_quotes(self):
        js_html = build_keyboard_shortcuts_js('"; alert(1); //', "</script><script>x")
        self.assertEqual(js_html.count("<script>"), 1)
        self.assertEqual(js_html.count("</script>"), 1)
        self.assertNotIn("</script><script>", js_html)

    def test_js_syntax_passes_node_check_when_available(self):
        node_bin = shutil.which("node")
        if not node_bin:
            self.skipTest("node executable not installed in PATH")

        samples = [
            ("ctrl+/", "/"),
            ("shift+ctrl+k", "alt+."),
            ('"; alert(1); //', "</script><script>alert(2)</script>"),
        ]
        for toggle_sc, focus_sc in samples:
            js_html = build_keyboard_shortcuts_js(toggle_sc, focus_sc)
            match = re.fullmatch(r"<script>\n?(.*?)\n?</script>", js_html, re.DOTALL)
            self.assertIsNotNone(match)
            script_body = match.group(1)

            fd, tmp_path = tempfile.mkstemp(suffix=".js", text=True)
            try:
                with os.fdopen(fd, "w", encoding="utf-8") as handle:
                    handle.write(script_body)
                proc = subprocess.run(
                    [node_bin, "--check", tmp_path],
                    capture_output=True,
                    text=True,
                    check=False,
                )
                self.assertEqual(
                    proc.returncode,
                    0,
                    f"node --check failed for ({toggle_sc!r}, {focus_sc!r}): {proc.stderr}",
                )
            finally:
                Path(tmp_path).unlink(missing_ok=True)


if __name__ == "__main__":
    unittest.main()
