# MatchBraid Design System and Screen Specification

**Status:** Phase 1 design specification draft for owner review. This defines the intended visual language, reusable layouts/components, and screen behavior; no UI is implemented. Product requirements and capability/data status are in [`PRODUCT.md`](PRODUCT.md) and [`REQUIREMENTS.md`](REQUIREMENTS.md). All analytical content remains subject to [`DATA_GOVERNANCE.md`](DATA_GOVERNANCE.md).

## 1. Design goals

- Present a professional, desktop-first coaching and analytics workspace rather than a game-themed control panel.
- Keep dense analysis legible through clear hierarchy, compact but breathable spacing, and stable component behavior.
- Make the current game, team/opponent, time range, filters, sample scope, and evidence status easy to inspect.
- Reuse a coherent shell, layouts, components, and interaction patterns across League of Legends, VALORANT, and non-game-specific resources.
- Use dark surfaces with restrained purple accents; do not make color the only signal for evidence category, data quality, or validity.
- Treat supported evidence, deterministic rule validations, coach-authored notes, AI interpretations, and hypothetical scenarios as different content classes.

## 2. Visual identity and tokens

### Brand

- **Name:** MatchBraid
- **Tagline:** Build your advantage.
- **Character:** focused, analytical, calm, trustworthy, and useful to a coaching staff.
- Avoid excessive glow, animated backgrounds, esports clichés, decorative game UI, or effects that compete with evidence.

### Color tokens

The following values are the requested initial palette. Their use does not by itself establish accessibility; actual text size, foreground/background pairs, chart states, and focus indicators must be tested in the implemented interface.

| Token | Value | Intended use |
|---|---|---|
| Application background | `#0B0D18` | Page and workspace canvas foundation |
| Sidebar | `#101321` | Primary navigation rail/panel |
| Surface | `#161B2E` | Cards, panels, and component containers |
| Elevated surface | `#22283D` | Menus, drawers, popovers, and selected overlays |
| Border | `#2D3348` | Non-interactive grouping and separation; not the sole focus indicator |
| Primary | `#8B5CF6` | Primary actions and restrained emphasis |
| Secondary accent | `#A855F7` | Secondary emphasis, not interchangeable with data-category colors |
| Primary text | `#F3F4F6` | Headings, body copy, and key values |
| Secondary text | `#A1A1B5` | Supporting labels and descriptive text |
| Success | `#10B981` | Positive state with text/icon label |
| Warning | `#F59E0B` | Caution state with text/icon label |
| Error | `#EF4444` | Error state with text/icon label |
| Information | `#38BDF8` | Informational state with text/icon label |

An initial sRGB contrast calculation for the supplied palette found primary text `#F3F4F6` at 13.26:1 or higher on all four base surfaces, and secondary text `#A1A1B5` at 5.75:1 or higher. Purple is not suitable for all small text uses: `#8B5CF6` measures 4.03:1 on Surface and 3.45:1 on Elevated; `#A855F7` measures 4.31:1 and 3.69:1 respectively. Use text tokens for small text on those surfaces, keep accent text to pairings that pass applicable contrast requirements, and validate every actual pair after implementation. Accent contrast is not a substitute for non-color evidence labels or visible focus.

### Typography

- **Interface and content:** Inter, with a sans-serif fallback.
- **Technical values:** JetBrains Mono for identifiers, calculation versions, source references, and technical metadata; do not use it for long coaching prose by default.
- Use a clear type scale with distinguishable page title, section title, component title, label, value, and supporting text. Preserve readable line height and avoid truncating evidence-critical labels without an accessible full value.
- Numeric values use consistent alignment and explicit units/denominators where applicable. Do not format a value in a way that implies more precision than its calculation supports.

## 3. Layout and navigation system

### Shared layouts

