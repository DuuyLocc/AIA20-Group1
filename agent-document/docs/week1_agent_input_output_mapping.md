# Week 1 - Agent Input/Output Mapping

## Scope

This mapping uses the current business documents [AUTH_01](../../input_document/design_auth_01.md) and [AUTH_03](../../input_document/design_auth_03.md), together with their linked `common_document` references. The current prototype is a grounded Q&A agent; the Developer/Tester outputs below describe the agreed target behavior, not implemented agent roles.

## Input Mapping

| Source section | Information to preserve | Target use |
| :--- | :--- | :--- |
| Document metadata | Feature code, title, status, update date | Identify the source and flag draft documents |
| Overview and Main Flow | Actor, purpose, sequence, success/failure paths | Establish scope and flow coverage |
| UI & Field Specifications | Field, control, required state, placeholder, behavior | UI and field-level checks |
| Validation Rules | Field, condition, exact message, validation order | Developer validation mapping and tester negative cases |
| Business Rules | `BR-xx`, condition, action, limit, exact message | Business logic, boundaries, and source traceability |
| API Specification | Method, endpoint, headers, request, response, status, code | Developer contract and API test cases |
| References | Relative Markdown links | Resolve only the declared common/related documents |

## AUTH_01 Coverage Map

| Requirement | Source | Context needed |
| :--- | :--- | :--- |
| Login request and response | AUTH_01, section 6 | API response and error-code common documents |
| Email/password handling | AUTH_01, sections 3-5 | Validation and security rules |
| Account and IP lockout | AUTH_01 BR-02/BR-06 | Security common document |
| Verified email, new device, password expiry | AUTH_01 BR-07/BR-08/BR-09 | Security common document |
| Shared response, validation, logging | AUTH_01 references | Common documents 1, 2, 3, and 5 |

## AUTH_03 Coverage Map

| Requirement | Source | Context needed |
| :--- | :--- | :--- |
| Register and verify flow | AUTH_03, sections 2 and 6 | Shared response/error contract |
| Email/password normalization | AUTH_03 BR-01/BR-02 | Security and validation common documents |
| Token lifetime, one-time use, resend limit | AUTH_03 BR-05/BR-07 | Security common document |
| Enumeration protection and email failure | AUTH_03 BR-06/BR-08 | Security and logging common documents |
| Invalid verification token | AUTH_03 BR-09 | Error-code common document |

## Target Output Mapping

| Input evidence | Developer output | Tester output |
| :--- | :--- | :--- |
| Endpoint, headers, request/response | API contract and implementation checklist | API request/response cases |
| UI fields and validations | Field constraints and exact messages | Missing, malformed, and boundary-value cases |
| Business rules and common references | Rule-to-common-module mapping | Happy path, negative, security, and boundary cases |
| Missing or conflicting source detail | Explicit question / unresolved item | Blocked or clarification-required case; no invented expected result |

Every generated item should cite a section, `BR-xx`, API field, or common-document filename. The prototype currently injects selected Markdown content as a single prompt context and does not parse these sections or produce the two target artifacts automatically.
