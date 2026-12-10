# MatchBraid Development Plan

**Status:** Proposed application initialization and delivery plan. No application scaffold, dependency installation, lockfile, CI workflow, or container configuration exists yet. Commands below have not been executed; run them only after owner approval of the architecture baseline in [`ARCHITECTURE.md`](ARCHITECTURE.md) and the contract in [`WORKSPACE_SPEC.md`](WORKSPACE_SPEC.md).

## 1. Repository layout

Use one monorepo and one modular-monolith application. The backend serves the API; the frontend is a separate build artifact served by the same deployment in production. Keep `tools/grid_validation/` as the isolated Phase 2B discovery utility; production ingestion must not import it.

```text
matchbraid/
├── backend/
│   ├── pyproject.toml            # uv-managed Python project
│   ├── uv.lock
│   ├── alembic.ini
│   ├── migrations/               # application-state SQLite migrations only
│   ├── src/matchbraid/
│   │   ├── api/                  # FastAPI routes, envelopes, error mapping
│   │   ├── sources/              # external source configuration and provenance
│   │   ├── ingestion/            # bounded streaming and ingest runs
│   │   ├── adapters/lol/         # LoL mapping (real-data mode gated)
│   │   ├── adapters/valorant/    # VALORANT mapping (gated)
│   │   ├── reconciliation/       # sessions, eligibility, exclusions
│   │   ├── analytics/            # typed query plans, DuckDB/Parquet boundary
│   │   ├── registries/           # metrics, capabilities, components, templates
│   │   ├── evidence/             # Evidence DNA records and resolution
│   │   ├── workspaces/           # WorkspaceSpec models, validation, persistence
│   │   ├── draft_rules/lol/      # versioned deterministic draft rules
│   │   ├── ai/providers/         # provider-neutral runtime AI interface
│   │   └── coaching/             # preparation, briefs, findings
│   └── tests/
│       ├── fixtures/synthetic/   # independently authored .json fixtures only
│       ├── unit/
│       ├── contract/
│       └── integration/
├── frontend/
│   ├── package.json
│   ├── pnpm-lock.yaml
│   ├── src/
│   │   ├── app/                  # shell, routing, providers
│   │   ├── api/                  # generated OpenAPI client and types
│   │   ├── renderer/             # WorkspaceCanvas, component registry
│   │   ├── components/           # shared analytical components
│   │   ├── components/ui/        # reviewed shadcn-vue source
│   │   ├── stores/               # Pinia stores (UI/session state only)
│   │   └── games/                # game-specific registered components
│   └── tests/                    # Vitest unit/component tests
├── e2e/                          # Playwright journeys in synthetic mode
├── tools/grid_validation/        # existing isolated discovery utility
├── docs/
├── compose.yaml                  # local synthetic-mode stack (M1)
└── .github/workflows/ci.yml      # synthetic-only CI (M1)
```

Synthetic fixture files must use `.json` or generated in-test data: the repository ignores `*.jsonl`, `*.zst`, `*.parquet`, `*.sqlite`, and `*.duckdb` as restricted-data safeguards. Do not add Git exceptions for those formats.

## 2. Local configuration and data locations

Proposed configuration names (to be confirmed in M1):

| Setting | Default | Purpose and rule |
|---|---|---|
| `STL_DATA_DIR` | `../stl-hackathon-2026-grid-starter` | Existing external GRID checkout; read-only and outside the repository. |
| `MATCHBRAID_DATA_MODE` | `synthetic` | `synthetic` or `grid`. `grid` stays disabled until the real-data gate in §6 passes. |
| `MATCHBRAID_ANALYTICS_DIR` | `../matchbraid-analytics` | External derived DuckDB/Parquet store; never inside the repository or AI context. |
| `MATCHBRAID_APP_DB` | `.local/app/matchbraid.sqlite` | Development application state in the ignored `.local/` directory; no source records. |
| `MATCHBRAID_AI_PROVIDER` | `disabled` | Runtime AI is off unless a provider and model are explicitly configured. Credentials come only from the environment or a secret manager. |