| Layout | Responsibility | Reused by |
|---|---|---|
| Application shell | Persistent app navigation, active context, page region, global status, and responsive navigation behavior | Command Center, workspaces, game screens, Data Hub, settings, product editors |
| Analytical workspace | Workspace header, context filter bar, canvas, component containers, and evidence/inspector overlays | LoL/VALORANT intelligence, Utility Explorer, Operator Profiler, saved and generated tools |
| Three-panel workspace editor | Capability/context panel, editable canvas/preview, and component/spec inspector | Braid Studio and Specification Inspector where editing is enabled |
| Resource library | Search/filter controls, resource cards or table, and archive/empty states | My Workspaces, Template Library, Strategy Playbook, Evidence Explorer |
| Historical event detail | Event/match context, timeline or map, event selection, and source/evidence access | Historical Match Detail, Decision Drill Player, event selection panels |
| Evidence inspection | Shared Evidence DNA drawer or full page, evidence class, calculation/lineage, source and limitations | Every analytical workspace and Evidence Explorer |
| Structured document editor | Outline/navigation, editable content, linked findings, save state, and preview | Coach Brief Editor, Strategy Detail, drill authoring |
| Settings | Grouped settings navigation, form content, save/error feedback | Settings and Data Hub administration subviews where appropriate |
| Authentication | Focused sign-in/session action with safe return route and privacy explanation | Auth-enabled deployments only; not a default gate for an isolated local judge demo |

### Navigation model

Use a persistent shell with a small number of top-level destinations grouped by coach task: **Home**, **Prepare**, **Workspaces**, **Templates**, **Evidence**, **Playbook**, and **Settings**. Show **Data Hub** only to users with an approved operational role or local development access. Game-specific destinations open through preparation or workspace context rather than duplicating every game screen as a permanent top-level route. Preserve breadcrumbs or a clear back action in nested editor, drill, historical-event, and evidence views.

The active game/team/opponent/period context must be visible wherever it applies. Navigating into a linked workspace or evidence drawer preserves context; returning restores the user's prior filters and selection. Avoid implying that global context applies to a component when it does not.

### Responsive behavior

Desktop is the primary target: the application shell, analytical canvas, and three-panel editor should fit the staff workflow without hiding essential evidence. At narrower widths, navigation may collapse, editor panels may become sequential tabs/drawers, and multi-column layouts may stack; focus and selection must be preserved. Data tables and spatial workspaces must provide a usable overflow/alternate interaction rather than silently clipping essential information. No exact breakpoint values are fixed before prototype testing.

## 4. Reusable component catalog

All components are registered/configurable and consume typed inputs. The following catalog is a design contract, not an instruction to over-generalize game-specific semantics. Specialized game logic remains behind registered, game-aware components.

| Component | Responsibility and configurable properties | Interactions and reuse |
|---|---|---|
| `AppShell` | Navigation groups, active route, current game/context summary, global status, content region | Route navigation, collapse/expand, keyboard skip-to-content; all authenticated or local product screens |
| `SidebarNavigation` | Grouped route items, active item, role-available destinations, compact mode | Keyboard navigation, expand/collapse, active route announcement; shared application shell |
| `WorkspaceHeader` | Workspace title, game/type, saved/dirty state, owner/authorship, actions | Rename, save, duplicate, archive, inspect spec, open evidence/help; all workspace variants |
| `ContextFilterBar` | Supported team/opponent, period, patch/map/side/round and other registered dimensions | Apply/reset filters and show active scope; filter options are only available when backed by validated dimensions |
| `WorkspaceCanvas` | Grid/layout definition, responsive columns, empty/unsupported component slots | Reorder, resize, focus, add or select components; common renderer for tools/templates/generated workspaces |
| `ComponentContainer` | Registered component ID, title, size, state, evidence association, controls | Select, move, resize, configure, fullscreen, remove, open evidence; shared wrapper for analytical components |
| `ComponentInspector` | Component configuration schema, current values, validation and capability notes | Edit typed parameters, validate, preview or cancel; Studio and workspace editing |
| `MetricCard` | Metric label, value, unit, comparison, status, sample label, evidence reference | Open Evidence DNA or associated records; only registered metrics and valid denominators |
| `TimeSeriesChart` | Time interval, series, scale, unit, missing-data policy, annotations | Select interval/series, cross-filter, inspect event/evidence, fullscreen; metrics with validated time semantics |
| `ComparisonChart` | Comparable entities, aligned dimensions, measures, sample scope | Select/highlight entity and compare; explicitly indicates non-comparable filters/denominators |
| `DistributionChart` | Category/grouping, count or validated measure, ordering, missing categories | Select category, filter compatible components, inspect eligible sample; observed distributions only |
| `DataTable` | Registered columns, sorting, page/window size, row labels, empty policy | Sort, filter, select row, keyboard navigate; source references and permitted summaries only |
| `TacticalMap` | Licensed/approved map asset, coordinate transform, layers, event types, legend | Pan/zoom, select region/event/layer, reset viewport; game-specific map semantics validated separately |
| `SpatialHeatmap` | Region/grid aggregation, filter scope, normalization, sample threshold, legend | Zoom/pan, select region, inspect underlying eligible events; aggregation and sample always explained |
| `EventTimeline` | Ordered events, time unit, event types, selected point, visible range | Scrub/select event, filter, open detail; chronology and future-hiding mode explicitly controlled |
| `PlayerProfile` | Selected player, validated roles, observed history, metric set, sample window | Select game/role/period and inspect provenance; usage must not be phrased as proficiency |
| `ChampionPoolMatrix` | Player/team, validated role attribution, champion rows, observed usage/sample limits | Filter/select champion/role, compare pools; displays observed picks only and pool provenance |
| `AgentCompositionMatrix` | Map/side, agent composition, period, sample size and supported outcome dimensions | Filter/select composition and inspect evidence; composition is association, not causal proof |
| `DraftSelectionBoard` | Series length, rules profile/version, game slots, picks/bans, catalog availability | Select/ban, validate, branch, undo/reorder only where rules permit; deterministic rule feedback |
| `ScenarioBranch` | Baseline/branch identifiers, changed selections, validation state, labels | Duplicate, rename, compare, select active branch; preserves independent scenario state and rule version |
| `EvidenceDrawer` | Evidence class, metric/rule definition, sample, filters, exclusions, versions, sources, limitations | Open/close, follow source reference, copy permitted summary; universal Evidence DNA interface; rule validations identify the ruleset/version and remain distinct from historical evidence |
| `FindingCard` | Finding text, evidence class, author/source, sample note, links | Review, edit coach-authored copy, add to brief/playbook; AI interpretations remain labeled |
| `ResourceCard` | Resource type, title, game, date, archive/status, tags, capability/data needs | Open, duplicate, archive/restore, add to preparation; libraries and linked-resource pickers |
| `DataQualityIndicator` | Readiness status, coverage level, issue count, last validation, available capabilities | Open details or retry authorized validation; never implies unavailable is zero |
| `DataLineageView` | Dataset/source version, processing/calculation versions, references, exclusions, chain | Expand lineage, inspect eligible source details under authorization; Evidence DNA and Data Hub |
| `SpecificationInspector` | Read-only or edit mode, schema version, registered IDs, validation findings, diff | Inspect, validate, copy permitted spec representation, edit via typed controls; never runs source text |

