# MatchBraid Development Plan

**Status:** M1 and M2 are implemented and verified locally in synthetic mode (see [§4](#4-testing-and-ci) for results). The layout below is the actual repository. Modules listed under *planned* are created only when a milestone gives them a real responsibility. Architecture and contracts: [`ARCHITECTURE.md`](ARCHITECTURE.md), [`WORKSPACE_SPEC.md`](WORKSPACE_SPEC.md).

## 1. Repository layout

One monorepo and one modular-monolith application. `tools/grid_validation/` stays the isolated Phase 2B discovery utility; application code never imports it.

```text
matchbraid/
├── backend/                       # uv project, Python 3.13 (pyproject.toml, uv.lock, Dockerfile)
│   ├── src/matchbraid/
│   │   ├── main.py                # app factory, lifespan, entry points (matchbraid-api, matchbraid-openapi)
│   │   ├── config.py              # environment validation (synthetic only, AI disabled by default, loopback, DB location)
│   │   ├── db.py                  # SQLite engine and Alembic upgrade/readiness
│   │   ├── observability.py       # structured JSON logging (allowlisted fields)
│   │   ├── registries.py          # games, capabilities, metrics, components, filters, interactions
│   │   ├── api/                   # /api/v1 routes (catalog/workspaces; query_routes: queries, evidence, filter options), envelopes, middleware
│   │   ├── analytics/             # in-memory DuckDB store, shared draft + metadata-usage metrics, metric bindings, Evidence DNA, offline GRID loaders
│   │   ├── draft_rules/           # deterministic FST 2025 Fearless planner, scenario codecs, comparison, synthetic catalog
│   │   ├── preparation/           # persistent sessions, workspace links, saved evidence snapshots, Coach Brief
│   │   ├── studio/                # provider-neutral manifest, OpenAI adapter, generation service, deterministic test provider
│   │   ├── migrations/            # Alembic environment and versioned migrations
│   │   └── workspaces/            # WorkspaceSpec v1, validation, SQLite store, predefined_tools/*.json
│   └── tests/                     # unit/, contract/, integration/, fixtures/synthetic/*.json
├── frontend/                      # Vite + Vue 3 + TypeScript strict (package.json, pnpm-lock.yaml, Dockerfile, nginx.conf)
│   ├── openapi.json               # exported backend contract (generated, committed)
│   ├── src/
│   │   ├── api/                   # schema.d.ts generated from openapi.json; typed client and error normalization
│   │   ├── analytics/             # useWorkspaceQueries: authorized requery, stale-response protection, filter state
│   │   ├── components/            # shell, headers, state components, DataQualityIndicator; analytics/ = filter bar, chart, table, evidence drawer; ui/ = shadcn-vue source
│   │   ├── renderer/              # WorkspaceCanvas, ComponentContainer, renderer registry
│   │   ├── stores/                # Pinia: transient UI state and API connection status only
│   │   ├── composables/           # per-view async server data
│   │   └── views/                 # Command Center, workspace view, not-found
│   └── tests/                     # Vitest component, client, renderer, and state tests
├── e2e/                           # Playwright journeys against the real backend and production build
├── tools/grid_validation/         # owner-local discovery, gated normalized draft export; never imported by the application
├── compose.yaml                   # synthetic stack, host ports on 127.0.0.1 only
└── .github/workflows/ci.yml       # synthetic-only CI
```

Planned, not created yet: `sources`, `ingestion`, `adapters/{lol,valorant}`, `reconciliation` (real-data work, M3), `draft_rules/lol` (M4), `ai/providers` (M5), `coaching` (M7), and frontend `games/`.

Synthetic fixture files must use `.json` or in-test data: the repository ignores `*.jsonl`, `*.zst`, `*.parquet`, `*.sqlite`, and `*.duckdb` as restricted-data safeguards. Do not add Git exceptions for those formats.

## 2. Local configuration and data locations

All settings are non-secret and documented with defaults in [`.env.example`](../.env.example). The backend validates them at startup and refuses to start with a category-only message (exit code 2) on any rejected value.

| Setting | Default | Rule |
|---|---|---|
| `MATCHBRAID_DATA_MODE` | `synthetic` | `grid` is rejected (`GRID_MODE_DISABLED`) until the real-data gate in §6 passes. |
| `MATCHBRAID_AI_PROVIDER` | `disabled` | `openai` enables the server-side structured-output provider and requires `MATCHBRAID_AI_API_KEY`. `test` is a deterministic provider allowed only with `MATCHBRAID_ALLOW_TEST_PROVIDER=true` for automated tests; it is not for production. |
| `MATCHBRAID_AI_API_KEY` | unset | Server-side OpenAI key only; never returned by the API, logged, or sent in prompts. Required when `MATCHBRAID_AI_PROVIDER=openai`. |
| `MATCHBRAID_AI_MODEL` | `gpt-4o-mini` | Bounded model identifier used only by the OpenAI provider. |
| `MATCHBRAID_AI_TIMEOUT_SECONDS` / `MATCHBRAID_AI_MAX_OUTPUT_TOKENS` / `MATCHBRAID_AI_MAX_OUTPUT_BYTES` / `MATCHBRAID_AI_MAX_INTENT_CHARS` | `20` / `4096` / `262144` / `4000` | Bounded provider timeout, output size, and intent size. There are no automatic retries or provider fallbacks. |
| `MATCHBRAID_AI_SESSION_MAX_REQUESTS` / `MATCHBRAID_AI_SESSION_MAX_TOKENS` | `20` / `50000` | In-memory per-session request and token caps; these are cost guards, not billing records, and reset on restart. |
| `MATCHBRAID_API_HOST` / `MATCHBRAID_API_PORT` | `127.0.0.1` / `8000` | Loopback only. Containers may bind `0.0.0.0` only with `MATCHBRAID_BIND_ALL_INTERFACES=true`, behind a loopback-only host port. |
| `MATCHBRAID_APP_DB` | `.local/app/matchbraid.sqlite` | Relative paths resolve from the repository root. Inside the repository the file must be under the ignored `.local/`; directory `0700`, file `0600`. |
| `MATCHBRAID_CORS_ORIGINS` | `http://127.0.0.1:5173,http://localhost:5173` | Loopback `http` origins only. |
| `MATCHBRAID_WEB_PORT` / `MATCHBRAID_API_URL` | `5173` / `http://127.0.0.1:8000` | Vite dev/preview port and `/api` proxy target. |
| `STL_DATA_DIR` | `../stl-hackathon-2026-grid-starter` | Used only by `tools/grid_validation`; never read by the application or mounted in Docker. |
| `MATCHBRAID_ANALYTICS_DIR` | not used yet | M2 keeps its synthetic analytical store in memory. A future external derived DuckDB/Parquet store must never be inside the repository or AI context. |

## 3. Running the application

Prerequisites (already installed locally; do not upgrade globally): Python 3.13, `uv` 0.13.9, Node.js ≥ 22.12 (26 used), `pnpm` 11.22.0, and Docker for the container stack.

```sh
# Backend: http://127.0.0.1:8000 (OpenAPI docs at /api/docs)
cd backend && uv sync --frozen && uv run --frozen matchbraid-api

# Frontend dev server: http://127.0.0.1:5173 (proxies /api to the backend)
cd frontend && pnpm install --frozen-lockfile && pnpm dev

# Whole stack in containers: http://127.0.0.1:8080 (API also on 127.0.0.1:8000)
docker compose up -d --build --wait
docker compose down        # keeps the app-state volume; add -v to delete saved workspaces
```

After any API model change, regenerate the frontend contract with `pnpm gen:api:backend` in `frontend/`. CI fails if `openapi.json` or `src/api/schema.d.ts` is stale.

## 4. Testing and CI

| Layer | Command | Scope |
|---|---|---|
| Backend | `cd backend && uv run --frozen pytest -q` | Config/security, registries, WorkspaceSpec validation, API contract, persistence, migrations, restart reopen. |
| Backend quality | `uv run --frozen ruff check . && uv run --frozen ruff format --check . && uv run --frozen mypy` | Lint, format, strict typing. |
| Frontend | `cd frontend && pnpm lint && pnpm typecheck && pnpm test && pnpm build` | ESLint, `vue-tsc` strict, Vitest (components, client, renderer, stores, Command Center), production build. |
| End-to-end | `cd e2e && pnpm install --frozen-lockfile && pnpm exec playwright install chromium && pnpm test` | Starts the real backend (throwaway DB in `.local/e2e/`) and the production build; synthetic status, AI-disabled operation, create/save/reopen, invalid-spec rejection, the pick/ban explorer (filters, Evidence DNA, save filters, reopen, reset), loopback-only requests. |
| Discovery utility | `python3 -m unittest discover -s tools/grid_validation/tests -t .` | Synthetic metadata gate, attestation, and adapter tests (81). |
| Metadata-only local gate | `python3 -m tools.grid_validation metadata-validate --data-dir <external GRID checkout> --report-mode safe-summary-only --confirm-data-authorization` | Reads the five documented CSVs only; never opens compressed event feeds. It separates dataset blockers, isolated game exclusions, and informational duplicate collapse. |
| Owner policy attestation | `python3 -m tools.grid_validation metadata-attest --data-dir <external GRID checkout> --report <reviewed external restricted-report.json> --output <new external attestation.json> --reviewer <name> --confirm-review` | Run only after local review of every exclusion. Then pass `--policy-attestation <attestation.json>` to `metadata-validate`; no boolean flag can substitute for the source-bound attestation. |

M1 local results (2026-12-10): backend 120 passed; Ruff, format, and strict mypy clean; frontend 20 passed, with lint, type-check, and production build passing; Playwright 2 passed; discovery utility 37 passed. Docker Compose smoke: both services healthy, ports bound to `127.0.0.1`, a workspace survived an API restart, and `MATCHBRAID_DATA_MODE=grid` exited with code 2.

M2 local results (2026-12-11): backend 183 passed; Ruff, format, and strict mypy clean; frontend 32 passed, with lint, type-check, and production build passing; Playwright 3 passed; discovery utility 37 passed. Docker Compose smoke: both services healthy, a query and its evidence resolved through the proxy, bad Host 400, cross-origin query 403.

M3B local results (2026-12-11): backend 189 passed; Ruff, format, and strict mypy clean; discovery utility 59 passed. The offline normalized export was exercised into the existing DuckDB metric engine on synthetic records only. Frontend/E2E were not rerun because they were untouched.

M4A/M3C local results (2026-12-11): backend 218 passed; discovery utility 76 passed; frontend 44 passed; Playwright 5 passed. Fearless planning and metadata-observed champion usage were added on synthetic data.

M5A local results (2026-12-12): backend 239 passed; frontend 50 passed; Playwright 7 passed. Braid Studio was added behind the disabled-by-default runtime AI boundary; deterministic provider tests only, no paid live AI request.

M4C/M5B local results (2026-12-12): backend 249 passed; frontend 52 passed; Playwright 8 passed. Studio hardening and Fearless scenario branching/comparison were added; Docker Compose built both images healthy and reported runtime AI disabled.

M7A local results (2026-12-12): backend 258 passed; Ruff, format, and strict mypy clean. Added migration `0002` and persistent preparation sessions, workspace links, server-captured evidence snapshots, and Coach Brief APIs. Frontend/E2E/Docker verification is recorded after the preparation UI pass.

M8A local results (2026-12-12): backend 262 passed; Ruff, format, and strict mypy clean; frontend 65 passed across 12 files, with type-check, lint, and production build passing; Playwright 9 passed. Added the explicit `python -m matchbraid.demo` fictional journey and captured browser screenshots under `.local/screenshots/m8a/`. On the local production-preview/headless-Chromium setup, workspace open p95 was 122 ms cold (n=5) and 281 ms warm (n=10), filter refresh p95 33 ms (n=10), and deterministic draft validation p95 7 ms (n=20), all within the proposed targets. These are local synthetic measurements, not representative-data benchmarks.

M3E local results (2026-12-12): backend 270 passed, Ruff/format/mypy clean; discovery utility 83 passed; frontend 65 passed with typecheck/lint/build; Playwright 9 passed. Added the fail-closed `grid_metadata` runtime integration, external activation export command, source-bound attestation revalidation, mode-isolated persistence, and source/presentation finding-instance verification. A synthetic-only owner workflow exercised report → attestation → export → runtime load; real activation remains owner-blocked. Docker Compose was healthy at migration `0003`; the production backend image also served `grid_metadata` from that synthetic fixture with only 2/29 capabilities available and synthetic mode disabled. The documented demo works in the `uv` development environment; at that time the production image lacked TestClient's HTTP transport. M8B later moved the existing pinned `httpx` runtime dependency so the production image can initialize the same demo.

M5C local results (2026-12-12): backend 279 passed, Ruff/format/mypy clean; discovery utility 83 passed; frontend 67 passed with typecheck/lint/build; Playwright 9 passed. Activation exports now carry a deterministic content digest and an eligibility/exclusion ledger checked against the final dataset assessment; regression tests cover modified champion assignments, incorrect ledgers, and eligibility inconsistencies. Metadata-mode labels and deterministic Studio descriptions are mode-aware. Studio's OpenAI schema conversion and non-stop/refusal handling were reviewed against the current official contract, and a five-request synthetic live evaluation suite is ready but was not executed. No paid API request or real GRID activation occurred.

[`ci.yml`](../.github/workflows/ci.yml) runs these jobs plus contract-drift and Compose smoke checks on GitHub-hosted runners. The owner reported that all five jobs passed on GitHub for M1 commit `4cb338a`; M2 changes have not run on GitHub. CI never receives GRID data, restricted reports, or provider credentials; real-data validation remains owner-local. Report passed, failed, skipped, and unexecuted tests separately.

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

1. The owner has locally resolved the Phase 2B feed diagnostics listed in [`DATA_SPEC.md`](DATA_SPEC.md) (state payloads, sequence ordering, draft-to-game attribution, feed/metadata session identity, `draftActions` semantics and event/state reconciliation) against official documentation and authorized records. Parser corrections and safe summaries alone do not satisfy this gate.
2. The bounded validation passes for one series, then for three series, with only reviewed safe summaries shared with AI tools.
3. The metric's eligibility, completeness, and exclusion policy is approved and a small manual reconciliation is complete.
4. The current GRID license period and authorization are rechecked.

Never weaken validation, enlarge the sample, or relabel synthetic output to bypass the gate.

### Metadata-specific activation gate (M3E, separate from event-backed drafts)

The metadata metric has its own gate. Dataset-level structural/identity failures block execution. Reliably isolated game failures exclude only those games and remain in the normalized scope with categorized reasons and Evidence DNA coverage. Identical roster rows are collapsed as informational observations. The gate requires all five CSV schemas and source digests, consistent session/game/team/champion joins, explicit active/inactive participation and five-player completeness policy, no unresolved roster ambiguity, and at least one eligible game.

Only `lol.metadata.observed-champion-usage.v1` may be enabled by this gate, through the existing registry, DuckDB binding, query, filter, WorkspaceSpec, renderer, and Evidence DNA path. Metadata mode loads only the validated export: draft metrics, historical bans, draft order, and event-backed `grid` mode remain unavailable, and the event-backed `draftActions` gate is unchanged. Synthetic fixtures are not loaded in metadata mode, workspaces/preparations are bound to their data mode, and the Studio provider receives the same static capability manifest without analytical records.

**Current status:** the owner attestation has not been issued and the exclusions have not been owner-reconciled, so `MATCHBRAID_DATA_MODE=grid_metadata` is not authorized. Synthetic mode remains the default. The runtime path is implemented and fails closed on missing, stale, mismatched, or malformed activation artifacts.

#### Owner-local reconciliation and activation

Run from the repository root with an authorized external GRID checkout. Keep every report/artifact outside both the repository and GRID checkout, and outside AI-context directories such as `.junie` or `.air`; do not paste restricted contents into AI tools.

1. Produce the review report (use new, nonexistent report/output paths):

   ```bash
   export STL_DATA_DIR=/absolute/path/to/grid-checkout
   export MATCHBRAID_REVIEW_DIR=/absolute/path/outside/review-001
   python3 -m tools.grid_validation metadata-validate \
     --data-dir "$STL_DATA_DIR" \
     --report-mode restricted \
     --report-dir "$MATCHBRAID_REVIEW_DIR" \
     --confirm-data-authorization \
     --min-free-bytes 1073741824
   ```

   The pre-attestation command intentionally exits `1` when the only outstanding gate is owner review. Confirm the safe summary says `validation_status=needs_review` and `restricted_report_written=true`; stop on dataset failures or any other status. Open `$MATCHBRAID_REVIEW_DIR/restricted-report.json` locally. Review every dataset-level issue and every `scoped_games` entry whose `exclusion_reasons` is non-empty; reconcile those exclusions against `usage_records`, `eligible_game_ids`, source metadata, and the active/inactive plus five-player policy. Stop if any exclusion is unexplained or a dataset-level blocker remains. Do not attest from a stale report after any source change.

2. Issue the source-bound attestation only after that review:

   ```bash
   python3 -m tools.grid_validation metadata-attest \
     --data-dir "$STL_DATA_DIR" \
     --report "$MATCHBRAID_REVIEW_DIR/restricted-report.json" \
     --output "$MATCHBRAID_REVIEW_DIR/attestation.json" \
     --reviewer "<owner name>" \
     --confirm-review \
     --confirm-data-authorization
   ```

   The command revalidates the current CSVs and refuses a report whose digests, exclusions, eligible games, usage records, gate version, or policy differ from the current source.

3. Verify the attested gate, then export the runtime dataset (both new output paths must not exist):

   ```bash
   python3 -m tools.grid_validation metadata-validate \
     --data-dir "$STL_DATA_DIR" \
     --report-mode safe-summary-only \
     --policy-attestation "$MATCHBRAID_REVIEW_DIR/attestation.json" \
     --confirm-data-authorization \
     --min-free-bytes 1073741824
   python3 -m tools.grid_validation metadata-export \
     --data-dir "$STL_DATA_DIR" \
     --policy-attestation "$MATCHBRAID_REVIEW_DIR/attestation.json" \
     --output "$MATCHBRAID_REVIEW_DIR/activation.json" \
     --confirm-data-authorization \
     --min-free-bytes 1073741824
   ```

   The verify command must report `validation_status=passed`, `policy_reviewed=true`, and `attestation_verified=true`. Excluded games remain in scope as partial coverage; an export with no eligible game is rejected.

4. Only after those steps, activate explicitly in the owner's local runtime:

   ```bash
   export MATCHBRAID_DATA_MODE=grid_metadata
   export MATCHBRAID_METADATA_EXPORT="$MATCHBRAID_REVIEW_DIR/activation.json"
   export MATCHBRAID_METADATA_ATTESTATION="$MATCHBRAID_REVIEW_DIR/attestation.json"
   cd backend && uv run --frozen matchbraid-api
   ```

The export is a versioned integrity envelope around the adapter's normalized records (not raw CSVs). It carries a deterministic `records_digest` plus the exact eligible-game and excluded-game ledger. The runtime recomputes the digest, rejects modified records or ledger mismatches, and derives eligibility/coverage from the same final dataset assessment used by analytical Evidence DNA. It also rechecks the export/attestation pair, source digests, policy statement, adapter dataset-version binding, and external non-symlink file bounds (64 MiB export, 64 KiB attestation). Regenerate any pre-M5C export; the envelope is required and the older plain-records form is rejected.

### Owner-authorized live Studio evaluation (M5C)

The OpenAI provider uses the current Chat Completions Structured Outputs contract (`json_schema`, `strict`, `max_completion_tokens`, `store=false`). Its schema conversion preserves properties named `title`/`default`, converts single-value `const` schemas to one-item `enum`s, requires all object properties, and rejects non-`stop` completions/refusals. Candidate validation, game consistency, capability gating, sanitized revision payloads, timeout/malformed handling, and per-session request/token limits remain server-side. No raw analytical records are sent.

A five-request synthetic evaluation suite covers usage overview, pick/ban counts, filtered usage, an unsupported historical-bans request, and one follow-up revision. It is a dry-run-tested module, not a CI job. It refuses to run without both explicit owner authorization and the paid-request flag:

```bash
cd backend
export MATCHBRAID_AI_API_KEY="<owner API key>"
export MATCHBRAID_AI_MODEL="gpt-4o-mini"
export MATCHBRAID_LIVE_EVAL_AUTHORIZED=owner-authorized
uv run --frozen python -m matchbraid.studio.live_eval --confirm-paid-api
```

The command forces `MATCHBRAID_DATA_MODE=synthetic`, clears metadata activation paths, uses `MATCHBRAID_AI_PROVIDER=openai`, requires five of the default 20 requests and 50,000 session tokens, and prints a bounded JSON summary. Defaults are `MATCHBRAID_AI_TIMEOUT_SECONDS=20`, `MATCHBRAID_AI_MAX_OUTPUT_TOKENS=4096`, `MATCHBRAID_AI_MAX_OUTPUT_BYTES=262144`, and `MATCHBRAID_AI_MAX_INTENT_CHARS=4000`. It makes five paid requests when authorized; no paid request has been executed.

At the verified 2026-12-12 `gpt-4o-mini` standard rate of $0.15/M input tokens and $0.60/M output tokens, the current manifest (~2.3k tokens per request) gives a typical estimate of roughly **$0.005-0.006** for the suite. A conservative budget using 4,096 output tokens for every request is about **$0.015** plus tokenization/retry variance. The report includes actual token usage and an estimated cost when the model is `gpt-4o-mini`.

### Proposed pick/ban-specific gate (owner approval required)

This proposal does **not** replace the gate above. For `lol.draft.observed-counts.v1`, the draft-relevant conditions are: normalized dataset integrity; metadata/session identity; no sequence regression, conflicting duplicates, unresolved draft game context, or unresolved draft reversals; a full-state payload where required; per-game event-to-final-state identity reconciliation for team, champion, and action type; and an owner-supplied authoritative rules reference for each distinct rules profile. Three eligible series and one authorized edge case are required only after one-series reconciliation passes.

`non_draft_event_semantics_not_assessed` and `non_draft_reversal_not_reduced` may be classified as informational for this metric only when the draft-specific checks above pass and the reversal is not a game rollback (which remains separately blocking). `partial_state_not_reduced`, `draft_actions_element_schema_unresolved`, `draft_event_state_reconciliation_unresolved`, and `draft_completeness_unverified` remain blocking for the current adapter because it relies on partial-state game context and does not yet establish element identity. The owner must approve this classification before the adapter can use it.

## 7. Working rules

- Follow [`AGENTS.md`](../AGENTS.md) and the `.junie/` rules; implement only approved requirements.
- Add or update automated tests with every functional change; run them before reporting completion.
- Keep game-specific code behind registered contracts; extend shared components rather than duplicating them.
- Inspect staged paths before any authorized commit; never stage restricted data, `.env` files, or local AI session history.
