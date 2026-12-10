# MatchBraid Product Requirements

**Status:** Phase 1 specification draft for owner review. This document turns the requested product behavior into acceptance-testable requirements; it does not claim implementation or data support. The shared workspace platform and coach-first behavior are approved direction. Game-specific analytical capabilities are provisional pending authorized data validation. The technology direction is a proposal, not a final architecture decision.

## 1. Scope and interpretation

MatchBraid is a generative esports intelligence and coaching platform. League of Legends is the primary game; VALORANT is secondary. Requirement priorities: **P0** essential product slice, **P1** valuable extension, **P2** future development. A priority is not a delivery commitment.

Each requirement states its purpose, priority, testable acceptance criteria, dependencies, and data/capability status. **Platform-approved** means the product behavior is approved in the Phase 1 brief but remains unimplemented. **Provisional** means it must not be presented as supported until the named data semantics, coverage, and authorization are checked. Candidate dataset fields are deliberately not specified here.

GRID governance is defined by [`DATA_GOVERNANCE.md`](DATA_GOVERNANCE.md): keep the GRID source external, check the current source license and agent instructions before any approved data work, do not commit restricted/reconstructable data, and do not send raw or restricted/reconstructable GRID data to external AI providers under MatchBraid policy. This document does not approve data access.

## 2. Shared execution contract

The approved conceptual flow is:

```text
Coach intent → AI compiler (optional) → WorkspaceSpec → capability validation
             → registered deterministic analytics → shared renderer → evidence inspection
```

Predefined tools and templates enter at `WorkspaceSpec` without AI. All three entry paths—predefined tool, reusable template, and AI-generated custom workspace—must share the specification format, validation, component/metric/capability registries, query execution, Evidence DNA, rendering, filters/interactions, and persistence. A registry entry is allowlisted, typed, versioned, and owned by the shared platform or a game-specific module. A specification selects registered behavior; it is not executable code. No generated source or unrestricted SQL executes.

The spec schema, registry API, query contract, persistence implementation, identity model, and version migration policy require technical architecture approval before implementation. This conceptual contract is product-approved; these implementation details are not.

## 3. Functional requirements

### Core platform and registries

#### FR-CORE-001 — Shared workspace specification
- **Requirement / purpose:** Represent every predefined analytical tool, template, and custom workspace as a declarative, versioned `WorkspaceSpec`, enabling one renderer and validation path rather than duplicate applications.
- **Priority:** P0.
- **Acceptance:** Each supported entry path can be opened as a `WorkspaceSpec`; the renderer consumes the validated specification; the specification contains only registered component, metric, capability, configuration, layout, and interaction references; an unknown schema version is rejected with a recoverable, actionable message.
- **Dependencies:** Approved schema and migration design; component, metric, and capability registries.
- **Data/capability status:** Platform-approved; implementation contract pending architecture review.

#### FR-CORE-002 — Typed capability and component registries
- **Requirement / purpose:** Register reusable components, metrics, and game/data capabilities with stable identifiers and validated parameter contracts so applications can be composed safely.
- **Priority:** P0.
- **Acceptance:** Each registry item declares its identifier, version, supported parameters, applicable game, data prerequisites, and validation behavior; invalid or unregistered references cannot execute; game-specific analytics can be registered without changing shared component behavior.
- **Dependencies:** FR-CORE-001; approved registry contracts.
- **Data/capability status:** Platform-approved; registry contents depend on validated datasets.

#### FR-CORE-003 — Validate before execution
- **Requirement / purpose:** Detect malformed specs, unsupported capabilities, invalid parameters, unavailable data prerequisites, and incompatible versions before queries run.
- **Priority:** P0.
- **Acceptance:** Invalid specs do not execute; validation reports the affected component/field and a correction or alternative when available; partial coverage is reported as partial; absent capability is never silently replaced by another metric or synthetic result.
- **Dependencies:** FR-CORE-001, FR-CORE-002, FR-DATA-001.
- **Data/capability status:** Platform-approved; available capability set remains provisional.

#### FR-CORE-004 — Registered deterministic query execution
- **Requirement / purpose:** Run only validated analytics through registered query operations, keeping calculation behavior reproducible and separate from AI interpretation.
- **Priority:** P0.
- **Acceptance:** Query requests refer to registered capabilities and validated parameters; arbitrary generated SQL or code is rejected; repeated runs with the same dataset version, calculation version, parameters, and filters produce the same result; failures return a visible error without presenting stale or invented values as current.
- **Dependencies:** FR-CORE-002, FR-EVIDENCE-001, approved data adapter and query contract.
- **Data/capability status:** Platform-approved; analytics require authorized validated data.

#### FR-CORE-005 — Shared renderer and safe interactions
- **Requirement / purpose:** Render validated workspaces using reusable registered components and consistent interaction contracts.
- **Priority:** P0.
- **Acceptance:** Predefined, template-derived, and generated workspaces with equivalent specs render through the same component implementation; unsupported component types produce a clear non-executable state; keyboard and pointer interaction paths expose equivalent essential actions.
- **Dependencies:** FR-CORE-001–004; design system.
- **Data/capability status:** Platform-approved; individual visualizations depend on data support.

#### FR-CORE-006 — Shared workspace persistence
- **Requirement / purpose:** Save and reopen a workspace independently of the AI session that created it.
- **Priority:** P0.
- **Acceptance:** A saved spec can be reopened after the initiating AI session ends or AI is unavailable; persisted versions identify meaningful spec changes; incompatible versions are migrated through an explicit supported path or opened read-only with a clear message; saving does not store raw GRID records inside the spec.
- **Dependencies:** FR-CORE-001; FR-WORKSPACE-004; persistence and migration decision.
- **Data/capability status:** Platform-approved; persistence technology undecided.

#### FR-CORE-007 — Game-specific correctness boundary
- **Requirement / purpose:** Reuse shared infrastructure without incorrectly interpreting game rules, metrics, or event semantics.
- **Priority:** P0.
- **Acceptance:** Every game-specific rule/metric declares its game and applicability; cross-game use of an incompatible capability is rejected; a game-specific extension does not alter other games' semantics without explicit tests and approval.
- **Dependencies:** FR-CORE-002; game adapters and rules specifications.
- **Data/capability status:** Platform-approved; each game capability provisional.