## 5. Screen inventory and reuse map

The screen inventory is a product route/content inventory, not a requirement for 25 independent implementations. Each entry states purpose, content, reusable layout/components, navigation/actions, and screen-specific loading, empty, error, and acceptance behavior. Shared state definitions in §6 apply in addition.

### 1. Command Center
- **Purpose/content:** Starting point for today's preparation, recent workspaces/briefs, upcoming preparation tasks, and data/capability readiness summary; no unverified analytical insight is auto-generated.
- **Reuse/navigation/actions:** Application shell + resource cards + data-quality indicator; entry to Match Preparation, recent workspace, templates, and briefs; user resumes or creates preparation.
- **Loading / empty / error:** L: shell and named summary skeletons; E: first-use guidance and explicit create actions; X: each unavailable panel identifies the failing source and leaves other panels usable.
- **Acceptance:** User can start or resume preparation without AI and can distinguish empty data coverage from zero-valued results.

### 2. Match Preparation Setup
- **Purpose/content:** Define a preparation session's game, teams, opponent, series format, historical period, available tournament context, and objectives.
- **Reuse/navigation/actions:** Application shell + structured form + context filter controls; enters from Home and continues to Match Preparation Overview; create/save, cancel, or choose valid context.
- **Loading / empty / error:** L: available game/context options load independently; E: unavailable options are marked, with no fabricated catalog entries; X: validation identifies the field and retains user input.
- **Acceptance:** Required selections and unavailable context are explicit; user may proceed only with a valid minimum session and can revise it later.

### 3. Match Preparation Overview
- **Purpose/content:** Coordinate checklist, objectives, linked workspaces, saved findings, and readiness for one preparation session.
- **Reuse/navigation/actions:** Application shell + workspace header + context bar + resource/finding cards + data-quality indicator; links to LoL/VAL intelligence, Fearless Draft, and Coach Brief; add investigation, complete checklist, open or link workspace.
- **Loading / empty / error:** L: per-section skeletons retain session identity; E: actionable empty checklist/findings states; X: failed linked resource is identified without clearing saved session content.
- **Acceptance:** Staff can see session context and resume a meaningful AI-free preparation workflow.

