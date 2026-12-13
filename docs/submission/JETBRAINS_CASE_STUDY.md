# JetBrains AI-powered development case study

## Summary

MatchBraid was built with a specification-first, human-reviewed workflow in PyCharm Pro using Junie for repository inspection, implementation, and verification. The shared `AGENTS.md`, `.junie/playbook.md`, and `.junie/rules/*.md` kept tasks scoped to approved requirements. The AI assistant did not choose product scope, activate real data, or approve its own work.

## Actual workflow

1. **Specify before coding.** Requirements and data-governance rules were written before feature work. Ambiguous product behavior was treated as a question, not an invitation to invent behavior.
2. **Inspect before changing.** The agent read existing registries, contracts, tests, and local conventions before adding code. The project preserves PyCharm-generated module configuration in `.idea/`.
3. **Implement in small, reviewable units.** Each milestone added a vertical slice: contract, persistence if needed, API, shared renderer, and focused checks. Features were integrated into existing engines rather than creating parallel ones.
4. **Verify with evidence.** The agent ran backend tests, Ruff, formatting, strict mypy, frontend tests, typecheck, lint, production builds, Playwright, discovery utility tests, and Docker health checks. It also used headless Chromium for manual journeys and saved actual screenshots.
5. **Correct from feedback.** Defects found during browser verification — for example, hidden synthetic UI states, spatial marker click handling, and numeric input coercion — were fixed and rechecked rather than described as completed prematurely.

## Concrete examples

- **Shared analytical engine:** nine VALORANT metrics were added to the same DuckDB boundary and WorkspaceSpec pipeline as the eight League of Legends metrics, with no second analytics engine.
- **Honest spatial analysis:** the spatial map was built with independently authored geometry and explicit labels that distinguish cast locations from landing/effect locations and operator events from movement/sightline inference.
- **AI safety boundary:** Studio structured-output schemas were reviewed against the current official contract. The service sends only intent, public registry metadata, and sanitized revision configuration; it does not send Evidence DNA, query results, scenarios, local files, or credentials.
- **Provenance:** saved findings retain server-captured evidence and result snapshots, while strategy links preserve classification, source version, and snapshot digests.
- **Release preparation:** the same workflow produced a Caddy HTTPS/basic-auth deployment, a synthetic-only demo for both games, and the documentation and demo script in this repository.

## Validation evidence

The release checks are:

- Backend: 279 passed, Ruff/format/mypy clean.
- Discovery utility: 83 passed.
- Frontend: 67 passed, typecheck/lint/build clean.
- Playwright: 9 passed.
- Docker Compose healthy at migration `0004`; production gateway configuration reviewed.
- Manual Chromium checks across all major modules and both games, with screenshots under `docs/screenshots/`.

The complete chronological journal is `AI_SHOWCASE.md`. It records failures, limitations, and pending owner actions alongside successes.

## Boundaries and limitations

No productivity multiplier, autonomous-agent capability, or real-data result is claimed. JetBrains Air was not verified as part of this workflow. No real GRID records, restricted metadata, paid AI requests, or third-party map artwork were used. The owner retained decisions over scope, data access, license choice, and any paid evaluation.