### Workspace management

#### FR-WORKSPACE-001 — Create and open workspaces
- **Requirement / purpose:** Let users create a workspace from an available predefined tool, template, or Studio flow and reopen an existing saved workspace.
- **Priority:** P0.
- **Acceptance:** Available creation paths are discoverable without AI; a new workspace begins from a valid spec; opening a saved workspace restores its saved configuration and supported context; unavailable or incompatible entries explain why they cannot open.
- **Dependencies:** FR-CORE-001, FR-CORE-003, FR-TEMPLATE-001.
- **Data/capability status:** Platform-approved; content availability depends on registered capabilities.

#### FR-WORKSPACE-002 — Rename, duplicate, edit, and save
- **Requirement / purpose:** Support safe iteration and alternative analysis without overwriting an unrelated workspace.
- **Priority:** P0.
- **Acceptance:** Rename changes the selected workspace title; duplicate creates a separate editable workspace with traceable origin; editing changes only the working spec until saved; save reports success or failure and preserves the last saved version on failure.
- **Dependencies:** FR-CORE-006; workspace ownership/version decision.
- **Data/capability status:** Platform-approved; storage details undecided.

#### FR-WORKSPACE-003 — Archive, search, and filter
- **Requirement / purpose:** Help staff manage and retrieve growing workspace collections.
- **Priority:** P0.
- **Acceptance:** Users can archive and restore a workspace without deleting its history; search and filters return matching workspace metadata only; zero matches show a distinct no-results state; archived entries are not confused with active workspaces.
- **Dependencies:** FR-WORKSPACE-001; metadata/search behavior.
- **Data/capability status:** Platform-approved; identity/access model undecided.

#### FR-WORKSPACE-004 — Inspect specification and meaningful versions
- **Requirement / purpose:** Make a workspace reviewable and support diagnosis of meaningful changes.
- **Priority:** P0.
- **Acceptance:** The inspector presents the current declarative spec in a readable form; users can identify version, changed fields, and save time for retained versions; the view cannot execute or edit arbitrary code; unavailable older schema versions are identified explicitly.
- **Dependencies:** FR-CORE-001, FR-CORE-006.
- **Data/capability status:** Platform-approved.

### Braid Studio

#### FR-STUDIO-001 — Capture natural-language intent
- **Requirement / purpose:** Let users describe an analytical coaching question as an optional input to workspace generation.
- **Priority:** P0.
- **Acceptance:** The prompt flow captures the requested task and selected game/context; ambiguous or underspecified requests are surfaced for clarification; the request can be abandoned without altering saved workspaces.
- **Dependencies:** Runtime AI availability is optional; FR-AI-001.
- **Data/capability status:** Platform-approved; AI provider/model undecided.

#### FR-STUDIO-002 — Compile intent to a declarative spec
- **Requirement / purpose:** Translate supported intent into a proposed `WorkspaceSpec` rather than executable application code.
- **Priority:** P0.
- **Acceptance:** A successful response is structured and conforms to the supported schema before preview; generated references are limited to registered capabilities/components/metrics; the user can inspect and edit the proposal before saving; no raw GRID data is sent to the model.
- **Dependencies:** FR-CORE-001–003; FR-AI-002.
- **Data/capability status:** Platform-approved; generated capability coverage depends on registry contents.

#### FR-STUDIO-003 — Unsupported-capability feedback
- **Requirement / purpose:** Prevent the system from claiming success when data or registered capability is unavailable.
- **Priority:** P0.
- **Acceptance:** Unsupported, partially supported, or unavailable-data requests are labeled with the missing capability or prerequisite; no analytical component renders a fabricated substitute; where possible, the user can revise the request to a supported scope.
- **Dependencies:** FR-CORE-003, FR-DATA-001, FR-AI-002.
- **Data/capability status:** Platform-approved; exact supported set provisional.

#### FR-STUDIO-004 — Live preview and component configuration
- **Requirement / purpose:** Allow users to validate the proposed workspace before saving it.
- **Priority:** P0.
- **Acceptance:** Preview uses the same validator, query mechanism, component registry, and renderer as a saved workspace; a changed invalid parameter is surfaced before it runs; a preview can be exited without saving.
- **Dependencies:** FR-CORE-003–005; FR-STUDIO-002.
- **Data/capability status:** Platform-approved; preview data coverage depends on authorized source availability.

#### FR-STUDIO-005 — Visual layout editing
- **Requirement / purpose:** Let users organize components to fit the investigation.
- **Priority:** P0.
- **Acceptance:** Users can add/remove registered components, reorder them, and resize supported containers; the edited layout remains valid, is previewable, and persists after save/reopen; keyboard-accessible alternatives exist for drag actions.
- **Dependencies:** FR-CORE-005, FR-CORE-006; layout constraints.
- **Data/capability status:** Platform-approved.

#### FR-STUDIO-006 — Shared filters and component controls
- **Requirement / purpose:** Configure reusable interactions without creating screen-specific filter behavior.
- **Priority:** P0.
- **Acceptance:** A filter declares its scope and compatible components; compatible components update consistently; an incompatible filter/component pair is prevented or explicitly unavailable; reset returns to the workspace's defined default state.
- **Dependencies:** FR-INTERACTION-001, FR-INTERACTION-002.
- **Data/capability status:** Platform-approved; filter options depend on data coverage.

#### FR-STUDIO-007 — Save and reopen generated workspaces
- **Requirement / purpose:** Make AI assistance a generation aid rather than a runtime dependency.
- **Priority:** P0.
- **Acceptance:** A saved generated workspace opens and remains interactive when the AI provider is disabled or unreachable; subsequent manual configuration and deterministic analysis remain available; AI is not called simply to render or reopen it.
- **Dependencies:** FR-CORE-006, FR-AI-004.
- **Data/capability status:** Platform-approved.

#### FR-STUDIO-008 — AI failure and disabled states
- **Requirement / purpose:** Preserve the non-AI product path when runtime AI is unavailable.
- **Priority:** P0.
- **Acceptance:** Disabled, timeout, provider error, invalid structured response, and quota/usage-limit states are distinguishable; failures do not save malformed specs; predefined tools, templates, and existing workspaces remain available.
- **Dependencies:** FR-AI-001, FR-AI-004; FR-CORE-003.
- **Data/capability status:** Platform-approved.