### 4. Braid Studio
- **Purpose/content:** Generate and visually customize a workspace using natural-language intent, capability feedback, validated spec, and live preview.
- **Reuse/navigation/actions:** Three-panel editor + prompt + capability catalog + WorkspaceCanvas + ComponentInspector + SpecificationInspector; opens from Home, Templates, or workspace editor; prompt, clarify, add/remove/configure/reorder/resize, preview, save, cancel.
- **Loading / empty / error:** L: distinct generation and preview progress with cancellable state; E: prompt guidance and available capabilities, not fake starter metrics; X: provider/validation/preview errors are separate and preserve last saved version.
- **Acceptance:** Unsupported intent is explained; only validated registered components preview; manual tools remain available if AI fails or is disabled.

### 5. League of Legends Intelligence
- **Purpose/content:** Declarative workspace for validated draft scouting, observed pools, supported patch/side/composition context, and macro/objective findings.
- **Reuse/navigation/actions:** Analytical workspace + champion pool matrix + comparison/distribution/time series/table + evidence drawer; opened from Match Preparation or Workspaces; filter, compare, inspect source, add supported finding to Coach Brief.
- **Loading / empty / error:** L: current filter context remains visible; E: distinguish no eligible history from insufficient sample and unsupported capability; X: failed metric component does not mask other components.
- **Acceptance:** Every visible result states observed scope and sample and opens Evidence DNA; unsupported candidate metrics remain unavailable.

### 6. Fearless Draft Lab
- **Purpose/content:** Build a multi-game draft plan under a selected, versioned rule profile; see rule validity, remaining availability, optional observed pool context, and scenario alternatives.
- **Reuse/navigation/actions:** Analytical workspace + DraftSelectionBoard + ScenarioBranch + ChampionPoolMatrix + evidence/finding cards; opened from preparation or LoL Intelligence; configure series/rules, pick/ban, validate, duplicate branch, save, add to brief.
- **Loading / empty / error:** L: load approved rules/catalog independently; E: no profile/catalog blocks validation with a clear setup state; X: invalid/unsupported rules profile never falls back silently.
- **Acceptance:** Rule results are deterministic and profile-labeled; no win probability or guaranteed competitive result appears.

### 7. Draft Scenario Comparison
- **Purpose/content:** Compare selected Fearless Draft branches, changed picks/bans, rule outcomes, and explicitly sourced pool context.
- **Reuse/navigation/actions:** Shared comparison layout + ScenarioBranch + DraftSelectionBoard + FindingCard/EvidenceDrawer; launched from Draft Lab; select branches, inspect differences, return to a branch, save comparison.
- **Loading / empty / error:** L: branch status visible; E: request at least two compatible branches; X: mismatched rules versions are flagged and not presented as equivalent.
- **Acceptance:** Differences and rule versions are explicit; no unsupported outcome ranking is implied.

### 8. VALORANT Intelligence
- **Purpose/content:** Shared-workspace scouting for only validated map/side, round, agent, event, or economy capabilities.
- **Reuse/navigation/actions:** Analytical workspace + AgentCompositionMatrix + DataTable/ComparisonChart/EventTimeline + EvidenceDrawer; opened from preparation or Workspaces; filter, compare, inspect and save findings.
- **Loading / empty / error:** L: show data/capability status; E: label unavailable metrics and insufficient sample distinctly; X: unsupported event sources produce per-component errors, not invented summaries.
- **Acceptance:** At least one useful registered workspace is required for MVP only if authorized data supports it; all results expose scope and evidence.

### 9. Utility Explorer
- **Purpose/content:** Spatial inspection of validated historical ability-cast events by map/team/player/agent/ability/side/round.
- **Reuse/navigation/actions:** Analytical workspace + TacticalMap + SpatialHeatmap + ContextFilterBar + EventTimeline + EvidenceDrawer; opened from VALORANT Intelligence or a template; pan/zoom, region-select, compare, select event, inspect evidence.
- **Loading / empty / error:** L: map asset and event data load independently; E: no events/unsupported map shows labeled state; X: coordinate or map-version mismatch prevents spatial plotting and explains why.
- **Acceptance:** Cast markers mean only the validated recorded location; no landing/effect semantics are implied without evidence.