Extend `.env.example` with non-secret names and defaults during M1. Never commit `.env` files, credentials, restricted reports, or derived analytical stores.

## 3. Application initialization plan (M1, not executed)

Use the installed Python `3.13.5`, Node.js `26.13.1`, `uv` `0.13.9`, and `pnpm` `11.22.0`; do not upgrade global tools. Pins match the proposed baseline in [`ARCHITECTURE.md`](ARCHITECTURE.md#8-proposed-runtime-and-stable-dependency-baseline).

Backend:

```sh
uv init --package --name matchbraid --python 3.13 backend
cd backend
uv add fastapi==0.166.0 pydantic==2.14.4 "uvicorn[standard]==0.56.0" \
  sqlalchemy==2.1.10 alembic==1.20.1 duckdb==2.0.1 pyarrow==26.0.1 zstandard==0.26.0
uv add --dev pytest==9.2.0 httpx==0.29.0 ruff==0.17.6 mypy==2.4.1
uv run alembic init migrations
```

Frontend (create the scaffold without its default sample code, then pin dependencies):

```sh
pnpm create vite@8.4.2 frontend --template vue-ts
cd frontend
pnpm add vue@3.5.47 pinia@4.1.0 echarts@6.1.0 vue-echarts@8.3.2 grid-layout-plus@1.1.1
pnpm add -D vite@8.4.2 @vitejs/plugin-vue@6.0.9 typescript@6.0.3 vue-tsc@3.3.11 \
  tailwindcss@4.3.5 @tailwindcss/vite@4.3.5 vitest@5.1.2 @playwright/test@1.65.2
pnpm dlx shadcn-vue@2.9.0 init
```

Pin TypeScript to the 6.0 line (`~6.0.3`) because `vue-tsc` 3.3 does not support TypeScript 7. Review every generated shadcn-vue component as project source and record its Reka UI dependency version in the lockfile.

M1 initialization acceptance:

1. `uv lock` and `pnpm install --frozen-lockfile` succeed on the local Apple Silicon machine and in CI.
2. Strict type checks pass: `uv run mypy --strict src` and `pnpm vue-tsc --noEmit` with `strict: true`.
3. Lint passes: `uv run ruff check` and the agreed frontend linter.
4. `uv run pytest`, `pnpm vitest run`, and one Playwright smoke test pass against synthetic mode.
5. `docker compose up` starts the synthetic-mode stack without mounting GRID data.
6. A third-party license inventory is produced and reviewed before distribution.

## 4. Testing and CI

| Layer | Tooling | Scope |
|---|---|---|
| Domain/unit | pytest | Spec parsing, registries, validation, rules, metric calculations, eligibility/exclusion logic, error mapping. |
| Contract | pytest + HTTPX | API envelopes, typed errors, pagination bounds, OpenAPI stability, no raw-data endpoints. |
| Frontend unit/component | Vitest | Renderer registry, component states, filters, Evidence DNA drawer, accessibility attributes. |
| End-to-end | Playwright | Core journeys in synthetic mode, keyboard paths, AI-disabled operation. |
| Discovery utility | `python3 -m unittest discover -s tools/grid_validation/tests -t .` | Existing synthetic-only utility tests (currently 37). |

CI (GitHub Actions, M1) runs lint, strict type checks, unit/contract/component tests, the discovery-utility tests, a synthetic Playwright smoke test, and a secret/restricted-format path check on changed files. CI never receives GRID data, restricted reports, or provider credentials; real-data validation remains owner-local. Report passed, failed, skipped, and unexecuted tests separately.

## 5. Milestones

Each milestone must ship independently testable working functionality in synthetic mode and preserve every earlier journey. Prioritize a complete coach journey over feature breadth.

| Milestone | Delivers | Exit criteria | Key requirements |
|---|---|---|---|
| **M1 — Scaffold and shared contracts** | Monorepo scaffold, `WorkspaceSpec` v1 Pydantic models, registry interfaces, API envelopes/errors, SQLite migrations, app shell, CI, Compose. | §3 acceptance passes; invalid specs return typed issues; empty registries render explicit unavailable states. | `FR-CORE-001`–`003`, `FR-CORE-006`, `NFR-SECURITY-001` |
| **M2 — First end-to-end analytical workspace** | LoL Opponent Pick & Ban Explorer in synthetic mode: metric `lol.draft.observed-counts.v1`, deterministic query, chart/table components, opponent filter, Evidence DNA drawer, save/reopen. | Synthetic counts are deterministic; filters update results and evidence; missing/partial states are explicit; workspace reopens with AI disabled. | `FR-LOL-001`, `FR-CORE-004`–`005`, `FR-EVIDENCE-001`, `NFR-CORRECTNESS-001` |
| **M3 — League of Legends scouting** | Additional registered LoL views only where `DATA_SPEC.md` capabilities pass validation; real-data mode enabled only after the §6 gate. | Each capability has eligibility/exclusion tests and Evidence DNA; unverified capabilities stay unavailable. | `FR-LOL-001`–`004`, `FR-DATA-001`–`002` |
| **M4 — Fearless Draft Lab** | Deterministic draft rules engine with an owner-approved, versioned rules profile and champion catalog; scenario branching and comparison; coach-entered pools. | Rule validation is reproducible and cites its profile; no win probabilities; works without historical pools. | `FR-LOL-005`–`011` |
| **M5 — Braid Studio and AI generation** | Provider-neutral AI adapter, capability-aware candidate spec generation, validation-before-preview, editing, save. | Generated specs pass the same validator; unsupported requests are reported; provider failure or AI-off leaves the product usable; no GRID records reach the provider. | `FR-STUDIO-001`–`006`, `FR-AI-001`–`002` |
| **M6 — VALORANT on the shared engine** | One VALORANT workspace (map performance) using the same registries and renderer, subject to data validation. | No VALORANT-specific copy of shared engines; unavailable capabilities are labeled. | `FR-VAL-001` |
| **M7 — Match preparation and Coach Brief** | Preparation session, linked workspaces, saved findings, editable Coach Brief with evidence classifications. | AI interpretations labeled; coach notes distinct from observed evidence; works without AI. | `FR-COACH-001`–`003` |
| **M8 — Integration, performance, deployment, demonstration** | Performance measurement, judge-accessible deployment, reproducible setup, demo script. | Proposed targets in `NFR-PERFORMANCE-001` measured and reported honestly; security/license review complete; demo shows only permitted outputs. | `NFR-PERFORMANCE-001`, `NFR-GOVERNANCE-001` |

## 6. Real-data gate

`MATCHBRAID_DATA_MODE=grid` and any GRID-backed metric remain disabled until all of the following are recorded:

1. The owner has locally resolved the Phase 2B feed diagnostics listed in [`DATA_SPEC.md`](DATA_SPEC.md) (full-state payload, sequence continuity, draft-to-game attribution, feed/metadata session identity, `draftActions` semantics) against official documentation and authorized records.
2. The bounded validation passes for one series, then for three series, with only reviewed safe summaries shared with AI tools.
3. The metric's eligibility, completeness, and exclusion policy is approved and a small manual reconciliation is complete.
4. The current GRID license period and authorization are rechecked.

Never weaken validation, enlarge the sample, or relabel synthetic output to bypass the gate.

## 7. Working rules

- Follow [`AGENTS.md`](../AGENTS.md) and the `.junie/` rules; implement only approved requirements.
- Add or update automated tests with every functional change; run them before reporting completion.
- Keep game-specific code behind registered contracts; extend shared components rather than duplicating them.
- Inspect staged paths before any authorized commit; never stage restricted data, `.env` files, or local AI session history.