### Template library

#### FR-TEMPLATE-001 — Validated template definitions
- **Requirement / purpose:** Provide reusable, coach-oriented starting points as specifications rather than separate applications.
- **Priority:** P0.
- **Acceptance:** Each template defines coaching objective, compatible game, required capabilities/data, configurable parameters, registered components, and evidence expectations; an invalid or unavailable template cannot be launched as supported.
- **Dependencies:** FR-CORE-001–003, FR-EVIDENCE-001.
- **Data/capability status:** Platform-approved; template availability depends on validated capabilities.

#### FR-TEMPLATE-002 — Configure and instantiate a template
- **Requirement / purpose:** Allow a coach to customize a validated template without changing its registered application semantics.
- **Priority:** P0.
- **Acceptance:** User-provided parameters are validated; unsupported settings are disabled with explanation; instantiation yields an editable workspace using the shared execution path; the original template remains unchanged.
- **Dependencies:** FR-TEMPLATE-001, FR-WORKSPACE-001, FR-CORE-003.
- **Data/capability status:** Platform-approved.

### Shared analytical interactions

#### FR-INTERACTION-001 — Context and game filters
- **Requirement / purpose:** Scope analytics to a relevant team/opponent, time period, and compatible game-specific dimensions.
- **Priority:** P0.
- **Acceptance:** Available filters reflect validated registered dimensions; changing a filter refreshes every compatible component; an unavailable filter value is not invented; the active context is visible and can be reset.
- **Dependencies:** FR-CORE-002, FR-CORE-004, FR-DATA-001.
- **Data/capability status:** Platform-approved; individual filter dimensions provisional.

#### FR-INTERACTION-002 — Cross-component filtering
- **Requirement / purpose:** Support coordinated exploration within one workspace.
- **Priority:** P0.
- **Acceptance:** Charts and tables support keyboard-accessible selection of a registered data point/category/event; a component can emit only declared registered filter events; subscribed compatible components update; incompatible recipients remain unchanged and expose no misleading selection; users can clear the interaction state.
- **Dependencies:** FR-CORE-002, FR-CORE-005, FR-INTERACTION-001.
- **Data/capability status:** Platform-approved.

#### FR-INTERACTION-003 — Comparison modes
- **Requirement / purpose:** Compare teams, players, periods, or supported scenarios while preserving comparable scope.
- **Priority:** P0 for LoL scouting and draft scenario comparison; P1 for advanced cross-workspace comparison.
- **Acceptance:** The compared entities and periods are explicit; incompatible filters/denominators are called out rather than presented as equivalent; missing comparison data is shown as missing; each derived result exposes Evidence DNA.
- **Dependencies:** FR-EVIDENCE-001, FR-CORE-004; game-specific capability validation.
- **Data/capability status:** Historical comparisons provisional; draft comparison deterministic under configured rules.

#### FR-INTERACTION-004 — Evidence drill-down, events, fullscreen, reset, and export
- **Requirement / purpose:** Provide consistent evidence access and basic presentation controls.
- **Priority:** P0 for evidence, historical event selection, fullscreen, and reset; P1 for permitted summary exports.
- **Acceptance:** Supported charts can open evidence or a selected historical event; fullscreen preserves context and offers an accessible exit; reset restores documented defaults; exports include only permitted summaries and their required provenance/limitations, never unrestricted raw GRID records.
- **Dependencies:** FR-EVIDENCE-001–004; export authorization and format decision.
- **Data/capability status:** Event detail and export depend on authorization and data semantics.

### League of Legends intelligence

#### FR-LOL-001 — Pick, ban, and draft-order scouting
- **Requirement / purpose:** Help staff inspect an opponent's recorded historical draft behavior.
- **Priority:** P0.
- **Acceptance:** Where validated, the workspace can summarize observed pick/ban frequency, draft order, and side context over explicit filters; outputs disclose sample size and patch/time scope; no champion preference is inferred outside eligible records; the finding links to Evidence DNA.
- **Dependencies:** FR-EVIDENCE-001; validated LoL draft records and identity/patch attribution.
- **Data/capability status:** Provisional; no GRID schema or coverage is asserted.

#### FR-LOL-002 — Role-based observed champion pools
- **Requirement / purpose:** Help coaches review champions recorded for a player/team and role context.
- **Priority:** P0.
- **Acceptance:** A role-specific pool appears only where role/player attribution is validated; usage counts are labeled as observed use, not proficiency; incomplete attribution and small samples are visible; source scope is inspectable.
- **Dependencies:** FR-EVIDENCE-001; validated player, team, role, champion, and match attribution.
- **Data/capability status:** Provisional.

#### FR-LOL-003 — Patch, side, composition, and historical performance context
- **Requirement / purpose:** Help staff investigate whether observed patterns differ by supported patch, side, composition, or historical outcome context.
- **Priority:** P0 for validated, useful subset.
- **Acceptance:** Each context dimension is exposed only when present and validated; filters are visible in every affected result; composition is described as observed, not as evidence of causal strength; a missing patch/team/outcome dimension is reported unavailable.
- **Dependencies:** FR-CORE-003–004, FR-EVIDENCE-001; validated identity, patch, composition, and outcome semantics.
- **Data/capability status:** Provisional.

#### FR-LOL-004 — Macro and objective intelligence
- **Requirement / purpose:** Provide supporting historical match context such as first objective acquisition, objective control/timing, game duration, gold difference progression, early-versus-later patterns, resource allocation, and event timelines where records support valid calculations.
- **Priority:** P0 only for capabilities validated and justified for the preparation journey.
- **Acceptance:** Every displayed metric has an approved definition and eligible-record rule; absent timestamps/values are not imputed as observed; excluded and partial records are accounted for; relevant evidence and limitations are available; unsupported metrics remain unavailable rather than showing a placeholder statistic.
- **Dependencies:** FR-CORE-004, FR-EVIDENCE-001, FR-DATA-001; validated event semantics and metric definitions.
- **Data/capability status:** Provisional; each metric requires separate validation.

### Fearless Draft Lab

