# MatchBraid AI Workflow Showcase

This is an ongoing engineering journal for the Cloud9 × JetBrains Sky's The Limit Hackathon 2026 Best AI-Powered Workflow Story bonus entry. Entries are limited to work that actually happened; no productivity gains, AI contributions, test results, or project outcomes are inferred or invented.

## Project identity

- **Project:** MatchBraid
- **Tagline:** Build your advantage.
- **Purpose:** A generative esports intelligence and coaching platform.
- **Event:** Cloud9 × JetBrains Sky's The Limit Hackathon 2026.
- **Intended category:** Category 2 — League of Legends Macro Scouting & Draft Management System. VALORANT is implemented as secondary game support, not a second category entry.
- **Current phase:** M8B is the release-completion milestone. The product now includes 17 synthetic analytical metrics, 19 predefined workspaces, visual workspace building, optional structured AI assistance, Fearless Draft, VALORANT spatial/tactical/operator analysis, Decision Drills, a Strategy Playbook, and connected preparation/Coach Briefs. M3E prepares the owner-gated metadata-only runtime without activating it; M5C hardens its integrity and prepares, but does not execute, an owner-authorized live Studio evaluation. AI is disabled by default and only deterministic provider tests are verified. Real GRID mode stays disabled, and no metric is validated on real records.

## JetBrains tools and configuration

- **Junie:** Used for repository, documentation, and implementation work: reviewing project files and official guidance, drafting governance and specifications, and implementing and testing the M1 platform foundation and the M2 synthetic pick/ban workspace (see the task log). No analytical result has been produced from real data.
- **PyCharm Pro:** Primary IDE. During M1, PyCharm itself detected `backend/pyproject.toml` and generated `.idea/matchbraid@1.iml` (source root `backend/src`, `.venv` excluded), registering it in `.idea/modules.xml`. That IDE-generated configuration is preserved; it was not written by hand.
- **JetBrains Air:** Intended agent workflow/interface for coordinating coding agents and reviewing changes. No `.air` project configuration or Air development workflow has been verified.

The root `AGENTS.md` is the shared project guidance. The approved Junie structure uses it with `.junie/playbook.md` and `.junie/rules/*.md`; the project intentionally has no `.junie/AGENTS.md`, which would take precedence under the documented discovery order. Existing `.idea` configuration is preserved, while machine-specific workspace state is excluded. No `.air` configuration has been created.

Junie IDE documentation describes `.aiignore` as using Git-ignore-style patterns. Enforcement by the installed Junie/Air configuration has not been verified. Ignore patterns do not prevent terminal or external-file access and are not security controls; keep credentials and restricted data out of agent-accessible locations and prompts.

