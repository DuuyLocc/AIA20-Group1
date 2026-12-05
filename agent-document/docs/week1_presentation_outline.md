# Week 1 - Five-Slide Presentation Outline

## Slide 1 - The Problem

- **Title:** From Detail Design to implementation-ready knowledge
- **Visual:** A long Markdown specification with scattered API, validation, business, and security rules.
- **Story:** Developers and testers manually search several documents and can miss linked common rules.
- **Takeaway:** The project explores how an AI assistant can make documented requirements easier to inspect without inventing missing details.

## Slide 2 - Real Input: AUTH_01 and Common Documents

- **Visual:** AUTH_01 login flow beside its linked API, error, security, and validation common documents.
- **Story:** Show concrete requirements: five failed attempts, a 15-minute lock, `AUTH_006` for IP limiting, and the 90-day password rule.
- **Takeaway:** References and exact limits are part of the context, not optional background.

## Slide 3 - ScanDocAgent Architecture

- **Visual:** Input Markdown -> parser -> reference resolver -> shared context -> Developer/Tester roles -> Markdown outputs.
- **Story:** Explain the target architecture and cite the current prototype boundary: today it loads Markdown and answers grounded questions with Gemini; automatic reference parsing and dual outputs remain future work.
- **Takeaway:** Clearly distinguish implemented behavior from the planned system.

## Slide 4 - Expected Results and Quality

- **Visual:** Developer summary and Tester case table templates with source links.
- **Story:** Demonstrate endpoint/request/response mapping for Dev and happy-path, validation, boundary, and security scenarios for Tester.
- **Takeaway:** Every claim should be traceable to a section, business rule, API field, or common document; unknowns become questions.

## Slide 5 - Demo and Next Steps

- **Visual:** Terminal Q&A demo using `input_document/design_auth_01.md` plus `common_document/`; show one question and its cited answer.
- **Story:** State that tests mock the Gemini client, so automated tests do not send a live request. Follow with next steps: parser/reference resolver, output generation, and UI.
- **Takeaway:** A useful prototype is in place; the Week 2 work turns the architecture into structured outputs.

## Presenter Notes

- Keep the demo on a non-sensitive sample document and never display an API key.
- Use only verified output; if a live API call is unavailable, show the mocked unit-test result instead.
- Avoid claiming UI, automatic reference resolution, chunking, or Dev/Tester generation is implemented.