#### FR-LOL-005 — Configurable series and rule profile
- **Requirement / purpose:** Let coaches set a best-of-series and the applicable deterministic draft constraints.
- **Priority:** P0.
- **Acceptance:** The user selects an explicit series length and versioned rules profile; profile identifies its source/status and configured constraints; unsupported or ambiguous rules are blocked from validation and explained; rules are not silently assumed from the game name or event.
- **Dependencies:** Approved tournament-specific rules source and a versioned rules profile.
- **Data/capability status:** Draft rule logic is deterministic once configured; official tournament rule variants remain unverified and require approval.

#### FR-LOL-006 — Game-by-game picks, bans, and legality validation
- **Requirement / purpose:** Allow coaches to plan a series draft and validate the selections against its chosen rules.
- **Priority:** P0.
- **Acceptance:** A coach can record picks and bans by game; the engine identifies duplicate, unavailable, incomplete, or rule-invalid selections; validation results cite the applied rules profile; invalid selections cannot be labeled valid.
- **Dependencies:** FR-LOL-005; approved champion identity catalog.
- **Data/capability status:** Deterministic rule capability after rules/catalog approval; no competitive outcome inference.

#### FR-LOL-007 — Fearless restrictions and remaining champion availability
- **Requirement / purpose:** Show series restrictions and the remaining legal champion choices.
- **Priority:** P0.
- **Acceptance:** Availability is recalculated deterministically after each valid selection according to the active profile; the UI differentiates global ban, already-picked, and Fearless-restricted states when rules distinguish them; profile changes trigger revalidation; contradictory state is surfaced as invalid.
- **Dependencies:** FR-LOL-005–006.
- **Data/capability status:** Deterministic once rules are approved.

#### FR-LOL-008 — Role/player pool context and pool depletion
- **Requirement / purpose:** Help staff see whether candidate series plans intersect with observed player/role pools.
- **Priority:** P0 where validated pool data exists.
- **Acceptance:** Role/player context is shown only with validated attribution and sample boundaries; pool depletion is a deterministic application of the selected rules to the explicitly defined observed pool; the UI distinguishes a coach-entered pool from a historical observed pool; missing pool data does not invalidate legal rules checking.
- **Dependencies:** FR-LOL-002, FR-LOL-005–007.
- **Data/capability status:** Mixed: rule calculation deterministic; historical pool input provisional.

#### FR-LOL-009 — Alternative branches, duplication, comparison, and stress testing
- **Requirement / purpose:** Explore and compare alternate draft choices without losing the baseline scenario.
- **Priority:** P0.
- **Acceptance:** A scenario can be duplicated into a named branch; branches keep independent editable state and rule profile version; comparison highlights changed selections and rule effects; stress testing can apply user-defined constraints but cannot produce unsupported win probabilities; invalid branches are clearly marked.
- **Dependencies:** FR-LOL-005–007; FR-INTERACTION-003.
- **Data/capability status:** Rule effects deterministic; strategic value and outcomes remain coach interpretation.

#### FR-LOL-010 — Save draft plans and briefing findings
- **Requirement / purpose:** Reuse validated scenarios in preparation sessions and coach briefs.
- **Priority:** P0.
- **Acceptance:** Draft plan saves with rule-profile version and status; reopening preserves selections and branches; a selected rule result or historical finding can be added to a Coach Brief as a deterministic rule validation or the applicable historical evidence/interpretation class; saved plans remain accessible without AI.
- **Dependencies:** FR-CORE-006, FR-COACH-001–002, FR-EVIDENCE-002.
- **Data/capability status:** Rule inputs persist as plans; any historical context remains provisional.

#### FR-LOL-011 — No fabricated draft outcome prediction
- **Requirement / purpose:** Prevent rule validation from being presented as a prediction of competitive success.
- **Priority:** P0.
- **Acceptance:** The application exposes legality and configured constraints as deterministic rule results; it does not label a hypothetical draft with a win probability or guaranteed result unless a separately approved and validated predictive specification later authorizes it; coach interpretation is labeled as such.
- **Dependencies:** FR-EVIDENCE-002; UI language review.
- **Data/capability status:** Platform-approved restriction.

### VALORANT intelligence

#### FR-VAL-001 — Tactical scouting
- **Requirement / purpose:** Support historical investigation of map performance, attack/defense, round outcomes/timelines, agent compositions, first eliminations, and economy where supported.
- **Priority:** P0 for one useful architecture-demonstrating workspace subject to data availability; expanded analytics P1.
- **Acceptance:** Each view states map/side/time filters and sample scope; an unsupported dimension is not inferred; round outcomes, agent composition, and economy are separately gated by validated data semantics; evidence is inspectable.
- **Dependencies:** FR-CORE-004, FR-EVIDENCE-001, FR-DATA-001.
- **Data/capability status:** Provisional; no event schema or coverage asserted.

#### FR-VAL-002 — Utility Explorer
- **Requirement / purpose:** Provide a spatial workspace to investigate recorded ability-cast events by map and selected context.
- **Priority:** P1 advanced; P0 workspace architecture demonstration only if a validated subset is useful and available.
- **Acceptance:** Supported filters include map, team, player, agent, ability, side, and round; users can zoom/pan, select a region, inspect historical events, and compare supported groups; density views state the aggregation and sample; missing map/event data is handled explicitly.
- **Dependencies:** FR-CORE-002, FR-INTERACTION-001–004, FR-EVIDENCE-001; validated map geometry and event attribution.
- **Data/capability status:** Provisional.

#### FR-VAL-003 — Ability-cast location semantics
- **Requirement / purpose:** Avoid visually overclaiming what a spatial event represents.
- **Priority:** P0 for any spatial visualization.
- **Acceptance:** A marker is labeled as the event's supported recorded cast location; it is not rendered as a final landing position, projectile endpoint, or effect area unless validated source semantics support that exact interpretation; tooltip and legend preserve the limitation.
- **Dependencies:** FR-VAL-002; source semantic review.
- **Data/capability status:** Restriction approved; all richer spatial semantics provisional.

#### FR-VAL-004 — Operator Profiler
- **Requirement / purpose:** Explore supported operator-related historical events by map, side, player, and round phase.
- **Priority:** P1.
- **Acceptance:** The profiler shows only validated operator-related event records and their sources; comparisons expose sample scope; it does not infer continuous movement, exact sightlines, or weapon purchasing behavior from incomplete data.
- **Dependencies:** FR-CORE-004, FR-EVIDENCE-001; validated event definitions and attribution.
- **Data/capability status:** Provisional.

