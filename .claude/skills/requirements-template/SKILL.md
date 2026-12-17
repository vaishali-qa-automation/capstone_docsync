---
name: requirements-template
description: Template and quality rules for requirements.md in the Automated Documentation Sync pipeline. Use when writing or reviewing requirements.
---
# requirements.md template

```markdown
# Requirements: <story title> (<STORY-ID>)

## 1. Overview
Purpose, users, and the problem in 3-5 sentences. Link to the source story.

## 2. Functional Requirements
| ID | Requirement | Priority (Must/Should/Could) | Acceptance check |
|----|-------------|------------------------------|------------------|
| FR-1 | The system shall ... | Must | Given/When/Then or an observable result |

## 3. Non-Functional Requirements
- Security: (no secrets in output or logs, input validation)
- Performance:
- Reliability: (API failures, missing files, empty repos handled gracefully)
- Maintainability: (tests, readable structure)

## 4. Assumptions
Anything not stated in the story, labelled as an assumption.

## 5. Out of Scope

## 6. Open Questions

## 7. Acceptance Criteria
Testable Given/When/Then scenarios that cover the happy path AND the edge cases below.
```

Quality rules:
- Every FR is testable and has one clear outcome; number them FR-1..n.
- Missing or unavailable data appears as the literal marker **Not Found** in generated output, never blank and never invented.
- Cover edge cases: no input files / empty project, unreadable or missing file, API failure, missing field, no secrets in output.
- Never invent requirements; unknowns go in Assumptions or Open Questions.
