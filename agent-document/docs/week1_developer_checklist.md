# Week 1 - Developer Output Checklist

Use this checklist when reviewing an AI-generated Developer summary. Every item must be supported by a source section or common-document rule; mark unsupported items as missing or requiring confirmation.

## Feature and Flow

- [ ] Feature code, source document, status, and update date are identified.
- [ ] Purpose, actors, scope, and main success/failure flows are summarized.
- [ ] UI fields include type, required state, placeholder/default, and behavior where specified.

## API and Data

- [ ] HTTP method, endpoint, content type, and required headers are listed.
- [ ] Request fields include type/requiredness and preserve exact JSON names.
- [ ] Success response and error response shape follow the common `ApiResponse`.
- [ ] Every listed status/error code matches the source and common error-code document.
- [ ] Pagination, if present, follows the shared `PageResponse` contract.

## Validation and Business Rules

- [ ] Validation order and exact user-facing messages are preserved.
- [ ] Every applicable `BR-xx` is represented with its condition and required action.
- [ ] Numeric/time limits and boundary semantics are exact.
- [ ] Email normalization is separated from password/token handling.
- [ ] Missing, contradictory, or out-of-scope behavior is clearly called out instead of guessed.

## Common Module Mapping

- [ ] Relevant shared API, error, security, persistence, validation, and logging rules are linked.
- [ ] Password handling uses BCrypt strength 12 where applicable.
- [ ] Sensitive fields and tokens are excluded from logs.
- [ ] Reuse recommendations name only a class/module actually present in common documents.

## Traceability and Output

- [ ] Each technical claim cites a source section, API field, `BR-xx`, or common document.
- [ ] Source filename and generation metadata are present.
- [ ] Open questions and assumptions are separated from confirmed requirements.
- [ ] Output follows [the Developer summary template](../template/dev_summary_template.md).