### Evidence DNA

#### FR-EVIDENCE-001 — Evidence details for analytical results
- **Requirement / purpose:** Make a metric or analytical observation independently inspectable.
- **Priority:** P0.
- **Acceptance:** For each applicable result, Evidence DNA exposes metric definition and calculation method; numerator/denominator where applicable; historical sample size; applied filters; eligible records; excluded records and reasons; dataset and calculation versions; source references; and known limitations. If an item is unavailable, the UI says so instead of fabricating it.
- **Dependencies:** FR-CORE-004; validated provenance and calculation metadata.
- **Data/capability status:** Approved evidence contract; actual per-source metadata completeness provisional.

#### FR-EVIDENCE-002 — Evidence classifications
- **Requirement / purpose:** Prevent observed facts, calculations, interpretation, and hypothetical content from being conflated.
- **Priority:** P0.
- **Acceptance:** Content is explicitly classified as directly observed event, verified derived calculation, deterministic rule validation, historical association, coach-authored observation, AI-generated interpretation, hypothetical scenario, or insufficient evidence; rule validations identify their rule profile/version and are not represented as historical evidence; text labels and accessible non-color cues accompany color; no unsupported AI statement is classified as a verified calculation.
- **Dependencies:** FR-EVIDENCE-001; content provenance model.
- **Data/capability status:** Platform-approved.

#### FR-EVIDENCE-003 — Universal Evidence DNA drawer
- **Requirement / purpose:** Reuse one evidence inspection interface across games and component types.
- **Priority:** P0.
- **Acceptance:** Any applicable analytical component opens the shared drawer with that result's evidence context; source navigation preserves workspace filters and returns to the prior view; unsupported evidence fields remain identified as unavailable; no game-specific duplicate drawer is required.
- **Dependencies:** FR-EVIDENCE-001–002, FR-CORE-005.
- **Data/capability status:** Platform-approved.

#### FR-EVIDENCE-004 — Evidence access and authorized outputs
- **Requirement / purpose:** Expose evidence only through permitted UI/exports and avoid leaking restricted data.
- **Priority:** P0.
- **Acceptance:** Evidence source references resolve only for authorized users/local data context; raw restricted records are not exposed through public APIs or downloads; any approved summary export is human-reviewable and omits unauthorized raw/reconstructable content; missing authorization blocks access with an explicit state.
- **Dependencies:** FR-INTERACTION-004; identity/authorization and export policy decisions; `DATA_GOVERNANCE.md`.
- **Data/capability status:** Governance restriction approved; authorization implementation undecided.

### Coaching productivity

#### FR-COACH-001 — Match Preparation session
- **Requirement / purpose:** Organize a match-specific preparation journey.
- **Priority:** P0.
- **Acceptance:** Session stores selected game, our team, opponent, match format, historical period, applicable tournament context, objectives, checklist, findings, and linked workspaces; unavailable data/context is marked unavailable; a user can complete and reopen a session without AI.
- **Dependencies:** FR-WORKSPACE-001, FR-INTERACTION-001, FR-COACH-002; identity/context catalogs.
- **Data/capability status:** Product behavior approved; available historical context provisional.

#### FR-COACH-002 — Editable Coach Brief
- **Requirement / purpose:** Turn findings and coach-authored plans into a structured staff/player preparation document.
- **Priority:** P0 basic; advanced presentation P1.
- **Acceptance:** Brief supports opponent tendencies, historical findings, risks, draft/tactical plans, discussion points, training priorities, and supporting evidence; coaches can reorder/edit sections and notes; evidence links retain source context and classification; AI interpretations are labeled and reviewable; no finding is silently changed into fact.
- **Dependencies:** FR-EVIDENCE-001–002, FR-COACH-001, FR-LOL-010.
- **Data/capability status:** Platform-approved; linked analytical content depends on validated data.

#### FR-COACH-003 — Decision Drills
- **Requirement / purpose:** Enable coach-led review of a historical decision point without future-event leakage.
- **Priority:** P1.
- **Acceptance:** Builder selects a validated historical match/round and decision point; player view hides events after the chosen point; response is recorded before reveal; reveal labels the actual historical sequence; UI states that the actual outcome does not prove a counterfactual decision result.
- **Dependencies:** FR-EVIDENCE-001–002; validated event ordering and leakage-safe data selection.
- **Data/capability status:** Provisional; requires validated chronology and authorized records.

#### FR-COACH-004 — Strategy Playbook
- **Requirement / purpose:** Organize reusable strategies and alternatives for future preparation.
- **Priority:** P1.
- **Acceptance:** A strategy can include alternatives, linked workspaces, evidence, map annotations, and coach notes; authorship/type distinguishes coach annotation from observed event; links preserve evidence provenance; unsupported map assets are not substituted.
- **Dependencies:** FR-CORE-006, FR-EVIDENCE-002; map/annotation asset decision.
- **Data/capability status:** Product behavior proposed; map/event data provisional.

### Data operations and runtime AI

#### FR-DATA-001 — Data Hub capability and integrity status
- **Requirement / purpose:** Give authorized operators a clear view of data readiness without requiring coaches to inspect or import raw files.
- **Priority:** P0.
- **Acceptance:** For each configured dataset source, the hub reports identity/version, game availability, discovered/validated/excluded record counts when verifiable, processing status, integrity issues, registered capabilities, partial/missing capability coverage, and applicable license/status information; unknown counts are labeled unavailable; ordinary coach workflows do not require manual raw-file import.
- **Dependencies:** Approved dataset adapter and processing design; `DATA_GOVERNANCE.md`.
- **Data/capability status:** Interface requirements approved; all actual dataset counts, fields, coverage, and ingestion operations require authorized future validation.

#### FR-DATA-002 — Governed game-data ingestion and adapters
- **Requirement / purpose:** Provide a controlled ingestion/validation path and game-specific adapters so registered analytics consume validated records rather than raw files or assumed schemas.
- **Priority:** P0 for any authorized data integration.
- **Acceptance:** An authorized run records source identity/version and processing status; indexes/metadata are examined before event feeds; compressed feeds are streamed; partial event states, invalid sessions, restarted games, and reversed events are handled according to the current source instructions; only validated records enter outcome calculations; source references and exclusion reasons are retained; parser/adapter errors prevent affected capabilities from being advertised as ready; raw and derived restricted artifacts remain in approved external/ignored storage locations.
- **Dependencies:** Explicit data-access approval; current official GRID README, `AGENTS.md`, and complete `LICENSE.md` review; approved source-specific schema and retention design; NFR-GOVERNANCE-001.
- **Data/capability status:** Requirements approved; implementation, schema, metrics, and data access are not approved or verified by this specification.

