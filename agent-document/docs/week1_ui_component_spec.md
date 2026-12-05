# Week 1 - Result Table and Payload Components

## Table Presentation

| Component | Presentation |
| :--- | :--- |
| Test case table | Sticky header where practical; columns for ID, scenario, precondition, steps, expected result, type, and source |
| API payload | Syntax-highlighted, read-only JSON block with horizontal scrolling and a copy action |
| Error code | Show code, HTTP status, condition, and source together; do not rely on color alone |
| Source reference | Link to the document and section/rule where available |

## Visual States

| State | Suggested treatment | Required non-color cue |
| :--- | :--- | :--- |
| Success / covered | Green accent | “Success” label and check icon |
| Warning / clarification | Amber accent | “Needs clarification” label and warning icon |
| Error / blocked | Red accent | “Error” or “Blocked” label and error icon |
| Neutral / pending | Gray/blue accent | Explicit “Pending” or “Not generated” label |

Colors must meet readable contrast, remain usable in high-contrast mode, and never be the only way to distinguish states. Keep long values selectable and preserve Markdown/code content during copy.

## Copy and Accessibility

- Provide a copy button for each JSON payload, error-code value, and complete Markdown result.
- Announce successful copy and clipboard failure visibly; do not claim success when copy fails.
- Use keyboard-focusable controls with accessible names and visible focus.
- Use semantic table headers and preserve responsive horizontal scrolling.
- Keep generated output read-only; avoid accidental edits that could be mistaken for source requirements.

## Scope

This document defines a UI component design, not an implementation. The current agent produces terminal output and has no web UI.
