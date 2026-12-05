# Week 1 - ScanDocAgent Main Screen Wireframe

## User Flow

1. Select one Detail Design Markdown file.
2. Review the primary file and its detected common references.
3. Choose Developer, Tester, or both output roles.
4. Run the analysis and monitor its state.
5. Review the results in separate tabs and copy or download them.

## Main Screen

```text
+--------------------------------------------------------------------------------+
| ScanDocAgent                                      [Help] [Settings]             |
+--------------------------------------------------------------------------------+
| 1. INPUT DOCUMENT                                                              |
| [ Select a .md file ........................................ ] [Browse]        |
| Selected: design_auth_01.md                                                     |
|                                                                                |
| 2. REFERENCED DOCUMENTS                                                       |
| [x] 1_standard_api_response_pagination.md                 [Preview]             |
| [x] 2_global_exception_handling_error_codes.md           [Preview]             |
| [x] 3_security_jwt_session_management.md                 [Preview]             |
| [x] 5_validation_logging_utilities.md                     [Preview]             |
|                                                                                |
| 3. OUTPUT                                                                      |
| [x] Developer summary       [x] Tester test cases                              |
|                                                        [ Run analysis ]         |
+--------------------------------------------------------------------------------+
| STATUS: Ready / Reading documents / Generating / Complete / Error              |
|                                                                                |
| [ Developer ] [ Tester ]                                                       |
| +----------------------------------------------------------------------------+ |
| | Result preview. Include source references and unresolved questions.        | |
| |                                                    [Copy] [Download .md]    | |
| +----------------------------------------------------------------------------+ |
+--------------------------------------------------------------------------------+
```

## Interaction and Error States

- Disable the run button while analysis is in progress; announce progress with a visible status and accessible live region.
- Show missing/unreadable input and broken references as actionable errors; never silently drop a document.
- Let users preview resolved references before submission. Only project-approved files should be selectable.
- If generation fails, retain the selected files and show a retry action without displaying secrets or raw credentials.
- If no reference is found, show “No linked common documents detected” and distinguish it from a parser error.

## Scope

This is a low-fidelity design deliverable only. No UI framework or web UI is implemented in the current terminal-based Gemini prototype.