### 10. Operator Profiler
- **Purpose/content:** Inspect validated operator-related events by map, side, player, and round phase.
- **Reuse/navigation/actions:** Analytical workspace + TacticalMap (if supported) + EventTimeline + ComparisonChart + EvidenceDrawer; opened from VALORANT Intelligence; filter, compare, inspect event evidence.
- **Loading / empty / error:** L: selected map/context retained; E: no validated operator events remains distinct from no match data; X: missing event semantics blocks unsupported visual inference.
- **Acceptance:** Does not infer continuous movement, exact sightlines, or weapon purchasing behavior from incomplete data.

### 11. Evidence Explorer
- **Purpose/content:** Search and review available classified findings, calculations, source lineage, and limitations.
- **Reuse/navigation/actions:** Resource library + Evidence inspection layout + FindingCard + EvidenceDrawer + DataLineageView; linked from navigation and analytical components; filter by supported metadata, inspect, return to source workspace.
- **Loading / empty / error:** L: result list skeleton with active filter retained; E: no evidence matches yields reset action; X: inaccessible source is identified without fabricating a citation.
- **Acceptance:** Each item preserves evidence class and returns to its originating context where authorized.

### 12. My Workspaces
- **Purpose/content:** Find and manage saved workspaces, drafts, generated workspaces, and archive.
- **Reuse/navigation/actions:** Resource library + ResourceCard + search/filter controls; application navigation destination; open, create, rename, duplicate, edit, archive/restore, inspect spec.
- **Loading / empty / error:** L: library skeleton; E: create from predefined tool, template, or Studio without AI; X: failed persistence/search preserves last known local state and explains recovery.
- **Acceptance:** Search/filter, archive status, and supported opening paths are clear; duplicate is a distinct resource.

### 13. Template Library
- **Purpose/content:** Discover validated templates by coaching objective, game, required capability, and data availability.
- **Reuse/navigation/actions:** Resource library + ResourceCard + DataQualityIndicator; opened from navigation, Home, or workspace creation; inspect requirements, configure, instantiate, preview.
- **Loading / empty / error:** L: template definitions and capability coverage load separately; E: explain no available templates and offer non-AI creation; X: invalid template is blocked with its validation reason.
- **Acceptance:** Each template communicates objective, game, components, configuration, evidence requirements, and data dependencies before use.

### 14. Specification Inspector
- **Purpose/content:** Explain a workspace's schema version, registered components/metrics/capabilities, parameter values, validation results, and meaningful version changes.
- **Reuse/navigation/actions:** Inspector layout + SpecificationInspector + DataLineageView where applicable; opened from workspace header, Studio, or version history; inspect, compare versions, validate, copy permitted declarative spec representation.
- **Loading / empty / error:** L: spec/version metadata loads before detailed diff; E: no selected workspace prompts navigation back; X: malformed/unknown version is read-only and identified, never executed.
- **Acceptance:** No arbitrary code execution or unrestricted SQL editor is provided; validation issue links to its field/component.

### 15. Data Hub
- **Purpose/content:** Operational view of configured dataset identity/version, processing/integrity status, discovered/validated/excluded counts when known, license information, and capability coverage.
- **Reuse/navigation/actions:** Application shell + settings/operations layout + DataQualityIndicator + DataLineageView + DataTable; role-gated navigation; inspect status, review issues, run only approved local validation operations.
- **Loading / empty / error:** L: each source reports its own state; E: no source configured is not presented as zero records; X: processor/license/access failure is explicit and disables affected capabilities.
- **Acceptance:** Unknown counts stay unknown; coaches do not need raw file import; this screen does not grant data permission.

### 16. Coach Brief Editor
- **Purpose/content:** Create an editable preparation document of tendencies, supported findings, risks, plans, discussion/training points, and evidence.
- **Reuse/navigation/actions:** Structured document editor + FindingCard + EvidenceDrawer + WorkspaceHeader; reached from preparation or selected finding; add/reorder/edit/remove sections, attach evidence, save, preview.
- **Loading / empty / error:** L: outline and body status separate; E: provide structured blank brief without synthetic findings; X: unsaved edits remain recoverable and failed evidence links are labeled.
- **Acceptance:** Coach-authored notes and AI interpretations remain attributable/classified; linked evidence retains scope and limitations.

### 17. Coach Brief Presentation
- **Purpose/content:** Present a saved brief in a focused read-only or presenter-oriented layout for staff review.
- **Reuse/navigation/actions:** Structured document preview + evidence references + accessible navigation; opened from editor; page/section navigation, fullscreen, return to editor.
- **Loading / empty / error:** L: brief and linked assets show status; E: empty brief returns to editing; X: unavailable linked finding remains labeled, not replaced with a statistic.
- **Acceptance:** Presentation preserves authorship, evidence class, limitations, and permitted data scope; fullscreen is keyboard-exitable.

