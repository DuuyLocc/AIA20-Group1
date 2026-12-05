# Week 1 - Prompt Engineering and Context Injection

## Objective

Keep answers grounded in the selected Detail Design and its declared references while retaining enough structure for developers, testers, and business analysts to verify each claim.

## Prompt Design

1. State the assistant role and the intended audience.
2. Provide a compact description of the source sections and their meanings.
3. Require answers to use only supplied source content.
4. Require exact preservation of API fields, error codes, business-rule IDs, and user-facing messages.
5. Require source citations by section, rule ID, or document name.
6. Require the assistant to state when information is missing or ambiguous rather than infer it.
7. Separate Developer and Tester output contracts; do not ask for both in an unstructured response.

## Context Construction

- Read UTF-8 Markdown and preserve the original headings, tables, code blocks, and relative source paths.
- Include the primary Detail Design first, followed by only the common documents linked from its References section.
- Keep each source identifiable with its filename and explicit start/end markers.
- Deduplicate resolved paths and report broken or out-of-project links instead of silently omitting them.
- Do not add unrelated documents merely because they are present in the repository.
- If context exceeds the model limit, use a structure-aware chunking design in a later phase; do not truncate silently.

## Current Prototype

`agent-document/agent.py` currently builds a system instruction from loaded Markdown, wraps each file in source markers, and sends the combined text to the Gemini API. It supports the repository's common/input directories by default and repeated `--file` arguments. It does not yet parse references, resolve links automatically, chunk documents, or generate separate Dev/Tester outputs. The documented dual-agent flow is a target architecture, not a feature claim.

## Acceptance Checks

- Answers distinguish sourced facts from missing information.
- Exact values such as `AUTH_001`, `BR-02`, and API field names are unchanged.
- A reference is included only when explicitly linked and successfully resolved.
- Overlapping source paths do not duplicate a document.
- No API key, password, reset token, or verification token is included in prompt logs or generated documentation.

## References

- [ScanDocAgent architecture](scandocagent_architecture.md)
- [Agent input/output mapping](week1_agent_input_output_mapping.md)
- [Agent source](../agent.py)
