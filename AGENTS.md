# MatchBraid Project Guidelines

## Specification-driven development

- Follow approved written requirements and specifications as the source of truth.
- Do not implement features without approved requirements. If a requirement is missing or ambiguous, ask for clarification before implementing it.
- Keep implementation within the approved scope; do not infer product behavior from the project name or hackathon theme.

## Engineering decisions

- Review existing implementations and project conventions before introducing new components.
- Prefer reusable and configurable components where they solve a real need.
- Avoid unnecessary complexity, premature abstraction, and unapproved framework choices.

## Data integrity and provenance

- Never fabricate analytical data, results, metrics, or citations.
- Preserve data provenance and make calculations and assumptions transparent.
- Do not expose API keys, credentials, personal information, or restricted datasets in code, logs, documentation, commits, or AI context.
- Use only data that is authorized for the intended purpose and handle it according to its access restrictions.

## Quality and communication

- Write automated tests for implemented functionality and run relevant tests before reporting completion.
- Report implementation decisions, assumptions, test results, and known limitations clearly.

## Change control

- Do not commit or push changes without explicit approval.