#### FR-AI-001 — Provider-independent runtime AI configuration
- **Requirement / purpose:** Keep application AI separate from Junie and allow controlled provider/model configuration.
- **Priority:** P0 for Braid Studio; AI may be disabled.
- **Acceptance:** AI calls use a provider-neutral application interface; authorized operators can configure the provider and model and inspect usage status; a provider can be unavailable without disabling non-AI product paths; no credentials appear in UI logs, specs, prompts, or documentation.
- **Dependencies:** Approved provider, credentials, security, and deployment design.
- **Data/capability status:** Product behavior approved; provider and deployment not selected.

#### FR-AI-002 — Capability-aware structured generation
- **Requirement / purpose:** Ground generated workspace proposals in the currently registered capabilities and schema.
- **Priority:** P0.
- **Acceptance:** The model receives approved capability descriptions, spec schema, intent, and synthetic examples only; output is parsed as structured data and validated locally; unsupported requests are rejected or clarified; generated results cannot cause an unregistered capability to be added at runtime.
- **Dependencies:** FR-CORE-001–003, FR-STUDIO-002, FR-AI-003.
- **Data/capability status:** Product behavior approved; registry coverage provisional.

#### FR-AI-003 — Restricted data excluded from external AI
- **Requirement / purpose:** Enforce MatchBraid's stricter policy that raw or restricted/reconstructable GRID data is not sent to external AI providers.
- **Priority:** P0.
- **Acceptance:** AI request construction contains only user intent, approved capability metadata, schemas, and synthetic examples; raw records and restricted/reconstructable derivatives are excluded; automated tests using synthetic sentinels verify sensitive record payloads cannot flow into provider request construction; provider retention/training settings are not treated as an exception to this policy.
- **Dependencies:** `DATA_GOVERNANCE.md`; approved request boundary and tests.
- **Data/capability status:** Policy approved; enforcement design must be verified before AI release.

#### FR-AI-004 — Usage controls and AI-disabled mode
- **Requirement / purpose:** Keep AI usage bounded, observable, and optional.
- **Priority:** P0.
- **Acceptance:** Operators can disable runtime AI; configured usage limits and provider failures are surfaced; disabled mode leaves saved workspaces, templates, deterministic analytics, and predefined tools usable; a disabled or exhausted provider does not trigger an automatic unapproved provider fallback.
- **Dependencies:** FR-AI-001, FR-STUDIO-008; usage and privacy decision.
- **Data/capability status:** Product behavior approved; provider operations undecided.

## 4. Non-functional requirements

Targets below are proposed acceptance goals, not measured results. Performance targets must be revisited after representative data and hardware are approved and benchmarked.

#### NFR-CORRECTNESS-001 — Deterministic analytical correctness
- **Requirement:** Verified calculations produce stable, explainable outputs from the same authorized input snapshot and calculation version.
- **Purpose:** Make analytical findings reproducible rather than dependent on model output or nondeterministic presentation.
- **Priority:** P0.
- **Acceptance:** Tests assert calculations against independently reviewed synthetic fixtures, including boundaries, invalid records, and missing values; calculation version and filter/input scope are captured with each result; any permitted nondeterminism is identified and cannot change a verified metric silently.
- **Dependencies:** FR-CORE-004, FR-EVIDENCE-001.
- **Data/capability status:** Required for every metric; dataset-specific behavior provisional.

#### NFR-PROVENANCE-001 — Traceability and analytical transparency
- **Requirement:** Preserve evidence from source through calculation and presentation.
- **Purpose:** Allow coaches to inspect why a value is present and how it was derived.
- **Priority:** P0.
- **Acceptance:** Every verified derived result can be traced to dataset/version, calculation/version, applied filters, eligible and excluded inputs/reasons, and source references where available; unavailable lineage is surfaced instead of fabricated.
- **Dependencies:** FR-EVIDENCE-001; authorized source adapters.
- **Data/capability status:** Approved requirement; actual source traceability provisional.

#### NFR-EXTENSIBILITY-001 — Capability extensibility
- **Requirement:** Add a game-specific capability through registered contracts without forking shared rendering, workspace, or evidence infrastructure.
- **Purpose:** Support additional validated analytics while preserving game-specific semantics.
- **Priority:** P0.
- **Acceptance:** A representative synthetic capability can be registered and validated without adding a parallel workspace engine; compatibility tests reject wrong-game and invalid parameter use; shared interface changes require explicit contract/version updates.
- **Dependencies:** FR-CORE-002, FR-CORE-007.
- **Data/capability status:** Platform-approved; no future data support implied.

#### NFR-REUSE-001 — Shared implementation across entry points
- **Requirement:** Avoid implementing tools, templates, and generated workspaces as separate application stacks.
- **Purpose:** Reduce behavior drift and improve maintainability.
- **Priority:** P0.
- **Acceptance:** Contract tests demonstrate that equivalent validated workspace specs from all three entry paths use the same validator, query executor, component registry, evidence service, renderer, interactions, and persistence API; deviations require documented, registered specialized components.
- **Dependencies:** FR-CORE-001–006.
- **Data/capability status:** Platform-approved.

#### NFR-ACCESSIBILITY-001 — Accessible interaction and information
- **Requirement:** Provide keyboard-operable controls, visible focus, readable contrast, and non-color status distinctions.
- **Purpose:** Make dense analytical applications usable by people with varied access needs.
- **Priority:** P0.
- **Acceptance:** Target WCAG 2.2 AA for supported screens; keyboard tests cover navigation, workspace editing, dialogs/drawers, filters, and charts' essential actions; focus is visible; text/status are not color-only; contrast is checked for actual token pairs and chart labels; reduced-motion preference is respected.
- **Dependencies:** Design system and component library.
- **Data/capability status:** Not data-dependent; target requires design and test validation.

