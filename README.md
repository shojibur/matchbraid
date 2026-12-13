# MatchBraid

**Build your advantage.**

MatchBraid is an early-stage esports intelligence and coaching platform. It aims to help coaches investigate match evidence and prepare reusable, data-grounded workflows. It runs locally in synthetic mode. The first analytical workspace, the League of Legends Opponent Champion Pick & Ban Explorer (M2), works end to end on independently authored synthetic data only.

## Product direction

League of Legends is the primary planned game, with VALORANT as a secondary planned game. Draft specifications describe planned workflows including:

- **League of Legends:** opponent draft tendencies and champion pools, Fearless Draft scenario planning, supporting macro/objective context, and reusable coaching workspaces.
- **VALORANT:** historical tactical scouting, operator tendencies, and analysis of ability cast locations.

These are plans, not implemented capabilities or validated findings. Evidence, limitations, and source provenance must remain inspectable. An ability cast location must not be presented as a final landing location without validation; unsupported predictions and counterfactual win probabilities must not be presented as fact.

## Engineering principles

- Use approved specifications as the source of product behavior; defer framework and contract decisions until requirements justify them.
- Favor shared, reusable components and configurable workflows over duplicate game-specific implementations.
- Keep game-specific rules and analytics separate from shared infrastructure.
- Use authorized, validated data and deterministic calculations for verified metrics; surface missing data, assumptions, and limitations.
- Test business logic, analytical calculations, invalid inputs, missing-data behavior, and reusable component contracts with synthetic public fixtures.

## Project status

What works now (M1-M8A plus the M3F synthetic scouting toolkit, M5D visual builder, M6 VALORANT intelligence, and M7B/M7C coach workflows):

