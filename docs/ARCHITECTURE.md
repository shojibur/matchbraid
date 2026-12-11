# MatchBraid Application Architecture

**Status:** Architecture baseline approved for M1; M1 (scaffold and shared contracts) and M2 (first end-to-end analytical workspace, synthetic data only) are implemented. It translates the Phase 1 product direction into module boundaries and contracts, but does not approve unreviewed product behavior or establish data capability; later milestones need their own approval. The bounded Phase 2B metadata inventory passed; the one-feed validation failed schema/reconciliation checks, so real GRID-backed execution remains gated. See [`DATA_SPEC.md`](DATA_SPEC.md) and [`DATA_GOVERNANCE.md`](DATA_GOVERNANCE.md).

## 1. Architectural goals and constraints

- Provide one reusable platform for predefined analytical tools, validated templates, and optional AI-generated workspaces.
- Keep shared workspace orchestration separate from game-specific rules, adapters, metrics, and visual semantics.
- Validate all declarative input before execution; run registered deterministic operations only, never generated source or unrestricted SQL.
- Keep saved workspaces and deterministic tools usable when runtime AI is disabled or unavailable.
- Preserve evidence lineage, missing-data behavior, dataset/calculation versions, and safe local handling of restricted data.
- Start as a modular monolith and monorepo. Add no microservices, Kubernetes, Redis, vector database, or independent game engines without a demonstrated requirement.
- Keep GRID source files external and read-only; keep derived analytical storage outside the public repository and outside AI context. Use synthetic fixtures in public tests.

The Phase 1 product and requirements specifications remain drafts for owner approval. Architecture decisions below are the proposed Phase 3 baseline; exact behavior must remain traceable to [`REQUIREMENTS.md`](REQUIREMENTS.md).

## 2. Shared execution pipeline

```text
Predefined tool ─┐
Template ────────┼─> WorkspaceSpec ─> validator ─> capability/metric registries
Coach intent ─> optional AI compiler ┘                         │
                                                               v
                    renderer <─ Evidence DNA <─ deterministic query execution
```

The three entry paths converge before validation and share the same registries, query interface, evidence contract, filters, renderer, and persistence. The AI compiler can propose a candidate `WorkspaceSpec`; it cannot bypass validation, execute queries, or make an unsupported capability appear available. Predefined tools and templates require no AI service. A saved workspace is revalidated against current registry and data status when opened, and remains usable without the AI provider.

`WorkspaceValidation.status` is the overall policy result; each component's `status` reports readiness, while its server-computed `executable` flag is the execution authorization. Under `require_all`, a workspace with any unsatisfied requirement is `unavailable` and no component is executable, even if some components are individually available. Under `allow_partial`, only individually available components are executable when the workspace is `partial`; `invalid` workspaces contain no executable components. `POST /queries` revalidates the persisted spec against current server state and enforces `executable_instance_ids` independently of the frontend or any client-supplied validation.

| Entry path | Produces | Additional constraint |
|---|---|---|
| Predefined tool | Registered, versioned `WorkspaceSpec` | Ships with the application; capability status is checked before it opens. |
| Template | The same spec after validated parameter substitution | Template declares game, purpose, capabilities, configurable parameters, and evidence expectations. |
| AI-generated workspace | A draft instance of the same spec | Receives intent and approved registry descriptions only; user reviews the candidate before save or execution. |

## 3. Module boundaries and dependency direction

The initial monorepo should use one deployable application with explicit internal packages. API routing is an adapter, not the location of analytical logic. Shared modules must not import game-specific implementations; game adapters register typed capabilities with the shared platform.