#### NFR-SECURITY-001 — Safe declarative execution
- **Requirement:** Treat workspace specs and AI outputs as untrusted input.
- **Purpose:** Prevent generated content from executing arbitrary code, SQL, or unsafe component actions.
- **Priority:** P0.
- **Acceptance:** Schema validation uses allowlisted identifiers and parameter contracts; unknown executable fields/expressions and unrestricted SQL are rejected; tests cover malformed, oversized, and wrong-version specs; sensitive values are redacted from errors/logs.
- **Dependencies:** FR-CORE-003–004, FR-AI-002.
- **Data/capability status:** Platform requirement; security design review required.

#### NFR-PRIVACY-001 — Restricted-data and credential handling
- **Requirement:** Keep credentials, personal information, and restricted/reconstructable data out of unauthorized persistence, logging, export, and AI context.
- **Purpose:** Protect users and comply with project and source restrictions.
- **Priority:** P0.
- **Acceptance:** Secrets are stored only through an approved secret mechanism; logs/telemetry and exports are reviewed for sensitive content; restricted data stays outside version control and public APIs; AI payload tests verify the FR-AI-003 boundary; retention and deletion rules are documented before collection begins.
- **Dependencies:** FR-AI-003, FR-EVIDENCE-004; deployment and retention decisions.
- **Data/capability status:** Policy approved; implementation requires security and authorization review.

#### NFR-PERFORMANCE-001 — Responsive local analytical interaction
- **Requirement:** Keep common interactions responsive on the eventual supported local demonstration profile.
- **Purpose:** Allow coaches to explore rather than wait through each filter or draft edit.
- **Priority:** P0 proposed target.
- **Acceptance:** Proposed initial targets: p95 workspace open ≤3 seconds, p95 filter refresh ≤2 seconds, and p95 deterministic draft-rule validation ≤100 ms on a documented reference machine and representative approved test workload; report cold/warm runs and sample size; revise targets only with recorded benchmark evidence and approval.
- **Dependencies:** Dataset scale, hardware profile, renderer, query engine.
- **Data/capability status:** Unmeasured proposed targets; no claim that current environment or future GRID data meets them.

#### NFR-ERROR-001 — Explicit failure and missing-data recovery
- **Requirement:** Recover safely from unavailable data, partial coverage, invalid inputs/specs, provider failure, and processing errors.
- **Purpose:** Preserve trust and allow non-AI work to continue.
- **Priority:** P0.
- **Acceptance:** Each failure state is distinguishable from a valid empty result; user can retry or revise where appropriate; partial output identifies its scope; last saved workspace remains intact after failed save; no failure path inserts sample or fabricated production values.
- **Dependencies:** FR-CORE-003, FR-STUDIO-008, FR-DATA-001; screen-state patterns.
- **Data/capability status:** Platform-approved.

#### NFR-TESTABILITY-001 — Testable contracts
- **Requirement:** Provide automated tests for business rules, analytical logic, reusable component contracts, invalid inputs, and missing data.
- **Purpose:** Catch correctness regressions at module boundaries.
- **Priority:** P0.
- **Acceptance:** Public automated fixtures are synthetic and provenance-reviewed; deterministic rules/calculations have positive, negative, boundary, and missing-input cases; shared workspace entry paths have contract tests; data parsers are tested only after approved schemas are documented; test reports distinguish pass/fail/skip/unrun.
- **Dependencies:** FR-CORE-001–004, data and rules specifications.
- **Data/capability status:** Not dependent on actual GRID data for contract tests.

#### NFR-MAINTAINABILITY-001 — Modular maintainable product
- **Requirement:** Keep shared platform concerns separate from game-specific rules, analytics, data adapters, and presentation.
- **Purpose:** Enable focused changes without duplicating capabilities or coupling unrelated games.
- **Priority:** P0.
- **Acceptance:** Architecture review can identify owners/contracts for workspace engine, registries, game modules, data adapter, and UI; game-specific logic is tested at its contract; dependencies are justified; no parallel engine is added without an approved decision record.
- **Dependencies:** Architecture approval; FR-CORE-007, NFR-REUSE-001.
- **Data/capability status:** Not data-dependent.

#### NFR-LOCAL-DEV-001 — Reproducible local development
- **Requirement:** Support a documented, repeatable local setup and test workflow without embedding restricted data or credentials in the repository.
- **Purpose:** Enable contributors and judges to reproduce the approved synthetic/demo workflow.
- **Priority:** P0 for delivered MVP.
- **Acceptance:** Setup requirements and commands are documented after stack approval; automated checks run from a clean approved environment; synthetic fixture mode is explicit and labeled; external authorized data path and provider credentials are not required for non-AI synthetic workflows.
- **Dependencies:** Technology, packaging, and demo-mode decisions; data governance.
- **Data/capability status:** Demo fixtures synthetic; real-data mode conditional on authorization.

#### NFR-GOVERNANCE-001 — Data and license lifecycle compliance
- **Requirement:** Enforce dataset provenance, access purpose, retention, and authorized-period boundaries.
- **Purpose:** Prevent a technically functional product from exceeding legal or project authorization.
- **Priority:** P0 for any restricted-data integration.
- **Acceptance:** Before a data connector is enabled, current license/agent requirements and permitted purpose/period are recorded; restricted and derived records are not committed, uploaded, redistributed, or retained beyond permission; operational behavior on permission end/revocation is specified and tested; no claim of continued right is inferred from retained files.
- **Dependencies:** `DATA_GOVERNANCE.md`, approved access, implementation operations.
- **Data/capability status:** Governance rules approved; current data access not approved by this specification.

#### NFR-DEMO-001 — Reproducible, judge-accessible demonstration
- **Requirement:** Provide a reliable demonstration path that does not depend on unapproved data, external credentials, or an available AI provider.
- **Purpose:** Demonstrate useful coaching behavior without weakening product safeguards.
- **Priority:** P0 for a hackathon MVP; exact competition delivery obligations are outside product requirements.
- **Acceptance:** A documented clean setup can launch an explicitly identified synthetic or otherwise authorized dataset mode; the primary LoL preparation and draft flow can be demonstrated without AI; unavailable capabilities and synthetic data are clearly labeled; failure/restart instructions are documented; all assets and data used are reviewed for rights.
- **Dependencies:** NFR-LOCAL-DEV-001, FR-LOL-005–010; approved demo data and competition rules.
- **Data/capability status:** Synthetic mode feasible in principle; real GRID demonstration remains conditional on current authorization/license.