### 18. Decision Drill Builder
- **Purpose/content:** Select an authorized historical match/round and decision point, define prompt, hidden future segment, response capture, and reveal behavior.
- **Reuse/navigation/actions:** Structured editor + Historical event detail + EventTimeline + DataLineageView; reached from Playbook or preparation; choose point, preview visible information, save, launch drill.
- **Loading / empty / error:** L: source and chronology validated before event selection; E: no eligible chronological records disables creation; X: uncertain ordering or access blocks drill generation.
- **Acceptance:** Preview proves future events are hidden before the decision point; source and chronology constraints are visible.

### 19. Decision Drill Player
- **Purpose/content:** Present only information available at the selected historical decision point, collect a coach/player response, then reveal the actual historical sequence.
- **Reuse/navigation/actions:** Historical event detail + EventTimeline + structured response form + evidence drawer; launched from a saved drill; record answer, reveal after submission, review and return.
- **Loading / empty / error:** L: pre-decision record is prepared with leakage checks; E: invalid/missing point prevents play; X: failed leakage validation prevents reveal and reports the issue.
- **Acceptance:** Future events are inaccessible before response; actual outcome is not presented as proof of a counterfactual.

### 20. Strategy Playbook
- **Purpose/content:** Organize reusable strategies, alternatives, linked workspaces, evidence, and coach notes.
- **Reuse/navigation/actions:** Resource library + ResourceCard + FindingCard; application navigation; create, search/filter, open, archive, link workspace/evidence.
- **Loading / empty / error:** L: playbook resources load; E: blank state offers coach-authored entry; X: broken asset/evidence links are surfaced while notes remain available.
- **Acceptance:** Authorship distinguishes annotations from observed records and preserves link provenance.

### 21. Strategy Detail
- **Purpose/content:** Edit one strategy, its alternatives, map annotations, supporting evidence, and review notes.
- **Reuse/navigation/actions:** Structured document editor + TacticalMap only with an approved asset + FindingCard + EvidenceDrawer; opened from Playbook; edit/reorder, link/unlink, save, compare alternatives.
- **Loading / empty / error:** L: strategy and map asset states are separate; E: new strategy starts with labeled authored sections and no invented evidence; X: unsupported map asset is omitted with explanation.
- **Acceptance:** Coach annotations remain separate from observed data and any referenced source is inspectable.

### 22. Historical Match Detail
- **Purpose/content:** Review one authorized historical match/round's validated summary, timeline, events, and linked workspaces.
- **Reuse/navigation/actions:** Historical event detail + EventTimeline + DataTable/TacticalMap where supported + EvidenceDrawer; entered through an evidence/source link; select event, filter, open drill or source.
- **Loading / empty / error:** L: match identity and source status precede event timeline; E: no eligible events shows distinct empty/partial state; X: invalid session/reversal/permission state prevents unsupported summary.
- **Acceptance:** Event sequence and exclusions are traceable; no missing data is filled with inferred events.

### 23. Settings
- **Purpose/content:** Manage approved user preferences, accessibility/display preferences, runtime AI enablement/provider settings where authorized, and application information.
- **Reuse/navigation/actions:** Settings layout + typed forms + status notices; application navigation; view/update permitted settings, save, reset defaults.
- **Loading / empty / error:** L: each settings group loads independently; E: default is explicit; X: failed save retains prior value and gives safe error without leaking credentials.
- **Acceptance:** Secret values are never revealed in full; AI can be disabled; unavailable provider settings do not block non-AI workspaces.

### 24. Authentication
- **Purpose/content:** Authenticate a user only where the chosen deployment/data permissions require an account.
- **Reuse/navigation/actions:** Authentication layout with privacy/return context; invoked by protected routes; sign in/out or return to permitted local mode.
- **Loading / empty / error:** L: submission progress and duplicate-submit protection; E: no account/session offers the approved next step; X: safe retry and useful non-sensitive error.
- **Acceptance:** No credentials are logged; local judge demonstration using explicitly synthetic data is not forced through authentication unless a documented security requirement justifies it.

