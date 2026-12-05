# Week 1 - Tester Output Checklist

Use this checklist to review test scenarios generated from a Detail Design and its resolved references. Do not mark an unspecified expected result as a pass condition; raise it as a clarification.

## Required Scenario Families

- [ ] Happy path covers the documented primary flow.
- [ ] UI and field validation cover required, format, matching, and length rules.
- [ ] Negative/business cases cover each documented error and state transition.
- [ ] Boundary cases cover each numeric or time-based limit at below, exact, and above boundaries where behavior is specified.
- [ ] Security cases cover enumeration, token handling, lockout, and sensitive-data exposure where applicable.

## AUTH_01 and AUTH_03 Boundary Examples

- [ ] Password length boundary: 7/8 characters.
- [ ] Account lockout: before and at the fifth consecutive failure; 15-minute lock expiry.
- [ ] IP rate limit: before and at the tenth failure within 15 minutes.
- [ ] Password expiry: before and at 90 days since last change.
- [ ] Registration verification link: before and after 24-hour expiry; one-time use.
- [ ] Verification email limit: before and at three sends per normalized email per hour.
- [ ] Email case/whitespace normalization does not change password or token values.
- [ ] Register/resend responses do not disclose whether an email already exists.

## AUTH_02 Boundary Examples

- [ ] Generic forgot-password response is the same for eligible and ineligible/nonexistent email addresses.
- [ ] Reset link is single-use and expires after its documented 30-minute lifetime.
- [ ] Reset email throttling does not reveal account existence.
- [ ] Invalid, used, or expired reset token returns the documented `AUTH_010` response.
- [ ] New password and confirmation are validated; password is not trimmed or case-normalized.
- [ ] Successful reset updates the password-change timestamp and applies the documented session-revocation policy.

## Test Case Quality

- [ ] Each case has an ID, scenario, precondition, steps, expected result, type, and source.
- [ ] Expected results include exact status/message/code only when specified.
- [ ] Each case cites a section, `BR-xx`, API contract, or common document.
- [ ] No real credentials, API keys, or live tokens are used in test data.
- [ ] Output follows [the Tester test-case template](../template/test_cases_output_template.md).