| Module | Responsibility | Must not own |
|---|---|---|
| `api` | FastAPI composition root, versioned routes, request/response models, error mapping, and dependency wiring. | Metric calculations, direct filesystem traversal from a request, or raw source responses. |
| `sources` | Configured source locations, authorization-attestation checks, source version/digest provenance, path containment, and read-only access. | Product workspace state or data authorization decisions inferred from file presence. |
| `ingestion` | Metadata-first discovery, bounded streaming, line decoding, resource limits, idempotency, and ingest-run status. | Game-specific meaning or whole-corpus decompression. |
| `adapters/lol` and `adapters/valorant` | Game-specific source mapping and validated records for that game's documented semantics. | Shared workspace lifecycle or implicit cross-game assumptions. Unverified event mapping remains disabled. |
| `reconciliation` | Session/game state reconstruction, duplicate/reversal/restart handling, eligibility, and explicit exclusion reasons. | Treating partial-state omissions as deletions or guessing undocumented semantics. |
| `analytics` | Analytical storage boundary, typed query plans, deterministic engine, and result materialization. | Arbitrary caller SQL, raw database access from UI, or AI-authored calculations. |
| `registries` | Versioned metric, capability, component, template, and supported-interaction definitions. | Dynamic import or execution from untrusted spec values. |
| `evidence` | Evidence DNA records, classification, filters, eligibility/exclusions, calculation metadata, and authorized source-reference resolution. | Raw event payloads in public APIs or fabricated sample/provenance fields. |
| `workspaces` | Workspace validation, versioning, CRUD, search, template instantiation, and migration policy. | Analytical records inside `WorkspaceSpec`. |
| `renderer` (web) | Shared shell, validated canvas, registered components, interactions, and data states. | Metric calculations or game-specific reinterpretation of results. |
| `draft_rules/lol` | Explicitly versioned deterministic draft constraints and scenario operations. | Historical capability assumptions, implicit universal rules, or win-probability output. |
| `ai/providers` | Provider-neutral structured-output request, usage control, timeout/error mapping, and provider selection. | GRID record access, query execution, or persistence authority. |
| `coaching` | Match preparation, Coach Brief, Strategy Playbook, and coach-authored findings/notes. | Relabeling coach notes or AI interpretation as observed events. |

Dependency direction: HTTP/UI adapters call application services; services depend on typed registries and domain contracts; storage and source adapters implement narrow interfaces. Game-specific code depends on shared contracts, never vice versa. A new component or metric must register through these contracts rather than fork a dashboard or query engine.

## 4. Data flow and trust boundaries

1. A source manager discovers approved external paths and records the source checkout revision and file digests locally. It does not copy files into the repository.
2. Ingestion reads metadata first, streams compressed feeds within byte/event/time limits, and records categorized failures without printing records.
3. A game adapter validates documented fields. Reconciliation applies only verified session, game, partial-state, reversal, and restart semantics; unresolved records are quarantined with reasons.
4. Eligible normalized records are written to local analytical storage. Only validated aggregate/query output crosses into a workspace response.
5. A metric registry entry supplies a deterministic operation, parameter schema, game, version, required data capabilities, and evidence policy. The query service builds parameterized engine operations from the registered entry.
6. Evidence DNA connects the result to its local dataset version, calculation version, filters, eligibility/exclusions, and permitted source references. It never substitutes a summary for missing evidence.
7. Workspace rendering handles ready, partial, unavailable, invalid, loading, empty, and error states distinctly; no fabricated value fills a gap.

| Store / boundary | Contents | Location and restrictions |
|---|---|---|
| Original GRID source | Proprietary feeds, indexes, and supplements | External authorized checkout; read-only to the application; never committed, uploaded, or sent to external AI. |
| Analytics store | Reconciled/derived local tables and Parquet partitions | Separate configured local analytics directory outside the repository; local DuckDB access; license/retention bound; never exposed as a file download or raw-table API. |
| Application store | Workspace specs/versions, preferences, templates, coach-authored artifacts, and safe run metadata | SQLite via versioned migrations; ignored local state during development and a protected deployment volume when deployed. Do not store raw source records here. |
| Public synthetic fixtures | Independently authored records and expected behavior | Version-controlled test fixtures, explicitly synthetic and not copied/derived from GRID. |
| AI provider boundary | User intent, schema, approved capability descriptions, and synthetic examples | Provider-neutral adapter; no raw or reconstructable GRID records or restricted analytical extracts under MatchBraid policy. |