## 5. Requirement dependency summary

- **Workspace foundation:** FR-CORE-001 → FR-CORE-002/003 → FR-CORE-004 → FR-CORE-005 → FR-CORE-006. Every tool/template/generated path depends on this shared chain.
- **Braid Studio:** FR-AI-001/002/003 → FR-STUDIO-001/002 → core validation and renderer → FR-STUDIO-004/005/007. FR-STUDIO-008 and FR-AI-004 keep the non-AI path available.
- **Evidence:** FR-EVIDENCE-001 is a dependency of historical metrics, comparisons, map views, evidence drill-down, and brief findings. FR-EVIDENCE-002 identifies content classes; FR-EVIDENCE-003 provides the shared UI; FR-EVIDENCE-004 gates access/outputs.
- **LoL:** Scouting depends on validated identities, patch/draft fields, and source provenance. Macro metrics need independent semantic validation. Fearless Draft rule behavior depends on an approved tournament rules profile, not on GRID data; observed role/pool context has separate provisional data dependencies.
- **VALORANT:** The shared workspace foundation is reusable; every map, event, agent, side, economy, cast-location, and operator metric requires independent source-semantic and coverage validation.
- **Coaching artifacts:** Match Preparation organizes workspaces and context; Coach Brief consumes classified findings; Decision Drills additionally require leakage-safe event ordering; Playbook map annotations require licensed map assets.
- **Data operations:** FR-DATA-001/002 and governance approvals precede any restricted source adapter or metric capability; the Data Hub cannot establish access permission by itself.

## 6. Proposed technical direction — not finalized

The issue proposes this direction pending compatibility checks and detailed architecture approval. No dependencies or package versions are selected by this specification.

| Area | Preferred direction | Status / decisions still required |
|---|---|---|
| Frontend | Vue 3, TypeScript strict mode, Vite, Tailwind CSS, shadcn-vue, Pinia | Proposed; verify compatibility, accessibility, licensing, and component fit |
| Charts and layout | Apache ECharts, Grid Layout Plus, SVG/Canvas spatial views | Proposed; verify keyboard/accessibility, interaction, performance, and data semantics |
| Backend | Python, FastAPI, Pydantic, `uv` | Proposed; verify runtime compatibility and API/security boundaries |
| Analytics | DuckDB, Apache Parquet, streaming compressed event processing | Proposed; actual schema and license workflow require prior approval/validation |
| Persistence | SQLite and versioned migrations | Proposed; decide user model, retention, backup, concurrency, and spec migration |
| Testing | `pytest`, Vitest, Playwright, synthetic fixtures | Proposed; establish contract and end-to-end coverage after stack approval |
| Infrastructure | Modular monolith, monorepo, Docker Compose where appropriate, GitHub Actions | Proposed; container use depends on environment, deployment, and reproducibility needs |

Do not add microservices, Kubernetes, Redis, a vector database, or other infrastructure without a demonstrated requirement and approval. The approved conceptual architecture does not settle process boundaries, API contracts, storage schema, auth, hosting, or package versions.

## 7. Data-dependent assumptions and validation gates

1. No GRID schema fields, counts, record quality, or historical coverage are claimed by this document. The official data repository remains separate and restricted.
2. Before any authorized exploration, reread the current official GRID README, `AGENTS.md`, and complete `LICENSE.md`; confirm the permitted purpose and period. Follow the project policy not to send raw/restricted GRID data to external AI providers.
3. Validate source identity, game/patch/team/player/role attribution, valid/invalid sessions, event reversals/restarts, partial states, timestamps, and source references according to current official instructions. Never infer availability from a proposed metric name.
4. Validate each candidate metric's denominator, eligible records, exclusions, missingness, event semantics, and calculation reproducibility before registering it as supported.
5. Treat observed champion/agent/weapon usage as recorded usage, not player proficiency. Treat historical association as non-causal. Do not infer counterfactual outcomes or unvalidated win probabilities.
6. Confirm tournament-specific draft rules from an authoritative current source before shipping a rules profile. Keep the ruleset version/source attached to each scenario.
7. Review all source/license restrictions, permitted demonstration outputs, map assets, logos, and other third-party IP before public demonstrations or exports.

## 8. Outstanding product and technical decisions

- Approve this requirements draft and establish a change process for requirement IDs/status.
- Confirm the MVP acceptance boundary and sequence; P0 spans substantial platform, primary game, AI, productivity, and a conditional secondary-game workspace.
- Validate coach jobs and whether session/brief artifacts match staff practice; decide single-user/local versus authenticated shared usage.
- Decide ownership, permissions, search scope, archive retention, workspace sharing, and meaningful version retention.
- Approve `WorkspaceSpec` schema/versioning, registry identifiers and contracts, query API, and migration policy.
- Decide supported browser/platform, deployment target, authentication needs, secret management, observability, backups, and retention/deletion.
- Confirm authorized dataset availability, post-hackathon access limits, data source attribution, and which capabilities can be validated.
- Approve tournament draft profiles, champion catalog ownership, and how coach-authored pools differ from historical observed pools.
- Decide export formats and review controls; all outputs must remain within current source/data permissions.
- Evaluate the preferred technology direction against the development environment, product requirements, licenses, accessibility, and performance before selecting dependencies.
- Decide how synthetic demo records will be authored, provenance-reviewed, labeled, and kept clearly separate from restricted data.

## 9. MVP boundary and delivery risk

P0 includes the shared app shell and core workspace engine; deterministic analytics and Evidence DNA; template and AI-assisted generation; LoL scouting and Fearless Draft; match preparation and Coach Brief; and a conditional useful VALORANT workspace. The requirements are intentionally not a promise that all can be built in a hackathon period.

Key risks are unresolved data authorization/coverage, unverified tournament rules, broad P0 scope, AI-provider/security decisions, uncertain user validation, and local Docker unavailability noted in the existing engineering journal. Prioritize a small end-to-end, evidence-backed LoL preparation journey over breadth. If scope must change, record explicit owner approval, affected requirement IDs, and a truthful status; do not silently relabel omitted behavior as complete.