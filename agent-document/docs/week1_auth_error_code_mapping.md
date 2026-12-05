# Week 1 - Authentication Error Code Cross-Reference

The global error-code document is authoritative. This matrix cross-checks the current login, registration, and forgot-password specifications.

| Code | HTTP | Meaning | Feature/source |
| :--- | :-: | :--- | :--- |
| `AUTH_001` | 401 | Email or password is incorrect | AUTH_01 BR-01 |
| `AUTH_002` | 423 | Account temporarily locked after failed attempts | AUTH_01 BR-02 |
| `AUTH_003` | 403 | Account is inactive or banned | AUTH_01 BR-03 |
| `AUTH_004` | 401 | Authentication token/session is expired | Common security; not a direct AUTH_01 login response |
| `AUTH_005` | 403 | Access is denied | Common security; not a direct AUTH_01 login response |
| `AUTH_006` | 429 | Login IP limit exceeded | AUTH_01 BR-06 |
| `AUTH_007` | 403 | Email is not verified | AUTH_01 BR-07 |
| `AUTH_008` | 403 | Password has expired | AUTH_01 BR-09 |
| `AUTH_009` | 400 | Email verification token is invalid, used, or expired | AUTH_03 BR-09 |
| `AUTH_010` | 400 | Password reset token is invalid, used, or expired | AUTH_02 BR-08 |
| `REQ_400` | 400 | Request/field validation error | AUTH_01, AUTH_02, AUTH_03 and common errors |
| `REQ_401` | 400 | Malformed JSON | Common errors |
| `SYS_500` | 500 | Unexpected system failure | AUTH_01, AUTH_02, AUTH_03 and common errors |

## Consistency Checks

- AUTH_01 uses only its applicable authentication errors; it does not claim that `AUTH_004` or `AUTH_005` are login-form errors.
- AUTH_03 uses `AUTH_009` only for email-verification tokens.
- AUTH_02 uses `AUTH_010` for password-reset tokens so the two token purposes are distinguishable.
- Generic registration and forgot-password responses must not expose whether an Email exists. Token-specific errors are returned only after the user submits a reset/verification token.
- All feature documents refer to the shared `ApiResponse` shape and global error-code definitions.

## Sources

- [AUTH_01](../../input_document/design_auth_01.md)
- [AUTH_02](../../input_document/design_auth_02.md)
- [AUTH_03](../../input_document/design_auth_03.md)
- [Global exception handling and error codes](../../common_document/2_global_exception_handling_error_codes.md)