Use and retention are separate. Use: when the license period or authorization ends, the application must stop using GRID data and GRID-derived stores (derived data may carry the same restrictions) unless fresh written permission establishes otherwise. Retention: the license requires stopping unauthorized use, not automatic deletion; delete source or derived data only when the licensor requires it or the owner decides to. A local demo is not permission to weaken controls.

## 5. Initial API contract

Use a versioned prefix `/api/v1`. Pydantic models are the backend request/response authority; FastAPI-generated OpenAPI is the published HTTP contract. Generate or validate TypeScript client types from OpenAPI rather than hand-maintaining a second set of API types. Contract changes require explicit versioning or compatible additive evolution.

Success response envelope:

```json
{
  "data": {},
  "meta": {"request_id": "opaque-request-reference"}
}
```

Error response envelope:

```json
{
  "error": {
    "code": "CAPABILITY_UNAVAILABLE",
    "message": "The requested capability is not available for this dataset.",
    "retryable": false,
    "field_path": null
  },
  "meta": {"request_id": "opaque-request-reference"}
}
```

Do not include exception text, local filesystem paths, credentials, source payloads, or restricted identifiers in API errors/logs. Field paths and capability codes must come from validated contracts, not raw source values. Status codes: `400` malformed request or disallowed Host, `403` disallowed state-changing Origin in local mode or approved authorization policy, `404` unknown app resource, `409` version/conflict, `422` schema/parameter validation, `503` unavailable provider/service, and `500` generic internal error with a request reference only.

| Contract | Request | Response and behavior |
|---|---|---|
| `GET /games` | None | Registered game IDs and availability labels. |
| `GET /teams` | `game`, optional bounded cursor and page size | Page of permitted team selector labels/opaque IDs for a supported game; no raw metadata rows. |
| `GET /datasets/status` | `game` | Dataset revision/status, processed/eligible coverage only where authorized, capability coverage, and categorized integrity issues; no source rows or file downloads. |
| `GET /capabilities` | `game` | Registered capability IDs, version, required data, support status, and limitation categories. |
| `GET /metrics` | `game`, optional cursor/page size | Registered metric IDs/versions, parameter schemas, and evidence contracts. |
| `POST /workspaces/validate` | A `WorkspaceSpec` and optional context | `WorkspaceValidation` with `ready`, `partial`, `unavailable`, or `invalid`; spec digest; registry/data versions; typed field/capability issues. Validation never runs an analytical query. |
| `POST /queries` | Implemented (M2): `workspace_id`, `revision`, `spec_digest`, `instance_id`, and `filters` keyed by shared `filter_id` (omitted = spec default, `null` = all). No cursor yet. | Loads the persisted workspace; `409 WORKSPACE_STALE` if revision or digest differ; revalidates and requires the instance in `executable_instance_ids` (`422 COMPONENT_NOT_EXECUTABLE`); filter IDs must be in the component's scope and values must be dataset options (`422 FILTER_INVALID`); otherwise `422 METRIC_NOT_IMPLEMENTED` or `EVIDENCE_POLICY_UNSATISFIED`. Returns the typed metric result, applied filters, versions, and `evidence_ref`. Unknown request fields (SQL, validation, metric IDs) are rejected. No raw event endpoint. |
| `GET /filter-options` | Implemented (M2): optional `game` | Valid shared-filter values per filter kind, read from the loaded dataset, plus dataset status/version. |
| `GET /evidence/{evidence_ref}` | Opaque application evidence reference | Metric definition/calculation, filters, eligible and excluded categories/reasons, sample boundary, versions, authorized source references, and limitations; raw event contents are not returned. M2: the `ev_` reference digests the exact execution context; records live in a bounded in-memory store (512) and expire on restart (`404 EVIDENCE_NOT_FOUND`; re-run the query). |
| `GET/POST /workspaces`, `GET/PUT/DELETE /workspaces/{id}` | Typed list filters or a validated spec/version | CRUD for application state; deletion/archival behavior follows the approved retention policy; optimistic version conflict uses `409`. |
| `POST /templates/{template_id}/instantiate` | Template ID, typed parameters, optional title | Instantiated candidate `WorkspaceSpec`, then normal validation; no parallel template renderer. |
| `POST /studio/generate` | Intent, game/context, supported response budget | Candidate `WorkspaceSpec`, validation status, and unsupported/clarification categories; provider failure is explicit; it does not execute queries or save without user confirmation. |