Tooling references: [Junie guidelines and memory](https://junie.jetbrains.com/docs/guidelines-and-memory.html), [Junie in Air](https://junie.jetbrains.com/docs/junie-in-air.html), and the [Junie IDE plugin](https://junie.jetbrains.com/docs/junie-ide-plugin.html). These documents describe product capabilities and configuration; they do not prove that a particular local workflow or ignore enforcement has been exercised.

## Development methodology

- Follow specification-driven development and implement only approved requirements.
- Inspect existing registries, contracts, tests, and project conventions before changing code.
- Keep one analytical/workspace engine and one shared renderer; add game-specific contracts only where required.
- Treat synthetic data, real data, AI output, and coach-authored content as distinct provenance classes.
- Verify with automated checks, browser journeys, and actual screenshots; report failures and limitations rather than claiming unverified outcomes.
- Keep raw/restricted data, credentials, and local session state out of Git and AI context.

## AI-assisted engineering task log

### 2026-12-13 — M8D interactive esports assets

- **Work:** Extracted the supplied interactive sheets into `frontend/public/assets/matchbraid/interactive/` with brand, team, champion, agent, role, frame, banner, empty-state, and badge assets. Added the MatchBraid logo and favicon, a collapsible branded sidebar, game-themed module banner cards, team emblems for matching synthetic identities, and reusable champion/agent identity components. Fearless now has portrait pick/ban slots, draft slot frames, a searchable champion portrait grid, role icons, lock overlays, and portraits in scenario comparisons. VALORANT agent compositions, filters, spatial inspectors, drills, and tables use explicitly mapped fictional agent portraits; the spatial coordinate system, markers, heatmaps, and region selection are unchanged. Empty states and workflow badges are driven by actual application state.
- **Mappings and limits:** The 80-champion Fearless catalog has 12 explicit portrait mappings with initials/generic fallbacks for the rest. All five synthetic VALORANT agents are mapped; seven extra tactical portraits are unused. Aurora and Basalt use supplied emblems; all other team names use initials without renaming. No official Riot assets were used and no synthetic identity was changed to fit artwork.
- **Validation:** Frontend **67 passed**, typecheck/lint/build clean; Playwright **9 passed**. Manual Chromium checks covered both command centers, collapsed branding, Fearless portraits, champion pools, agent compositions, Utility Explorer, drills, playbook, and mobile layout; no console errors. Updated screenshots are under `docs/screenshots/`. No new automated tests, major dependencies, paid AI requests, or restricted data access.
- **Status:** Interactive visual integration complete; no commit or push performed.

### 2026-12-13 — M8C premium esports visual experience

- **Work:** Integrated the supplied generated decorative artwork under `frontend/public/assets/matchbraid/` and added reusable hero/backdrop treatments across Command Center, workspace headers, Studio, visual builder, preparation, drills, playbook, and Coach Brief. Added game-specific midnight-navy/gold/teal and charcoal/crimson/slate themes, subtle panel textures, responsive navigation, card/nav hover states, and reduced-motion handling. Fearless slots now have visual pick/ban cards, champion initials, and lock overlays; scenario comparisons and the visual builder canvas/palette were polished. Utility/Operator spatial maps now include event timeline controls and timeline-filtered density. Coach Brief print remains background-free.
- **Official assets:** Investigated Riot's official developer/legal documentation and the VALORANT public-content URL. No official portraits, icons, or map art were integrated: the VALORANT catalog URL was not reachable, the fictional champion/agent identities have no authorized identity mapping, and synthetic spatial coordinates are not validated against real map geometry. Supplied decorative art remains separate from analytical data and no Riot endorsement is claimed.
- **Validation:** Frontend **67 passed**, typecheck/lint/build clean; Playwright **9 passed**. Manual Chromium review covered every major module in both game themes, spatial timeline/density controls, and mobile overflow. Updated release screenshots are under `docs/screenshots/`. No new tests, major dependencies, paid AI requests, restricted GRID access, or official third-party assets were added.
- **Status:** Visual refinement complete. Remaining owner actions are unchanged: deployment configuration, license choice, optional paid live evaluation, and optional real-metadata activation.

### 2026-12-13 — M8B final product release

- **Work:** Consolidated the product into a release candidate. Removed obsolete planned-navigation placeholders, simplified coach-facing data/availability language, added a responsive shell and Command Center quick-start path, and added representative Studio prompts for both games including multi-metric and spatial requests. Completed the fictional demo with VALORANT map/spatial workspaces, findings, a drill, a strategy with coach-authored geometry annotations, and a ready Coach Brief; the simulation-provider workspace is labeled as deterministic simulation, not live AI. Moved the existing pinned HTTP transport into runtime dependencies so the demo works in the production image. Added a Caddy-based HTTPS/basic-auth `compose.prod.yaml`, persistent application volume, server-side AI configuration, and startup/recovery instructions. Captured release screenshots under `docs/screenshots/`. Added `docs/METHODOLOGY.md`, `docs/submission/DEVPOST.md`, `DEMO_SCRIPT.md`, and `JETBRAINS_CASE_STUDY.md`; rewrote README for the complete synthetic product and left the license choice pending owner approval.
- **Validation:** Backend **279 passed**, Ruff/format/mypy clean; discovery utility **83 passed**; frontend **67 passed**, typecheck/lint/build clean; Playwright **9 passed**. Docker Compose remained healthy at migration `0004`. Production image demo support was verified by running `python -m matchbraid.demo` in the built backend image with a writable persistent-style data path. The Caddy production stack was smoke-tested with a temporary local credential: unauthenticated HTTPS returned 401, authenticated health and data requests returned 200, HTTP redirected to HTTPS, and an authenticated state-changing request passed through the gateway; the temporary stack, volume, and credentials were then removed. Manual Chromium smoke covered Command Center, both games, analytics, Fearless, spatial, visual builder, drills, playbook, preparation, and Coach Brief. No new automated test files or cases were added; existing assertions were updated for the final coach-facing wording.
- **Status:** Release-ready for a synthetic-only, owner-hosted HTTPS/basic-auth judge environment. Remaining owner actions are deployment configuration, license selection, any paid live AI evaluation, and any real-metadata activation. No real GRID records, paid AI requests, or third-party map artwork were used.

### 2026-12-13 — M6 VALORANT intelligence

- **Work:** Added an independently authored synthetic VALORANT dataset contract with original map geometry, fictional teams/players/agents/abilities, rounds, eliminations, economy values, cast snapshots, and operator-related events. Implemented nine metrics on the existing DuckDB/analytics pipeline: map performance, agent usage/compositions, attack/defense round performance, opponent performance, round outcomes/trends, first eliminations, synthetic economy, ability casts, and operator events. Added nine predefined workspaces, a reusable spatial event map with zoom/pan, region selection, density/marker modes, event inspection, and comparison groups, plus table renderers, Evidence DNA, Save Finding, preparation, and coach-brief integration. Cast markers are explicitly labeled as cast locations rather than landing/effect positions; operator events do not infer purchases, movement, or sightlines. Registered VALORANT filters and components in the visual builder and Studio manifest; real/metadata VALORANT capabilities remain unavailable.
- **Validation:** Backend **279 passed**, Ruff/format/mypy clean; discovery utility **83 passed**; frontend **67 passed**, typecheck/lint/build clean; Playwright **9 passed**. Manually opened all nine VALORANT workspaces in Chromium, verified map/table/spatial rendering, marker inspection, density and region controls, Evidence DNA, and a VALORANT spatial component created/saved/reopened through the visual builder. Screenshots are under `.local/screenshots/m6/`; no browser console errors. No new automated test files or cases were added; existing assertions were updated for the newly available synthetic capabilities.
- **Status:** VALORANT tactical, utility, and operator functionality is complete for synthetic data. No Riot assets, restricted GRID records, real metadata activation, paid AI requests, or event reconstruction were used.

### 2026-12-12 — M5D visual Braid Studio

- **Work:** Added a registry-driven visual workspace builder at `/builder` with blank, predefined-template, existing-workspace, and AI-candidate entry paths. It supports add/remove/duplicate for compatible registered components, drag-to-swap layout editing plus keyboard move/resize controls, metric and schema-driven parameter configuration, evidence settings, scoped shared-filter construction with compatibility pruning and reset, structural preview through the existing `WorkspaceCanvas` and server validator, and calculated preview only for saved revisions through the normal query authorization path. Save, revisioned update, reusable copy, and reopen preserve manual configuration with AI disabled; JSON remains available as an advanced editor. All eight LoL metrics and available draft components are exposed through the same manifest/registry surface. Corrected opponent-scoped Evidence DNA samples and prevented missing comparison patches from aggregating all patches.
- **Validation:** Backend **279 passed**, Ruff/format/mypy clean; discovery utility **83 passed**; frontend **67 passed**, typecheck/lint/build clean; Playwright **9 passed**. Manually demonstrated a no-AI multi-metric workspace with two components and filters: configured, resized, saved, calculated, reopened, and saved as a reusable copy. Also edited a deterministic-provider AI candidate visually, saved it, reopened it through `/builder/:id`, and updated its title as a new revision; screenshots are under `.local/screenshots/m5d/`. No automated test files or cases were added.
- **Status:** Visual Braid Studio is feature-complete for the requested non-AI and AI-assisted paths. Runtime AI remains disabled by default, no paid request was made, and real GRID activation remains owner-blocked.

### 2026-12-12 — M3F League of Legends scouting toolkit

- **Work:** Added six synthetic metric implementations on the existing normalized DuckDB boundary and seven predefined workspaces: player champion pools with diversity/frequency and player comparison, five-champion team compositions and pair co-occurrence, opponent performance with patch splits/recent games/chronological trends, blue/red side performance with unresolved-side reporting, patch intelligence across usage/pools/compositions/outcomes, and team/player champion-pool overlap. All use the shared registry, WorkspaceSpec validation, filters, chart/table renderers, Evidence DNA, Save Finding, preparation sessions, and Coach Brief. Composition outcomes are labeled historical association rather than causal synergy; overlap is explicitly observed usage rather than coach preference. Side performance is additionally registered for the owner-gated metadata runtime; the other new metrics remain synthetic-only pending source/eligibility approval.
- **Validation:** Backend **279 passed**, Ruff/format/mypy clean; discovery utility **83 passed**; frontend **67 passed**, typecheck/lint/build clean; Playwright **9 passed**. Manually opened every new predefined workspace in headless Chromium, exercised chart/table queries, and captured screenshots under `.local/screenshots/m3f/`; no browser console errors. Existing API and E2E assertions were updated for the new capability coverage and predefined tools; no new automated test files were added.
- **Status:** Feature-complete for the requested synthetic scouting toolkit; real metadata remains owner-blocked and no event-feed reconstruction, paid API request, commit, or push occurred.

### 2026-12-12 — M5C activation integrity and live AI readiness

- **Work:** Bound normalized activation records to a versioned export envelope with a deterministic content digest and an exact eligible/excluded-game ledger. The runtime now rejects modified records, digest mismatches, incorrect ledgers, and eligibility inconsistencies; activation readiness and analytical Evidence DNA both use the final dataset assessment. Added regressions for modified champion assignments, ledger tampering, and final-assessment exclusions. Corrected metadata-mode banners, metric availability labels, and deterministic Studio descriptions so they no longer claim synthetic-only operation in `grid_metadata`. Reviewed the OpenAI provider against the current official Structured Outputs contract: fixed strict-schema conversion for properties named `title`/`default`, converted single-value `const` to `enum`, and rejected non-`stop` completions and refusals. Added a five-request synthetic live evaluation suite covering usage, pick/ban counts, filters, an unsupported historical request, and a follow-up revision; it requires both `MATCHBRAID_LIVE_EVAL_AUTHORIZED=owner-authorized` and `--confirm-paid-api`.
- **Validation:** Backend **279 passed**, Ruff/format/mypy clean; discovery utility **83 passed**; frontend **67 passed**, typecheck/lint/build clean; Playwright **9 passed**. The live suite dry-runs with the deterministic provider and includes a no-network authorization-guard test. No paid API request was executed. Using the verified 2026-12-12 `gpt-4o-mini` rate ($0.15/M input, $0.60/M output), the five-request estimate is about **$0.005-0.006 typical**, or roughly **$0.015** with a conservative 4,096-output-token budget per request.
- **Status:** Real metadata activation remains owner-blocked; exports now require the M5C integrity envelope. Live Studio evaluation is ready for explicit owner-authorized execution with `MATCHBRAID_AI_API_KEY` and the documented command. No real attestation, GRID data, restricted AI payload, paid request, commit, or push occurred.

### 2026-12-12 — M3E owner-gated metadata runtime and release hardening

- **Work:** Added a fail-closed `grid_metadata` runtime path that loads only an owner-attested external export through the existing registry, DuckDB metric, query/filter, WorkspaceSpec, renderer, and Evidence DNA contracts. Activation requires both the normalized export and source-bound attestation, verifies their digests/policy/dataset-version binding and excluded-game coverage, and never loads synthetic fixtures in metadata mode. Workspaces and preparation sessions are mode-bound; metadata mode exposes only `CAP-LOL-001`, `CAP-LOL-022`, and `lol.metadata.observed-champion-usage.v1`, with draft/routes, historical bans, and sequencing unavailable. Added owner-local `metadata-export`, strengthened `metadata-attest` to reject stale or semantically changed review sources, and documented exact reconciliation commands. Defined and tested source versus presentation instances for saved findings: the server evidence owns the source instance; only a rule assessment rendered by `draft.validation-summary` may use a different presentation instance. Verified the fictional demo in the documented `uv` environment and documented that the production image lacks TestClient's HTTP transport.
- **Validation:** Backend **270 passed**, Ruff/format/mypy clean; discovery utility **83 passed**; frontend **65 passed**, typecheck/lint/production build clean; Playwright **9 passed**. A synthetic-only owner workflow exercised restricted report → attestation → export → runtime loader. Metadata activation tests cover capability restriction, excluded coverage, stale artifacts, and synthetic/metadata workspace isolation. Docker Compose was healthy at migration `0003`; the production backend image also served `grid_metadata` from the synthetic activation fixture with only 2/29 capabilities available and synthetic mode disabled. The production-image demo limitation was reproduced and documented.
- **Status:** Activation remains owner-blocked: no real attestation was issued, no real export was written, no GRID event feed was processed, and no restricted data or paid AI request entered Git or an external AI context. Deployment remains loopback-only with an SSH-forwarding option; public deployment requires authentication, authorization, TLS, and security review. Nothing was committed or pushed.

### 2026-12-12 — M8A product experience and demonstration

- **Work:** Hardened saved findings so they require a verified current workspace/component binding, reject stale or cross-workspace evidence, and preserve the original Evidence DNA classification; rule artifacts are labeled separately without rewriting provenance. Improved Command Center resume/navigation, preparation journey links, analytical table/chart readability, Fearless champion filtering, Studio candidate/structural-preview clarity, and Coach Brief print layout. Added an explicit, non-destructive `python -m matchbraid.demo` command that creates a fictional Bo5 preparation, two Fearless branches, a simulation-provider workspace, saved analytical and comparison findings, and a completed Coach Brief.
- **Verification:** Captured real Chromium screenshots under `.local/screenshots/m8a/` for Command Center, analytics, Fearless comparison, Studio, preparation session, and Coach Brief. Measured on the local production-preview/headless-Chromium setup: workspace open p95 122 ms cold (n=5) and 281 ms warm (n=10), filter refresh p95 33 ms (n=10), and deterministic draft validation p95 7 ms (n=20), all within the proposed targets; these are local synthetic measurements, not representative-data benchmarks. Backend **262 passed**, Ruff/format/mypy clean; frontend **65 passed**, typecheck/lint/build clean; Playwright **9 passed**. Docker is verified separately after the final changes.
- **Status:** Demo artifacts are explicitly fictional, labeled, and non-destructive. Saved findings distinguish historical source revisions from current links. Real GRID, real metadata, paid live AI, and external collaboration remain disabled. Nothing was committed or pushed.

### 2026-12-12 — M7A connected match preparation and Coach Brief

- **Work:** Added persistent match preparation sessions (migration `0002`) with game/teams/date/format, historical context, objectives, linked workspaces, saved findings, and a structured Coach Brief. Linked workspaces pin revision/digest and optional scenario identity; saved findings are captured server-side from Evidence DNA plus the exact displayed result, with classification and snapshot digest. Coach observations, checklist items, discussion points, and outstanding questions remain distinct from analytical/rule/hypothetical evidence. Added API routes for sessions, links, briefs, and findings; saved snapshots remain available after evidence eviction or restart, while saving new findings requires live evidence. The frontend adds a preparation center, session editor, read-only brief presentation, workspace/finding integration, and Save Finding actions for analytical, comparison, and rule evidence.
- **Validation:** Backend **258 passed**, Ruff/format/strict mypy clean; frontend **65 passed** across 12 files, with typecheck/lint/build clean; Playwright **9 passed**, including preparation → evidence finding → Coach Brief → read-only presentation. Docker Compose built both images healthy, readiness reported migration `0002`, the preparation list endpoint responded, and the stack was stopped. Persistence tests cover migrations, restart, workspace deletion, finding snapshots after evidence eviction, revision conflicts, and cascade behavior. No client-supplied snapshots, raw GRID records, or AI calls were added.
- **Status:** AI remains disabled by default. Preparation sessions are local coach-authored artifacts; real GRID and metadata activation remain disabled. No live AI, external collaboration, or real-data export was added. Nothing was committed or pushed.

### 2026-12-12 — M4C/M5B strategy stress testing and Studio hardening

- **Work:** Hardened Studio generation with explicit game and per-session identity, server-side game consistency checks, stale-response rejection in the client, a revision payload restricted to approved component/filter configuration, restricted-data prompt warnings, and per-session request/token caps. The deterministic provider is labeled as a simulation, and unsaved previews are now explicitly structural instead of waiting on analytical queries. Added Fearless scenario branching: coaches can duplicate, rename, switch, and independently edit up to four scenarios, compare confirmed/projected locks, availability, coach-pool remainders, depleted pools, and rule conflicts across games, then save/reopen both branches through the existing workspace spec. Comparison uses the deterministic rules engine and Evidence DNA only; no effectiveness or probability score is produced.
- **Validation:** Backend **249 passed**, Ruff/format/strict mypy clean; frontend **52 passed**, typecheck/lint/build clean; Playwright **8 passed**, including branch isolation/comparison and Studio stale-response coverage. Privacy tests confirm scenarios, titles, filter defaults, and labels are excluded from revision payloads; session limits and game mismatches are rejected server-side. Docker Compose rebuilt both images healthy and reported runtime AI disabled.
- **Status:** AI remains disabled by default, and no paid live AI request was made. Real GRID and metadata activation remain disabled; no restricted records, credentials, or private scenario content were sent to a provider or committed. Nothing was committed or pushed.

### 2026-12-12 — M5A Braid Studio vertical slice

- **Work:** Added a provider-neutral Studio service and `/api/v1/studio/status`, `/manifest`, and `/generate` endpoints. The manifest is derived from public registries and includes metrics, components, parameter schemas, filters, availability, rules profile, and bounded limits. OpenAI uses server-side Structured Outputs with a configurable model/key, timeout, output/intent limits, token accounting, and no retries or provider fallback. Studio compiles only a typed `WorkspaceSpec` candidate, then runs the existing server-side validator; unsupported, malformed, and unavailable-capability responses are explicit. The Vue Studio view uses the existing shell and `WorkspaceCanvas`, supports generation, follow-up revision, specification editing/validation, and explicit save through the normal workspace API. Saved workspaces query normally with runtime AI disabled.
- **Privacy/boundaries:** Provider requests contain only the coach's intent, the public manifest, and sanitized analytical configuration for revisions; scenarios, evidence, query results, local files, and credentials are excluded. API keys stay in server-side `SecretStr` configuration and the Authorization header. No SQL, code execution, external tools, RAG, autonomous agents, or paid live requests were added.
- **Validation:** Backend **238 passed**, Ruff/format/strict mypy clean; frontend **50 passed** across 9 files, with typecheck/lint/build clean; Playwright **7 passed**, including Studio generation, revision, unsupported historical-ban feedback, explicit save, and reopen. Deterministic provider tests are clearly separated from live AI verification; no live OpenAI request has been made. Existing Fearless and analytical journeys remain green.
- **Status:** AI remains disabled by default. The deterministic provider requires explicit test opt-in. Real GRID and metadata activation remain disabled; no restricted data entered AI context or Git. Nothing was committed or pushed.

### 2026-12-12 — M3D/M4B metadata activation readiness and Fearless corrections

- **Work:** Reworked the metadata gate into dataset-level blockers, isolated game exclusions, and informational duplicate collapse. Excluded games and categorized reasons now remain in normalized scope and Evidence DNA coverage; roster deduplication includes `game_number`. Added source-bound owner attestation (`metadata-attest` + `--policy-attestation`) instead of a boolean review flag, and kept metadata activation separate from the event-backed draft gate. Hardened draft evidence so workspace/revision/scenario bindings must match a real saved scenario chain and unsaved derivatives are labeled. Expanded the synthetic catalog to 80 champions and added a full legal Bo5 regression.
- **Validation:** Backend **224 passed**, Ruff/format/strict mypy clean; discovery utility **81 passed**; frontend **44 passed**, typecheck/lint/build clean; Playwright **6 passed**, including a complete Bo5 and save/reopen. The real metadata gate reported `needs_review`, `coverage_status=partial`, `policy_reviewed=false`, and categories `metadata_policy_attestation_required`, `metadata_game_not_finished`, `metadata_incomplete`, `metadata_session_invalid`, `metadata_winner_unresolved`, `metadata_roster_incomplete`, and `metadata_roster_champion_unresolved`. No dataset blocker was found; eligible games existed, and a synthetic-only attestation test verified export/exclusion preservation without claiming owner authorization.
- **Status:** Real metadata activation remains blocked on owner-issued attestation and local reconciliation of exclusions. Data Dragon was verified as versioned public catalog JSON, but Riot's terms require appropriate authorization/licensing for app/commercial use; no runtime catalog dependency was added. Braid Studio's non-AI workspace/validation/renderer/persistence foundation is ready, while AI generation and provider configuration remain unimplemented. No GRID event feeds were processed, no real export was written, and nothing was committed or pushed.

### 2026-12-11 — M4A Fearless Draft Lab and M3C metadata-first analytics

- **Work:** Added a deterministic FST 2025 Fearless planner (Bo1/Bo3/Bo5), completed/hypothetical lock separation, standard bans, duplicate/limit validation, coach-authored role pools, depleted-pool projections, undo/reset/edit, scenario persistence through `WorkspaceSpec.scenarios`, draft assessment/apply APIs, and Evidence DNA with `hypothetical_scenario` plus rule-source/findings context. Registered the selection-board and validation-summary components and the `lol-metadata-usage-explorer` tool. Added a separate metadata-only gate over the five documented CSVs and the `lol.metadata.observed-champion-usage.v1` metric on the shared DuckDB store, query path, workspace renderer, filters, and Evidence DNA.
- **Validation:** Backend **218 passed**, Ruff/format/strict mypy clean; discovery utility **76 passed**; frontend **44 passed** across 8 files, with typecheck/lint/production build passing; Playwright **5 passed**, including Fearless save/reopen and metadata usage journeys. The metadata gate reads no compressed feeds and reported `needs_review` with `metadata_eligibility_policy_unreviewed`, `metadata_game_not_finished`, `metadata_session_invalid`, `metadata_winner_unresolved`, `metadata_roster_incomplete`, and `metadata_roster_champion_unresolved`. Eligible games existed locally, but export remained blocked and no restricted values entered AI context. The event-backed `draftActions` gate remains unchanged and blocked.
- **Status:** Fearless planning is functional on synthetic champions and coach inputs. The metadata metric is functional on synthetic roster assignments; real metadata activation still requires owner review of participation/completeness policy and reconciliation of exclusions. No GRID access was activated, no normalized export was produced, no proficiency/win-probability scores were added, and nothing was committed or pushed.

### 2026-12-11 — M3B draft-specific GRID validation and offline adapter

- **Work:** Added conservative active-game/partial-state conflict handling, fail-closed authoritative rules references for completeness checks, and normalized-dataset integrity rejection for duplicate catalog IDs, identical participants, and invalid action types. Added a minimal owner-local export path: `tools/grid_validation/adapter.py` produces normalized records only when the existing gate passes, and `backend/src/matchbraid/analytics/grid_draft.py` loads them into the existing DuckDB metric engine. Neither module is wired into the registry, API, Evidence DNA, or renderer.
- **Validation:** Discovery utility **59 tests passed**; backend **189 passed**, with Ruff, format, and strict mypy clean. Synthetic exporter-to-engine integration loaded normalized records and computed counts without enabling GRID mode. The bounded safe summary still reports the same six semantic diagnostics and no active/state context conflict. Metadata shape is sufficient for normalized game construction; the adapter remains blocked solely by `existing_validation_gate_not_passed` and produced no records.
- **Status:** `draftActions` element identity/team/champion/action-type reconciliation and authoritative tournament completeness remain unresolved. Count agreement was not treated as identity proof, and no field semantics were guessed. One-series reconciliation has not passed, so three-series/edge validation was not run. A precise GRID support question and owner-local inspection procedure are recorded in `DATA_SPEC.md`. A pick/ban-specific gate is proposed in `DEVELOPMENT.md` but requires owner approval. Frontend/E2E were not rerun; no restricted values entered AI context; nothing was committed or pushed.

### 2026-12-11 — M3 real GRID compatibility investigation

- **Work:** Reviewed `DATA_SPEC.md`, `DATA_GOVERNANCE.md`, the bounded GRID validation utility, and the current official GRID documentation. Reproduced the single-series safe summary, then used owner-local structural probes that emitted only fixed category/boolean codes. Corrected four parser assumptions: feed-session boundary events can set `includesFullState` without a state payload; sequence numbers are ordered rather than contiguous; pre-game picks/bans can be attributed through the unique game reference in partial `seriesState`/`seriesStateDelta`; and feed/metadata session identity requires ordinal plus per-session final-state game-scope agreement, not merely matching session counts.
- **Changes:** Added regression coverage for those cases and for regressions, ambiguous/missing game context, and state-referenced reversals. The restricted report now records full-state payload counts, sequence ordering counters, session reconciliation, and `draftActions` structural shape/per-game count comparisons without emitting values into the safe summary. Schema compatibility now reflects only error-severity schema failures; semantic warnings remain separate blockers.
- **Validation:** `python3 -m unittest discover -s tools/grid_validation/tests -t .` — **49 tests passed**. The bounded safe-summary-only rerun reported `schema_compatibility=compatible`, `validation_status=needs_review`, storage/processing passed, and reconciliation unresolved. `full_state_payload_missing`, `sequence_gap_or_regression`, `draft_without_game_context`, and `feed_to_metadata_session_identity_unverified` were no longer emitted. Local structural checks confirmed session identity and per-game `draftActions`/event count agreement, but did not establish element identity; the state-root `draftActions` collection did not reconcile series-wide.
- **Status:** Remaining blockers are `draft_actions_element_schema_unresolved`, `draft_event_state_reconciliation_unresolved`, `draft_completeness_unverified`, `partial_state_not_reduced`, `non_draft_reversal_not_reduced`, and `non_draft_event_semantics_not_assessed`. The three-series expansion and owner-local manual reconciliation were not run. No restricted report was written or viewed, no raw identifiers/payloads/counts/names entered AI context, real GRID mode remains disabled, and nothing was committed.

### 2026-12-11 — M2 first end-to-end analytical workspace (synthetic)

- **Work:** Junie implemented the LoL Opponent Champion Pick & Ban Explorer on the existing WorkspaceSpec, registries, and renderer. It added a hand-authored synthetic draft dataset with deliberate invalid, unfinished, incomplete, duplicate, unknown-reference and mis-attributed cases, plus an explicit per-game eligibility policy. The registered metric `lol.draft.observed-counts.v1` runs through parameterized queries on an in-memory DuckDB store. New endpoints: `POST /queries` (which re-checks the persisted revision, digest, validation, authorization, and filter options), `GET /evidence/{ref}` (opaque, bounded in-memory Evidence DNA), and `GET /filter-options`. On the frontend it added one query composable with stale-response protection and reusable filter bar, chart, table, shared query-state, and evidence-drawer components.
- **Decisions:** The registry marks only this metric, its two components, and four capabilities available, and only in synthetic mode, so LoL reports `partial` and GRID stays `unverified`. The chart is an accessible HTML bar list, not ECharts, because a count distribution did not need a charting library. PyArrow, zstandard, and Grid Layout Plus remain deferred.
- **Challenge found by testing:** The first browser run showed that saving filters silently did nothing: copying Vue's reactive spec with `structuredClone` threw before the request, outside the error handling. Junie switched to a plain JSON copy inside the error handling and added a frontend regression test.
- **Validation (local):** Backend: 183 tests passed; Ruff, format, and strict mypy are clean. Frontend: 32 tests passed; lint, type check, and production build pass. Playwright: 3 journeys passed, including open, filter by opponent and patch, Evidence DNA, save, reopen, and reset. Expected counts were derived by hand from the fixture. Docker Compose: healthy services, a query and evidence through the proxy, and Host 400 / cross-origin 403 checks. OpenAPI and TypeScript types regenerated; GRID discovery suite: 37 tests passed.
- **Status:** Synthetic correctness does not establish real GRID compatibility. Real GRID mode stays disabled, no real records were accessed, and nothing was committed. The GitHub CI result for this work is not yet known.

### 2026-12-10 — M1 application initialization and shared platform foundation

- **Work:** Junie built the M1 monorepo against the approved architecture:
  - FastAPI backend: config validation that rejects GRID mode, non-loopback hosts and AI providers; typed envelopes and errors; request IDs; JSON logging.
  - Strict `WorkspaceSpec` v1 models and a validator that never runs queries; typed registries in one module; SQLite and Alembic with optimistic revisions.
  - Vue 3 shell and Command Center; a renderer driven by backend validation; a client typed from generated OpenAPI types.
  - Playwright journeys, Docker Compose, and synthetic-only GitHub Actions.
  The owner's KISS/YAGNI guidance was added to the architecture and development rules. As a result, DuckDB, PyArrow, zstandard, ECharts, and Grid Layout Plus were deferred, and no empty modules or placeholder screens were created.
- **Challenges and decisions:**
  - Every analytical capability is registered but `unavailable`. The four documented examples are therefore structurally valid but `unavailable`, never `ready`.
  - The digest excludes server identity and revision, so the same content always yields the same digest.
  - `@vitejs/plugin-vue` and `vue-tsc` moved to current stable releases (`6.1.1` and `3.4.1`).
  - A relative-path bug in the database setting was found and fixed with a test.
- **Review correction:** Junie wrongly flagged the shadcn-vue `cn` dependency as an unrelated package and replaced it. Registry metadata showed it is shadcn-ui's official helper, so the change was reverted the same session and the checks were rerun.
- **Verification (local, 2026-12-10):**
  - Backend: 120 pytest tests passed; Ruff lint and format and strict mypy clean.
  - Frontend: 20 Vitest tests passed; ESLint, `vue-tsc`, and the production build passed.
  - Browser: 2 Playwright journeys passed (synthetic status, AI disabled, create/save/reopen, invalid-spec rejection, loopback-only requests).
  - Discovery utility: 37 tests passed.
  - Docker Compose smoke: both services healthy on `127.0.0.1`, a workspace survived an API restart, and GRID mode exited with code 2.
  - The workflow passed `actionlint`; GitHub CI had not yet run at the time of this entry.
- **Status:** M1 acceptance criteria were met locally. No real GRID data was processed and no statistic is displayed. M2 (Opponent Pick & Ban Explorer, synthetic) is next.

### 2026-12-11 — M1 final review corrections

- **Work:** Added server-computed component execution authorization so `require_all` blocks all components when the workspace is unavailable and `allow_partial` authorizes only individually available components. Added loopback Host and unsafe cross-origin request guards; made E2E database and screenshot outputs per-run to preserve existing local artifacts. Full immutable workspace revision history remains deferred.
- **Verification:** An independent GitHub review confirmed all five CI jobs passed for commit `4cb338a50fd26d853ac4221ab7ce105e0fc1e1cb`. Local checks passed: backend 134 tests, Ruff lint/format and mypy; frontend 22 tests, lint, type-check and production build; two Playwright journeys; 37 GRID utility tests; and Docker Compose health, Host/Origin rejection, no-persistence and same-origin checks. No real GRID records were accessed.
- **Status:** M1 review corrections are verified; M2 has not started. Real GRID mode remains disabled pending the separate validation gate.

### 2026-12-10 — Phase 2B bounded validation and Phase 3 architecture baseline

- **Work:** Junie added an allowlisted safe-summary boundary to the validation utility. It ran metadata inventory and one automatically selected series through a wrapper that printed only allowlisted statuses and categories. stderr was discarded and no restricted report was written. Junie then drafted `docs/ARCHITECTURE.md`, `docs/WORKSPACE_SPEC.md`, and `docs/DEVELOPMENT.md`.
- **Defects fixed:** In the first real metadata run, two confirmed adapter defects blocked selection: repository-relative feed paths, and `games.csv` rows from both games. Reviewing the official documentation revealed a third: character IDs are scoped by game title. All three were reproduced with synthetic regression tests before being fixed.
- **Verification:** 37 synthetic tests passed. Metadata inventory reported `compatible`/`passed`. The single-feed validation reported `incompatible`/`failed` with unresolved full-state, sequence, draft-attribution, and session-identity categories. The three-series expansion was not run. Python dependency pins were resolved for Python 3.13 without installing anything, and npm versions and peer requirements were checked in registry metadata.
- **Status:** The real-data pick/ban metric is still unverified and needs owner-local reconciliation. Synthetic implementation can proceed behind the documented gate.

### 2026-12-10 — Phase 2B synthetic validation utility

- **Work:** Implemented an isolated metadata-first, bounded LoL pick/ban discovery utility with safe diagnostics, external restricted reports, and independently authored synthetic fixtures.
- **Verification:** 31 synthetic tests passed, including end-to-end report modes and a zstd CLI streaming round trip; no GRID files were read, no dependencies installed, and no metric was validated on actual records.
- **Status:** Data compatibility remains unverified. The utility refuses the GRID-named directory shown inside the project checkout and requires an authorized external data path plus owner confirmation.

### 2026-12-10 — Phase 2A GRID documentation discovery

- **Work:** Reviewed official GRID README/agent and VALORANT supplement documentation, repository tree metadata, and hackathon submission specifics; created `docs/DATA_SPEC.md` and linked it from the README. Mapped 43 candidate capability rows to existing Phase 1 requirement IDs.
- **Outcome:** Recorded documented feed/session limitations, proposed reconstruction needs, unverified capabilities, a rules-dependent Fearless assessment, and bounded Phase 2B validation plan. No match payloads or datasets were accessed; no dependencies were installed and no application code was added.
- **Validation:** Requirement references, unique capability IDs, allowed status labels, local Markdown links, and whitespace checks passed. Current environment check observed 5.0 GiB free, Python 3.13.5, Node.js 26.13.1, `uv` 0.13.9, `pnpm` 11.22.0, Docker daemon 29.8.2 reachable, and the unchanged `matchbird` Git origin. No application tests apply.

### 2026-12-10 — Phase 1 product and design specification draft

- **Work:** Created `docs/PRODUCT.md`, `docs/REQUIREMENTS.md`, and `docs/DESIGN_SYSTEM.md` from the supplied Phase 1 brief; updated README links and draft status.
- **Scope:** Documented shared workspace behavior, prioritized coaching workflows, 54 functional and 14 non-functional requirements, all 25 requested screens, and reusable layouts/components. Data-dependent claims, tournament rules, and the proposed stack remain subject to validation/approval; no application code or GRID data was accessed.
- **Validation:** Passed checks for 54 functional and 14 non-functional unique requirement IDs and references, required per-requirement metadata, all 25 screens, 26 requested components, local Markdown links, and `git diff --check`. Application tests were not run because no application code exists.

### 2026-12-10 — GRID license verification and documentation correction

- **Work:** Retrieved and reviewed the complete official GRID `LICENSE.md`, including §§3, 4, 6, and 7; clarified the distinction between original MatchBraid code licensing and proprietary GRID data in the README and data-governance guide.
- **Verified outcome:** Documented the limited judge/demo and submission-excerpt permissions, provider conditions, license end/revocation terms, ownership and trademark limits, and MatchBraid's stricter policy against sending raw GRID data to external AI providers. No GRID data was accessed or processed.
- **Validation:** The updated documentation, local links, product naming, configuration preservation, and diff whitespace were checked; no application tests apply.

### 2026-12-10 — Final repository configuration audit

- **Task:** Verify Git and AI-context exclusions, Junie instruction discovery, JetBrains project configuration, local planning placement, and publicly visible project files before product specification development.
- **AI assistance:** Junie inspected the existing ignore rules and repository path status, checked the existing JetBrains configuration, and consulted official Junie discovery documentation.
- **Outcome:** The root `.local/` directory is excluded from Git and `.aiignore`; the hackathon documents remain under `.local/planning/`. The tracked `.idea` project/module files remain shareable, `.idea/workspace.xml` is excluded as local workspace state, and no `.air/` directory exists. No IDE configuration folders were manufactured.
- **Junie discovery:** Official Junie CLI guidance confirms that, when `.junie/AGENTS.md` is absent, the root `AGENTS.md` is combined with `.junie/playbook.md` and `.junie/rules/*.md`. This verifies the documented configuration; runtime behavior in a separately installed IDE or Air session was not tested.
- **Validation:** Passed 13 representative local/sensitive-path exclusions and 18 expected-visible paths against both Git ignore rules and Git-compatible `.aiignore` patterns. This confirms pattern matching only, not enforcement by an AI product. No application tests apply.
- **Scope:** No application code, IDE configuration, GRID data access, staging, commit, or push was performed.

### 2026-12-10 — Product-focused documentation refinement

- **Task:** Reduce competition-specific public documentation, keep product guidance centered on planned workflows and engineering principles, and consolidate JetBrains tooling documentation into this journal.
- **AI assistance:** Junie reviewed the existing README, governance/methodology documents, agent guidance, tooling notes, and event-planning documents; updated public documentation and moved the event requirements and checklist to ignored local planning.
- **Outcome:** The public README now emphasizes product direction, evidence/provenance, reusable components, and testing. `docs/DATA_GOVERNANCE.md`, `docs/METHODOLOGY.md`, and the approved Junie configuration remain; standalone event and tooling documents are no longer in public `docs/`.
- **Scope:** No application code, dependencies, GRID data access, framework selection, commit, or push was part of this refinement.
- **Validation:** Passed required/removed-path checks, 20 representative Git and `.aiignore` pattern checks, Markdown local-link and whitespace checks, stale-reference scan, `.idea` preservation check, and `git diff --check`. The `.aiignore` test verifies Git-compatible pattern syntax only, not product enforcement. Application tests do not apply.

### 2026-12-10 — Phase 0 development environment assessment

- **Task:** Read-only inspection of installed development tools, operating system, available storage, project structure, Git status, and dependency/configuration files.
- **AI assistance:** The environment findings were collected and summarized for the project team.
- **Observed environment:** macOS 26.2 on Apple M1 (`arm64`), approximately 5.8 GiB available on the project volume. Python 3.13.5 (`python3`), pip 25.1.1 (`pip3`), uv 0.13.9, Node.js 26.13.1, npm 11.20.0, pnpm 11.22.0, Git 2.50.0, Docker 29.8.2, and Docker Compose 5.5.0 were available. The `python` and `pip` aliases were absent, and the Docker CLI could not reach its configured OrbStack daemon.
- **Outcome:** The project was not in a Git working tree; no software was installed and no files were changed. The Docker CLI was present, but its configured daemon socket was unavailable.
- **Validation:** Command output was used to report observed versions and system state. No application tests were applicable or run.

### 2026-12-10 — Phase 0.1 repository foundation

- **Task:** Establish project instructions, Junie guidance, README, AI workflow journal, and Git/AI context exclusions without initializing Git or adding application code.
- **AI assistance:** Junie inspected the existing `.idea` configuration and the official hackathon and Junie guidance, then prepared this foundation documentation and ignore policy.
- **Human review (at the time):** Independent review had not yet been recorded; the foundation was later reported approved to proceed toward product specification development.
- **Validation:** In isolated temporary Git repositories, 13 representative Git-ignore cases and 12 AI-context exclusion cases passed using Git's ignore matcher. The checks covered secrets, local workspace/session state, raw and derived data, databases, dependencies, and expected visible documentation/project configuration. This checks pattern behavior only; it does not establish that any particular AI tool honors `.aiignore`. No application tests are applicable because no application functionality exists.
- **Outcome boundaries:** No dependencies were installed, no GRID data was accessed or downloaded, no framework or category was selected, and no commit or push was made.

### 2026-12-10 — Phase 0.1 hackathon-compliant foundation documentation

- **Task:** Review official event, GRID, Junie/Air, and Riot policy sources; align the foundation with the intended Category 2 entry; add governance and submission documents, modular agent rules, and data/context exclusions.
- **AI assistance:** Junie reviewed the source material and existing repository configuration, then drafted and updated documentation and repository policies.
- **Human review:** Owner approval of the product specifications, project license/copyright holder, and data-access choices remains pending.
- **Scope:** No application code, dependencies, GRID data access, framework selection, commit, or push was part of this work.
- **Historical source limitation (resolved 2026-12-10):** The complete GRID `LICENSE.md` was unavailable during the original foundation review because requests were rate-limited. It has since been retrieved and reviewed; the current summary is in `docs/DATA_GOVERNANCE.md`. Recheck the live source before any future data access.
- **Validation:** All requested paths were verified; 24 Git-ignore paths and 21 `.aiignore` gitignore-syntax cases passed in isolated temporary repositories. Sensitive paths were excluded while `.env.example`, shareable configuration, synthetic CSV, and documentation remained visible. This verifies pattern behavior only, not installed Junie/Air enforcement. No application tests apply because no application functionality exists.

## Human review and validation

Implementation is complete for the synthetic product scope. Owner decisions remain for the application-code license, deployment host/credentials, any live AI evaluation, and any real-metadata activation. The intended primary entry is Category 2.

## Technical challenges

- During the initial Phase 0 assessment, the project directory was not a Git working tree; that assessment did not initialize one.
- Existing `.idea/workspace.xml` contains local workspace state, while module and inspection-profile files are project configuration. The workspace state is excluded; existing configuration files are preserved unchanged.
- The local Docker engine was unreachable during the environment assessment. No container build or application run was attempted.

## Architecture and repository decisions

- Keep root `AGENTS.md` as the shared instruction source. Junie CLI combines it with `.junie/playbook.md` and `.junie/rules/*.md`; `.junie/AGENTS.md` is intentionally absent.
- Preserve existing shareable `.idea` project configuration without treating local workspace state as a team-wide setting. No `.air` files existed to preserve.
- Keep `docs/` and `.junie/rules/` available for future approved specifications and focused instructions; do not add empty placeholder documents.
- Keep the intended primary category at Category 2; defer implementation architecture, frameworks, license, and GRID access decisions pending approval.
- Keep raw/restricted data and local analytical databases out of version control and compatible AI context tools, while recognizing that ignore patterns do not enforce security.
- Distinguish the submission’s one primary category from secondary planned game support; planned features and anticipated tool usage are not evidence of implemented functionality.
- Keep competition checklists and administrative planning in the ignored local `.local/planning/` directory rather than the public product documentation.

## Testing outcomes

No application code or functionality has been implemented, so application tests have not been run. Repository-hygiene validation:

- **Git ignore checks:** Passed, 13 representative ignored/visible paths checked with `git check-ignore --no-index` in a temporary Git repository; the project repository itself was not initialized.
- **AI context exclusion pattern checks:** Passed, 12 representative paths checked with Git's ignore matcher against `.aiignore` copied into a temporary test repository. This verifies compatible pattern syntax only, not support in any AI product.
- **Documentation refinement checks:** Passed. The local planning documents were excluded by Git and `.aiignore` pattern matching while public guidance remained visible; required/removed paths, local Markdown links, stale references, whitespace, and unchanged `.idea` configuration were verified. `git diff --check` passed.
- **Environment assessment evidence:** The observed tools, versions, operating system, architecture, disk space, and Docker daemon limitation are recorded in the Phase 0 environment assessment above.
- **Application tests:** Not applicable in this phase.

## Lessons learned

- The project already had useful JetBrains module and inspection-profile metadata even though the application repository was otherwise uninitialized; preserving that configuration avoids erasing provenance.
- Local IDE workspace files can contain machine-specific paths and state, so exclusions should target workspace files instead of ignoring all `.idea` content.
- Empty directories are not represented in Git until they contain a real, approved file; avoid adding placeholder files solely to track them.

## Evidence and screenshot references

- **Screenshots or demo recordings:** The M1 Playwright journey writes a synthetic-mode Command Center capture into its per-run ignored `.local/e2e/test-results-*` directory. The earlier `.local/e2e/command-center.png` is preserved; these local images show statuses, not data values. Earlier foundation tasks captured none.
- **Environment assessment evidence:** Read-only command findings are recorded in the Phase 0 environment assessment above; no separate artifact was created.
- **Official references reviewed:** [GRID Data License](https://github.com/cloud9esports/stl-hackathon-2026-grid-starter/blob/main/LICENSE.md), [Hackathon home](https://cloud9.devpost.com/), [official rules](https://cloud9.devpost.com/rules), [submission specifics](https://cloud9.devpost.com/details/submission-specifics), [Junie guidelines and memory](https://junie.jetbrains.com/docs/guidelines-and-memory.html), [Junie in Air](https://junie.jetbrains.com/docs/junie-in-air.html), and the [Junie IDE plugin](https://junie.jetbrains.com/docs/junie-ide-plugin.html).
- Add direct links to actual future screenshots, demos, or public workflow write-ups here when available; do not use placeholder links.

## Final engineering case study

**Status: Pending.** Prepare this section only after the application workflow has been implemented and verified. It should explain the actual problem and technical challenges, which JetBrains tools and AI contributed, human review decisions, architecture tradeoffs, validation evidence, and lessons learned. Do not claim time savings, productivity gains, or outcomes without recorded evidence.