### 25. First-Time Setup
- **Purpose/content:** Explain local readiness, data/AI state, synthetic demo option, and next actions without assuming access to GRID or a provider.
- **Reuse/navigation/actions:** Application shell's onboarding state + DataQualityIndicator + resource cards; shown on first launch or setup reset; choose synthetic mode, open predefined tools, inspect configuration.
- **Loading / empty / error:** L: checks are per capability and non-blocking; E: missing optional data/provider shows honest capability list; X: setup issue offers a safe documented retry/diagnostic route.
- **Acceptance:** User can reach a meaningful AI-free synthetic journey; no restricted data, credentials, or fake results are loaded implicitly.

## 6. Shared application and component states

Every screen/component uses consistent states with distinct meaning and recovery:

| State | Required behavior |
|---|---|
| Initial loading | Stable shell, named loading region, and preserved context; avoid implying result values before completion. |
| Data loading | Show which dataset/capability is loading; keep independent components usable where safe; prevent duplicate actions that corrupt state. |
| Empty dataset | Say no eligible records were returned for this source/scope; do not present this as zero performance. |
| No matching records | Say current filters produced no matches and offer filter reset/edit without changing saved defaults silently. |
| Insufficient sample | Show the observed sample and the applicable minimum/limitation if one is approved; do not hide the result behind an invented threshold. |
| Unsupported capability | Identify the missing registered capability/data prerequisite; block execution and offer a supported alternative only if one is registered. |
| Invalid specification/parameter | Identify field/component and validation reason; retain editable valid work; do not execute partial invalid behavior unless explicitly defined as safe. |
| AI generation failure | Distinguish provider unavailable, timeout, invalid structured output, usage limit, and user cancellation; preserve saved work and non-AI routes. |
| AI disabled | Keep predefined tools, templates, saved workspaces, deterministic queries, and manual notes usable; make Studio's AI action unavailable without blocking visual editing. |
| Dataset unavailable | Show source and capability impact; distinguish not configured, inaccessible, expired/not authorized, and processor error when known. |
| Partial coverage | State which portion/capability is available and which is not; label denominators/samples and prevent a partial result from looking complete. |
| Application error | Provide safe error identifier, recovery/retry where appropriate, and preservation of last saved state; omit secrets and restricted records from diagnostics. |

Use explicit text and icon patterns as well as color for states. A valid zero, an empty result, no matches, and insufficient evidence must never share one ambiguous presentation.

## 7. Analytical visualization requirements

- Every graph/table/map has a title, unit/measure, filter scope, sample context, and a route to Evidence DNA when applicable.
- A chart must communicate missing or excluded data without converting it to zero. A truncated time period or category filter must be visible.
- Comparison visuals align compatible units and denominators; incompatible groups are called out rather than normalized invisibly.
- Color encodings are consistent within a view, accessible, and supplemented by labels, patterns, marker shape, or direct values.
- Dense details are available through keyboard-reachable data tables or equivalent accessible representations; hover cannot be the only way to inspect a value.
- Spatial views identify map/version/coordinate context and distinguish recorded event markers from aggregation overlays. Cast locations are not effect/landing claims without validated semantics.
- Fullscreen retains active filter/evidence state and provides visible, keyboard-operable exit/restore controls.
- No visualization presents prediction, causal impact, player proficiency, or counterfactual success unless separately validated and approved; current requirements prohibit unsupported win probabilities.

## 8. Accessibility and interaction requirements

- Target WCAG 2.2 AA for supported screens, subject to implemented interface testing.
- All navigation, filters, dialogs, drawers, selection boards, charts' essential actions, and layout controls are keyboard-operable with visible focus and meaningful accessible names.
- Drag/reorder/resize actions have keyboard or explicit control alternatives. Focus order follows the reading/task order, and panels do not trap focus.
- Status, evidence class, data quality, and draft validity are never communicated by color alone; text labels and icons/shape patterns provide redundant cues.
- Respect reduced-motion settings. Avoid autoplay and decorative animation; state changes use understandable announcements without excessive live-region noise.
- Preserve readable text zoom and responsive reflow; no essential evidence text is clipped or available only on hover.
- For visualizations, expose a text summary and inspectable underlying values/events when permitted; do not make a color chart the sole accessible evidence representation.
- Contrast is checked for actual token pairs and component states. The initial palette calculation is documented in §2; accent colors that fail required contrast on a given surface must not be used for small text there.

## 9. Screen-to-component reuse matrix