Only resource/catalog listing and evidence lists use pagination. Use opaque cursors with a bounded `page_size` (initial proposal: 1–100); do not paginate by exposing internal SQL offsets. Aggregate result page bounds are metric-specific and validated. Missing datasets/capabilities return explicit status and empty/null values with reasons, never a plausible-looking zero. Dataset status must separate `not_configured`, `not_authorized`, `processing`, `partial`, `ready`, and `error`; exact exposure and auth behavior require product approval.

## 6. Persistence and versioning boundaries

- `WorkspaceSpec.schema_version` identifies the authored contract. Each saved meaningful version has an application workspace ID, revision, created/updated timestamp, and content digest; exact ownership/sharing is pending approval.
- `WorkspaceValidation` is a computed result bound to the spec digest, registry versions, and dataset version. Recompute on open or when any input version changes; stale validation cannot authorize execution.
- M1 stores the current workspace revision and applies optimistic revision checks; immutable full revision history is deferred until a product workflow requires it.
- `EvidenceRecord` is bound to an execution ID and stores the safe provenance needed to reproduce/audit an aggregate. Source locators remain protected local references, not embedded raw records.
- SQLite stores app state, not the analytic corpus. Apply ordered migrations; migration failure must preserve a recoverable prior database or backup.
- DuckDB is a local query engine over managed Parquet/normalized tables; no user SQL is accepted. Query plans are created only from registry operations and parameterized filters. M2 uses an in-memory DuckDB connection (external file access disabled) loaded at startup from the synthetic fixture after the eligibility policy runs; only `RegisteredQuery` constants with bound parameters execute, and no analytical database file is written.
- Source files and external analytical stores remain separate from application-state backups and public application assets.
- Synthetic mode is explicit in the dataset status and Evidence DNA. Synthetic records are never represented as live GRID observations.

No production SQL schema, normalized event model, session reducer, or GRID field mapping is finalized by this document. Those contracts require the unresolved Phase 2B feed questions to be answered and owner approval.

## 7. Runtime AI, security, and failure handling

The provider interface accepts structured intent, the WorkspaceSpec schema, approved component/metric/capability descriptions, and independently authored synthetic examples. Provider/model is configured out of band; credentials are secret-managed. Enforce request size, rate/usage budgets, timeouts, structured response parsing, and validation before preview. AI-off mode still serves predefined tools, templates, saved workspaces, deterministic queries, and coaching artifacts.

| Failure/state | Required behavior |
|---|---|
| Dataset absent, unauthorized, or expired | Report unavailable/blocked; do not query or create synthetic-looking production output. |
| Partial/invalid records or unresolved semantics | Exclude or quarantine with categorized reasons; mark partial/unavailable and expose limitations in Evidence DNA. |
| Invalid/unsupported WorkspaceSpec | Return field/capability issues before execution; allow correction, never silently substitute. |
| Query, storage, or migration failure | Return typed error and safe request ID; preserve previous saved workspace/version. |
| AI disabled, timeout, malformed output, or unsupported request | Preserve existing workspace state; offer manual tool/template path or clarification. |
| Component error/empty/no matches/insufficient sample | Render explicit non-color-only state and keep filters/evidence scope clear; never invent metrics. |

Use least privilege for file access, local state permissions, provider credentials, and deployment. In unauthenticated local mode, reject Host headers that do not identify a loopback address and reject state-changing requests with an Origin outside the same origin or explicitly configured loopback origins; requests without Origin remain usable for non-browser clients unless Fetch Metadata identifies them as cross-site. CORS controls response visibility, not request authorization. Docker's reverse proxy must preserve the incoming Host and port. No unrestricted shell, plugin code loading, generated SQL, or direct DB connection is exposed to a user or provider. Logs are structured and redact credentials, raw event values, source IDs, and restricted report details. `gitignore` and `.aiignore` are defense in depth, not security boundaries.

## 8. Runtime and dependency baseline

