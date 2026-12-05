# Week 1 - Common Document Rules for Developers

This is a working summary of the five shared modules. The linked common documents remain the source of truth.

## API Contract and Errors

- Return the shared `ApiResponse` shape: `success`, `code`, `message`, `timestamp`, and optional `data` or `errors`.
- Use `ApiResponse.ok(...)` for success and the documented error factory for failures.
- Keep HTTP status, error code, and message aligned with `ErrorCode`; do not invent a second feature-local mapping.
- Use `REQ_400` for validation errors and `SYS_500` for unexpected server errors, as defined in the common module.
- Use `PageResponse.from(...)` for paginated data; expose one-based `pageNo`.

## Authentication and Security

- Hash passwords with `BCryptPasswordEncoder` strength 12; never store or log plaintext passwords.
- Normalize email by trimming and case-normalizing before lookup. Preserve passwords exactly as submitted.
- Enforce account lockout after five failed attempts for 15 minutes and independent IP lockout after ten failures in 15 minutes.
- Require verified email before login; do not grant a normal-access token for an expired password.
- Accept only a random, stable installation UUID in `X-Device-Id`; do not use fingerprinting or geolocation.
- Registration verification tokens are random, single-use, expire after 24 hours, and are stored only as hashes.
- Registration/resend responses must not reveal whether an email address exists; limit verification mail to three per normalized email per hour.
- Password reset controls are summarized in [AUTH_02](../../input_document/design_auth_02.md) and the security common document.

## Persistence

- Extend `BaseEntity` for shared ID, audit timestamps, audit identities, and soft-delete state.
- Keep audit values server-managed through JPA auditing; use `SYSTEM` when no authenticated user is available.
- Apply soft-delete behavior consistently and ensure deleted records are excluded from normal reads.

## Validation, Logging, and Utilities

- Apply `StringTrimDeserializer` only to fields that require trimming, such as email; never apply it globally to passwords or tokens.
- Log request duration and classify slow controller calls over two seconds as warnings.
- Never log passwords, access tokens, verification tokens, or reset tokens.
- Mask email when it is necessary to include it in logs; preserve useful error codes without exposing sensitive values.
- Unexpected exceptions must be logged and mapped to the common `SYS_500` response.

## Source Documents

- [1 - API response and pagination](../../common_document/1_standard_api_response_pagination.md)
- [2 - Exception handling and error codes](../../common_document/2_global_exception_handling_error_codes.md)
- [3 - Security and session management](../../common_document/3_security_jwt_session_management.md)
- [4 - Base entity and JPA auditing](../../common_document/4_base_entity_jpa_auditing.md)
- [5 - Validation, logging, and utilities](../../common_document/5_validation_logging_utilities.md)
