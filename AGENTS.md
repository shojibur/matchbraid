# MatchBraid Project Guidelines

## Specification-driven development

- Follow approved written requirements and specifications as the source of truth.
- Review relevant specifications before implementing features; implement only approved requirements.
- If a requirement is missing or ambiguous, ask for clarification instead of choosing product behavior, data sources, frameworks, or technical contracts.
- Keep implementation within the approved scope; do not infer product behavior from the project name or hackathon theme.

## Engineering decisions

- Review existing implementations and project conventions before introducing new components.
- Prefer reusable and configurable components where they solve a real need; avoid duplicate implementations.
- Preserve type safety and modular architecture without unnecessary complexity or premature abstraction.
- Do not select frameworks or make technical-contract decisions without approved requirements.

## Data integrity and provenance

- Never fabricate analytical data, results, metrics, or citations.
- Preserve source provenance and make calculations, assumptions, and limitations transparent; use deterministic calculations for verified metrics.
- Follow `docs/DATA_GOVERNANCE.md` and the official GRID repository's license and agent instructions before any approved data work.
- Do not expose API keys, credentials, personal information, or restricted datasets in code, logs, documentation, commits, screenshots, prompts, or AI context.
- Use only data that is authorized for the intended purpose and handle it according to its access restrictions.

## Quality and communication

- Write automated tests for implemented functionality and run relevant tests before reporting completion.
- Review correctness, security, and data integrity; report implementation decisions, assumptions, test results, and known limitations clearly.
- Distinguish passed, failed, skipped, and unexecuted tests. Do not claim completion when required functionality is missing or tests have not run.

## Change control

- Do not commit or push changes without explicit approval.
- Before any authorized commit, inspect the staged paths and check for secrets, restricted data, and personal AI session information; never blindly stage the entire repository when such files may exist.

## External requirements

- For any competition submission, verify the current official rules and selected category; treat competition requirements as submission constraints, not product specifications.
- Treat planned capabilities as plans, not implemented functionality, and maintain accurate JetBrains-tool and AI-workflow evidence in `AI_SHOWCASE.md`.
- Respect third-party licenses and intellectual property rights. Detailed product and architecture specifications are pending; do not begin application implementation before they are approved.