The installed local runtimes are Python `3.13.5`, Node.js `26.13.1`, `uv` `0.13.9`, `pnpm` `11.22.0`, and Docker Compose `5.5.0` (Apple Silicon). Do not upgrade global tools. M1 installed only what it uses. Versions locked on 2026-12-10 in `backend/uv.lock`, `frontend/pnpm-lock.yaml`, and `e2e/pnpm-lock.yaml`:

| Area | Locked in M1 |
|---|---|
| Backend | FastAPI `0.166.0` (Starlette `1.10.0`), Pydantic `2.14.4`, Uvicorn `0.56.0` (`standard`), SQLAlchemy `2.1.10`, Alembic `1.20.1`, DuckDB `2.0.1` (added in M2; arm64 macOS and Linux container wheels verified); dev: pytest `9.2.0`, HTTPX `0.29.0`, Ruff `0.17.6`, mypy `2.4.1`. |
| Frontend | Vue `3.5.47`, Vue Router `5.6.1`, Pinia `4.1.0`, Vite `8.4.2`, `@vitejs/plugin-vue` `6.1.1`, TypeScript `6.0.3`, `vue-tsc` `3.4.1`, Tailwind CSS and `@tailwindcss/vite` `4.3.5`, shadcn-vue components on Reka UI `2.12.0` with the shadcn `cn` helper `0.5.2` and `@vueuse/core` `15.1.0`, `@lucide/vue` `1.89.0`, Fontsource Inter/JetBrains Mono `5.3.1`. |
| Contract, lint, tests | `openapi-typescript` `7.13.0`, `openapi-fetch` `0.17.0`; ESLint `10.16.0`, `eslint-plugin-vue` `10.13.0`, `typescript-eslint` `8.75.0`; Vitest `5.1.2`, `@vue/test-utils` `2.6.0`, jsdom `31.0.1`; Playwright `1.65.2` (Chromium). |
| Deferred until a milestone needs them | PyArrow and zstandard (real-data ingestion/Parquet); Apache ECharts and `vue-echarts` (M2's count distribution is an accessible HTML bar list with visible values plus a table alternative and needs no charting library); Grid Layout Plus (editable layout). The proposal below remains their candidate baseline. |

Deviations: `@vitejs/plugin-vue` `6.1.1` and `vue-tsc` `3.4.1` replace `6.0.9` and `3.3.11` as the current stable releases at install time, with the same Vite/TypeScript support ranges. `openapi-typescript` 7.13 declares a TypeScript 5 peer, so a scoped pnpm peer rule allows TypeScript 6, and CI regenerates the types to prove it still works. Container images: `python:3.13-slim`, `node:26-alpine` (build stage), `nginxinc/nginx-unprivileged:1.29-alpine`; all are multi-arch including `arm64`.

Original Phase 3 proposal (availability and resolution checks only):

| Area | Proposed stable baseline |
|---|---|
| Frontend runtime/build | Vue `3.5.47`, Vite `8.4.2`, `@vitejs/plugin-vue` `6.0.9`, TypeScript `6.0.3`, `vue-tsc` `3.3.11`. |
| UI/state | Tailwind CSS and `@tailwindcss/vite` `4.3.5`; shadcn-vue CLI `2.9.0` with Reka UI `2.12.0` where required; Pinia `4.1.0`. Treat generated shadcn-vue components as reviewed project source, not a second application framework. |
| Visualization/layout | Apache ECharts `6.1.0`, `vue-echarts` `8.3.2`, Grid Layout Plus `1.1.1`. |
| Frontend tests | Vitest `5.1.2`, Playwright `1.65.2`. |
| Backend/runtime | Python `3.13`; FastAPI `0.166.0`, Pydantic `2.14.4`, Uvicorn `0.56.0`, SQLAlchemy `2.1.10`, Alembic `1.20.1`. |
| Analytics/data | DuckDB `2.0.1`, PyArrow `26.0.1`, zstandard `0.26.0`. |
| Backend tests/quality | pytest `9.2.0`, HTTPX `0.29.0`, Ruff `0.17.6`, mypy `2.4.1`. |
| Application persistence | SQLite supplied by the Python runtime; schema changes via Alembic migrations. |

The Python exact pins resolved together via `uv pip compile` targeting Python `3.13`; this was metadata resolution only (`--no-cache`), not installation. npm package availability was checked without installation. Registry metadata confirms Vite 8 and Vue plugin 6 support Node `^20.19.0 || >=22.12.0`, which includes the installed Node 26; Vitest 5 supports Vite 8 and Node `>=26.0.0`; `vue-echarts` 8.3 accepts Vue 3.3+ and ECharts 6; `vue-tsc` 3.3 accepts TypeScript `>=5`. PyArrow's official compatibility table includes Python 3.13. This does not substitute for M1 lockfile resolution, native-wheel/build checks on the target machine, type checking, or end-to-end smoke tests; do not treat the baseline as verified until those checks pass. Audit all third-party licenses before distribution.

## 9. First production vertical slice: LoL opponent pick/ban explorer

Build the first UI/query path in synthetic mode while the real-data adapter remains disabled. Enable any GRID-backed mode only after owner-local reconciliation proves source compatibility and the metric's eligibility/completeness policy is approved.

1. Freeze a typed source-adapter interface and ingestion-run result; do not copy undocumented field mappings from the failed feed attempt.
2. Implement LoL series/game eligibility and exclusion records using the documented metadata contract. Test title scoping, external path containment, valid/invalid/multiple sessions, and idempotent ingest with synthetic data.
3. Register `lol.draft.observed-counts.v1` for explicit observed pick and ban counts, separately labeled. Defer rates, role/proficiency, win probabilities, and patch/side context until their denominators and joins are validated.
4. Implement a deterministic query over an injected synthetic analytical store; filters must update both result and Evidence DNA scope.
5. Define one v1 `WorkspaceSpec` fixture and registry-backed validator; use the same path for the predefined explorer and a template instance.
6. Build reusable chart/table components for count visualization, sample/coverage state, and accessible details; no game-specific duplicate chart implementation.
7. Implement Evidence DNA drawer with calculation, sample scope, synthetic source references, exclusions, version, and limitations.
8. Add automated Python, Vue, API-contract, and browser tests using synthetic fixtures only. Provide a separate owner-local validation procedure that emits no raw data to AI.

Acceptance for the synthetic slice: deterministic counts under identical inputs; invalid/unknown workspace and metric rejected; opponent/context filters propagate to query and evidence; missing/partial data has explicit states; evidence references resolve; saved workspace reopens with AI disabled. Production-data acceptance additionally requires successful authorized local reconciliation and manual review, not merely a green synthetic suite.

## 10. Decision gates and traceability

This baseline primarily supports `FR-CORE-001`–`FR-CORE-007`, `FR-WORKSPACE-001`–`FR-WORKSPACE-004`, `FR-STUDIO-001`–`FR-STUDIO-006`, `FR-TEMPLATE-001`–`FR-TEMPLATE-002`, `FR-DATA-001`–`FR-DATA-002`, `FR-AI-001`–`FR-AI-004`, `FR-EVIDENCE-001`–`FR-EVIDENCE-004`, and `NFR-CORRECTNESS-001`, `NFR-SECURITY-001`, `NFR-PERFORMANCE-001`, `NFR-ERROR-001`, and `NFR-GOVERNANCE-001`. Game-specific requirements remain provisional as identified in `DATA_SPEC.md`.

Approved for M1: single-user local application; no authentication in isolated local mode, with every unauthenticated service (including Docker host ports) bound to loopback; local workspace ownership; SQLite with versioned migrations; workspaces retained until explicitly deleted, with permanent deletion; runtime AI disabled by default; synthetic mode by default; GRID mode hard-disabled until the real-data gate passes; no organizations, collaboration, or advanced permissions. Still open: real-feed schema/state/reversal/session reconciliation, authoritative tournament rules and champion catalog, permitted export behavior, dataset/evidence version identifiers, deployment/judge access, legal post-period handling beyond the use/retention rule above, and dependency license review. The modular monolith and contracts do not answer those product/legal decisions.