- A FastAPI backend with typed `/api/v1` catalog and workspace endpoints, strict `WorkspaceSpec` v1 validation, shared registries, and SQLite persistence with versioned migrations and optimistic revisions.
- A Vue 3 Command Center with a persistent synthetic-mode banner, runtime AI status, data and capability readiness, and creating, opening, editing, and validating workspaces. It is rendered from validated specs by a shared renderer.
- **Opponent Champion Pick & Ban Explorer**: `lol.draft.observed-counts.v1` counts observed picks and bans per champion in eligible games, filtered by opponent and patch. One deterministic in-memory DuckDB query path feeds both a distribution chart and a table, with Evidence DNA.
- **Fearless Draft Lab**: deterministic Bo1/Bo3/Bo5 planning for the documented [2025 First Stand Fearless profile](https://lolesports.com/en-AU/news/fst-2025-primer) and its official ruleset, including completed-game locks, hypothetical projections, ten standard bans per game, duplicate/limit checks, coach-authored role pools, depleted pools, undo/reset/edit, and scenario persistence in the workspace. Coaches can duplicate independent branches, rename them, compare confirmed/projected locks and pool availability, and save/reopen alternatives. The independently authored catalog has 80 synthetic champions, enough for a complete legal Bo5. The profile is not presented as universal or as a 2026 rule. It uses only synthetic champions and coach input, not GRID, strategic-effectiveness scores, or historical performance ratings.
- **Metadata Champion Usage** (synthetic): `lol.metadata.observed-champion-usage.v1` counts distinct eligible completed games per team/champion from validated roster assignments. It reuses the same DuckDB store, metric binding, query route, workspace renderer, filters, and Evidence DNA as the draft metric.
- **League of Legends scouting toolkit** (synthetic): six registered metric contracts and seven predefined workspaces cover player champion pools and player-to-player comparison, five-champion team compositions and champion pairs, opponent performance with recent games and trends, blue/red side performance with unresolved-side reporting, patch intelligence across usage/pools/compositions/outcomes, and team or player champion-pool overlap. They reuse the same normalized dataset, registry, DuckDB boundary, WorkspaceSpec, shared chart/table renderers, filters, Evidence DNA, Save Finding, preparation sessions, and Coach Brief. Composition outcomes are labeled historical association, not causal synergy; overlap uses observed assignments, not coach preferences. Only side performance is additionally enabled for the owner-gated metadata runtime; the other new metrics remain synthetic-only pending source/eligibility approval.
- **Visual Braid Studio**: a registry-driven visual workspace builder at `/builder` works with AI disabled. Create a blank workspace, start from a predefined tool, edit an existing saved workspace, or continue an AI-generated candidate. Add/remove/duplicate compatible components, drag to swap layout positions, use keyboard move/resize controls, configure metric/parameters/evidence/size/position, build scoped shared filters, and inspect optional JSON. Structural preview uses the same server validation and shared renderer; calculated preview runs only the saved revision through the normal query authorization path. Save, revisioned update, reusable copy, and reopen preserve manual configuration without runtime AI.
- **Decision Drills and Strategy Playbook**: persistent coach-led drills support synthetic match/round/Fearless-scenario or manual decision points, response capture before server-enforced reveal, coach feedback, duplication, workspace links, and preparation attachment. The searchable playbook preserves strategy categories/tags/objectives/execution notes, alternatives, workspace/scenario links, evidence snapshots with classification/digests, drills, preparation links, and coach-authored map annotations on synthetic geometry. Coach Brief references linked strategies/drills; the fictional demo includes both.
- **Braid Studio**: optional natural-language generation of typed, server-validated `WorkspaceSpec` candidates from the registry's public capability manifest. It supports follow-up revisions, explicit save through the normal workspace API, and deterministic provider tests. Revision payloads are restricted to approved configuration, prompts carry a restricted-data warning, and per-session request/token caps are enforced server-side. No executable code, SQL, raw records, query results, or credentials are sent to a provider.
- **Match Preparation Center & Coach Brief**: persistent match sessions link scouting, draft, and generated workspaces, save server-captured evidence snapshots, and assemble an editable or read-only brief with match context, findings, scenario comparisons, coach observations, checklist, and outstanding questions. Findings retain classification and result context after in-memory evidence expires; AI is not required to reopen a session.
- `POST /api/v1/queries` re-checks the persisted workspace (revision, digest, validation, execution authorization, filter values) before running a metric; `GET /api/v1/evidence/{ref}` resolves the exact executed query; `GET /api/v1/filter-options` lists valid filter values from the dataset. Draft planning uses deterministic `/api/v1/draft-rules/*` assessment/apply endpoints and does not call `/queries`.

Not yet available:

- Eight LoL and nine VALORANT analytical metrics are available in synthetic mode; metadata activation exposes only metadata-observed champion usage and side performance after owner review. VALORANT real-data capabilities remain unavailable. Synthetic and coach-authored results describe fictional teams and say nothing about real teams.
- Runtime AI is disabled by default. Braid Studio supports a server-side OpenAI structured-output provider (`MATCHBRAID_AI_PROVIDER=openai`, `MATCHBRAID_AI_API_KEY`, optional `MATCHBRAID_AI_MODEL`) and a deterministic test provider that requires explicit test opt-in. A five-request synthetic live evaluation suite is documented in `docs/DEVELOPMENT.md`; it requires explicit owner authorization and has not been run. No paid live request has been made or verified. Saved generated workspaces continue to run with AI disabled.
- Real GRID mode is hard-disabled. The event-backed draft gate remains unresolved and normalized GRID export is not trusted for production. The separate metadata-only gate is synthetically tested and now distinguishes dataset blockers, isolated game exclusions, and informational duplicate collapse. Real metadata remains `needs_review` pending an owner-issued source-bound attestation and local reconciliation of excluded games; no metric has been validated on real records. Preparation sessions and Coach Briefs are local, coach-authored artifacts; real GRID evidence is not activated.

## Quick start

Requires Python 3.13, `uv`, Node.js ≥ 22.12, and `pnpm` 11; Docker is optional. Full details, settings, and test commands are in [`docs/DEVELOPMENT.md`](docs/DEVELOPMENT.md).

```sh
# Terminal 1: API on http://127.0.0.1:8000
cd backend && uv sync --frozen && uv run --frozen matchbraid-api

# Terminal 2: web app on http://127.0.0.1:5173
cd frontend && pnpm install --frozen-lockfile && pnpm dev

# Or both in containers: http://127.0.0.1:8080
docker compose up -d --build --wait
```

All services bind to `127.0.0.1` only; there is no authentication, so never expose them publicly. Local application state is stored under the ignored `.local/` directory, or in a Docker volume.

For a trusted single-user remote host, keep the containers on loopback and forward a local port over SSH rather than opening a public listener:

```bash
ssh -N -L 8080:127.0.0.1:8080 user@trusted-host
# browse http://127.0.0.1:8080
```

Any public or multi-user deployment requires authentication, authorization, TLS, and a separate security review; the current stack does not provide them.

## Fictional demonstration

For a reproducible local product review, initialize the explicitly fictional demo session:

```bash
cd backend
uv run --frozen python -m matchbraid.demo
```

The command is opt-in, repeatable, and non-destructive: it creates three synthetic workspaces (including one labeled as simulation-provider output), a Bo5 preparation with two Fearless branches, saved analytical and comparison findings, and a completed Coach Brief. It refuses to overwrite existing demo workspaces or a session with the same title, and it never enables GRID, real metadata, or a live AI provider. Run it with the application stopped to avoid concurrent SQLite writes; `MATCHBRAID_APP_DB` selects the target database. Browser screenshots and measured performance notes for the demo are stored under the ignored `.local/screenshots/m8a/` directory.

This command is for the documented `uv` development environment. The backend production image uses `uv sync --no-dev`; its FastAPI/Starlette `TestClient` import therefore lacks an HTTP transport (`httpx2`, or the deprecated `httpx` fallback) and the demo must not be run in that image. This was reproduced against the production image; normal synthetic and metadata API serving do not use `TestClient`.

## Documentation

- [`AGENTS.md`](AGENTS.md) and [`.junie/`](.junie/) define the project workflow and approved agent guidance.
- [`docs/PRODUCT.md`](docs/PRODUCT.md) describes the product direction, users, workflows, and MVP boundaries.
- [`docs/REQUIREMENTS.md`](docs/REQUIREMENTS.md) defines draft functional/non-functional requirements, acceptance criteria, dependencies, and open decisions.
- [`docs/DESIGN_SYSTEM.md`](docs/DESIGN_SYSTEM.md) describes the reusable design system, component catalog, screen inventory, and interaction states.
- [`docs/DATA_GOVERNANCE.md`](docs/DATA_GOVERNANCE.md) documents data authorization, provenance, and GRID restrictions.
- [`docs/DATA_SPEC.md`](docs/DATA_SPEC.md) records preliminary GRID capabilities, the bounded validation procedure, and current safe validation findings; it does not claim that metrics have been validated on match records.
- [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md) defines module boundaries, the shared execution pipeline, API and persistence contracts, and the locked dependency baseline.
- [`docs/WORKSPACE_SPEC.md`](docs/WORKSPACE_SPEC.md) defines the declarative `WorkspaceSpec` v1 contract (implemented in M1), the query/evidence execution rules, and synthetic examples.
- [`docs/DEVELOPMENT.md`](docs/DEVELOPMENT.md) describes the repository layout, configuration, run and test commands, CI, milestones, and the real-data gate.
- [`docs/METHODOLOGY.md`](docs/METHODOLOGY.md) describes a proposed analytical workflow, not an implemented system.
- [`AI_SHOWCASE.md`](AI_SHOWCASE.md) records verified JetBrains-assisted work and development evidence.

## Data and licensing

No license has been selected or added for original MatchBraid application code; therefore, the code is not yet published under an open-source license. Any future license for MatchBraid code will apply only to original project work and will not grant rights to GRID data or other third-party intellectual property.

The official [GRID starter repository](https://github.com/cloud9esports/stl-hackathon-2026-grid-starter) and its contents are proprietary, all rights reserved, and not open source or open data. Its [GRID Data License](https://github.com/cloud9esports/stl-hackathon-2026-grid-starter/blob/main/LICENSE.md) permits limited use for the hackathon project and narrowly scoped judge demonstrations and submission excerpts, subject to its terms and expiration. It does not authorize general redistribution or commercial use. See [`docs/DATA_GOVERNANCE.md`](docs/DATA_GOVERNANCE.md) for the verified terms and MatchBraid's stricter handling policy. GRID data is kept outside this repository; no GRID data, restricted reports, or derived records are stored here.

Ignore rules are not security boundaries. Keep credentials and restricted data out of the repository, prompts, and logs regardless of `.gitignore` or `.aiignore` behavior.