| Screen group | Shared layout | Principal shared components | Specialized registered components |
|---|---|---|---|
| Command Center, Match Preparation Setup/Overview | Application shell, form or overview | SidebarNavigation, WorkspaceHeader, ContextFilterBar, ResourceCard, FindingCard, DataQualityIndicator | Game-aware context controls only where needed |
| Braid Studio, Specification Inspector | Three-panel editor / inspector | WorkspaceCanvas, ComponentContainer, ComponentInspector, SpecificationInspector, DataLineageView | Registered preview components selected by spec |
| LoL Intelligence, VALORANT Intelligence, Utility Explorer, Operator Profiler | Analytical workspace | WorkspaceHeader, ContextFilterBar, WorkspaceCanvas, ComponentContainer, chart/table/timeline, EvidenceDrawer | ChampionPoolMatrix, AgentCompositionMatrix, TacticalMap, SpatialHeatmap, game-specific event views |
| Fearless Draft Lab, Draft Scenario Comparison | Analytical workspace / comparison | WorkspaceHeader, ScenarioBranch, FindingCard, EvidenceDrawer | DraftSelectionBoard and deterministic game-rule validator |
| Evidence Explorer, Data Hub, Historical Match Detail | Resource, operations, or historical detail | DataTable, DataQualityIndicator, DataLineageView, EventTimeline, EvidenceDrawer | Validated game event/record presentation |
| My Workspaces, Template Library, Strategy Playbook | Resource library | ResourceCard, search/filter controls, DataQualityIndicator | None required; entries are validated specs/resources |
| Coach Brief Editor, Coach Brief Presentation, Strategy Detail | Structured document editor/preview | FindingCard, EvidenceDrawer, ResourceCard, WorkspaceHeader | TacticalMap only with approved asset/semantic contract |
| Decision Drill Builder/Player | Structured editor / historical detail | EventTimeline, DataTable, EvidenceDrawer, structured response controls | Leakage-safe time-window controller |
| Settings, Authentication, First-Time Setup | Settings/authentication/application shell | Typed forms, status notices, DataQualityIndicator, SidebarNavigation | Auth and provider adapters only after approval |

The reuse rule is behavioral as well as visual: equivalent component specs use the same registered implementation, state contract, evidence hook, and filter interaction across screens. A specialized component is justified by domain-specific semantics, not by a screen name or game label alone.

## 10. Core prototype journeys

### Journey A — coach-first opponent prep

Command Center → Match Preparation Setup → Overview → Template Library or predefined LoL workspace → apply a validated period/opponent filter → inspect an observation and Evidence DNA → add a finding to Coach Brief → reopen saved brief with AI disabled.

**Prototype success checks:** user can identify scope and evidence for a finding, distinguish unsupported/insufficient data, and complete the journey without an AI account or raw-data export.

### Journey B — Fearless Draft scenario planning

Match Preparation Overview → Fearless Draft Lab → select explicit rules profile and series → make game-by-game picks/bans → receive deterministic validity and restriction feedback → duplicate and compare a branch → save plan and add a rule-based finding to Coach Brief.

**Prototype success checks:** selected rules version remains visible; invalid states cannot be saved as valid; missing observed player pools do not prevent rule validation; no win probability or outcome guarantee appears.

### Journey C — AI-assisted workspace authoring

Braid Studio → describe investigation → receive supported spec or clear unsupported/clarification state → inspect validation → preview with shared renderer → customize layout → save → disable AI → reopen and filter the workspace.

**Prototype success checks:** provider input excludes raw/restricted GRID data; invalid AI output never executes; successful workspace remains available and functional without AI.

### Journey D — VALORANT spatial evidence (data-conditional)

VALORANT Intelligence → Utility Explorer → choose only available map/context filters → select a recorded ability cast → inspect Evidence DNA and source semantics → compare supported samples.

**Prototype success checks:** if validated map/event coverage is absent, the capability is reported unavailable; cast locations are not depicted as a landing/effect area without source support.

## 11. Design decisions still open

- Validate navigation labels and hierarchy with actual coach/analyst workflows.
- Confirm supported browser/platform, responsive breakpoints, chart library/accessibility fit, and layout editing behavior after stack evaluation.
- Approve component registry and typed configuration contracts; this catalog does not fix a UI framework.
- Confirm whether Authentication is required in each deployment and how a local judge demo can safely use explicitly synthetic data.
- Select approved map assets and verify third-party rights before map prototypes or public screenshots.
- Test actual contrast in all interactive states, including chart palettes, selected rows, disabled controls, focus rings, and notifications; current contrast calculation covers only specified token text/surface pairs.
- Resolve workspace sharing/ownership, export authorization, persistence, screen-level access, and retention before implementing these interactions.