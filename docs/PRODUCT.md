# MatchBraid Product Specification

**Status:** Phase 1 product specification draft for owner review. The workflows and shared-platform behavior below are approved product direction from the Phase 1 brief; they are not implemented. Dataset support, game-specific metrics, tournament rules, and technical choices remain subject to the validation and decisions identified in [`REQUIREMENTS.md`](REQUIREMENTS.md). GRID handling remains governed by [`DATA_GOVERNANCE.md`](DATA_GOVERNANCE.md).

## Product identity

- **Product:** MatchBraid
- **Tagline:** Build your advantage.
- **Category:** Generative esports intelligence and coaching platform.
- **Primary game:** League of Legends.
- **Secondary game:** VALORANT.
- **Primary competition alignment:** League of Legends Macro Scouting & Draft Management System. This product direction does not imply a second competition entry or any verified competition eligibility.
- **Canonical repository:** [github.com/shojibur/matchbraid](https://github.com/shojibur/matchbraid). The configured local Git remote has a different repository name; this specification does not authorize changing it.

## Product vision

MatchBraid helps professional esports coaches and analysts prepare for competition by turning historical evidence and explicit coaching intent into useful, interactive, reusable analytical workspaces. Users can begin from a ready-to-use tool or template without AI, or describe a custom investigation for an AI-assisted compiler to translate into a validated declarative workspace. All paths use the same registered capabilities, deterministic analytics, evidence access, interactions, and persistence.

MatchBraid is not a static dashboard with a chatbot attached. Its product value is a shared workspace-generation and execution platform in which AI can help describe an application, but cannot invent data, bypass capability validation, execute arbitrary source code or unrestricted SQL, or replace deterministic calculations.

## Users and practical coaching problems

| User | Primary job | Practical problem MatchBraid should address | Decision supported |
|---|---|---|---|
| Head coach | Align staff and players on a match plan | Findings are difficult to turn into a concise, evidence-backed plan; discussion can drift from available evidence | What to prepare, what risks to manage, and what to discuss with players |
| Assistant coach | Prepare opponent-specific options and adapt the plan | Opponent tendencies and alternate scenarios may be scattered across tools or notes | Which game plans, draft branches, or tactical responses merit review |
| Performance analyst | Establish reliable samples and explain calculations | A chart alone may hide filters, exclusions, sample size, or data quality | Whether an observation is sufficiently supported and reproducible |
| Strategic analyst | Compare styles, drafts, compositions, or tactical patterns | Similar questions require repeated manual analysis and presentation work | Which historically observed patterns and strategic alternatives to investigate |
| Team manager | Coordinate preparation resources and readiness | Workspaces, briefs, and tasks may lack clear ownership or readiness context | Whether preparation materials are organized and ready to share with staff |

These are target roles, not claims that product research or user validation has confirmed their needs. Discovery should test the actual coaching workflow before implementation decisions that depend on user preference.

## Coaching questions and product outcomes

The product should help staff investigate, rather than automatically answer without evidence:

- What has this opponent repeatedly done in the available historical sample?
- Where do available records indicate strengths, weaknesses, or uncertainty?
- Which configured draft constraints affect later games in a series?
- Which alternate strategies should the staff prepare and compare?
- What evidence, filters, exclusions, and limitations support a finding?
- What should coaches discuss with players, and what should be practiced?

The useful outcome is a coach-verifiable observation or scenario that can be inspected, discussed, and organized into preparation materials. MatchBraid must not equate observed usage with player proficiency, a historical association with causation, or a historical outcome with proof that an alternative decision would have failed.

## Product principles

1. **Coach-first and AI-optional:** A coach can complete meaningful preparation using predefined tools, templates, saved workspaces, deterministic analytics, and manually authored notes without runtime AI.
2. **One platform, multiple entry points:** Predefined tools, reusable templates, and generated workspaces share one declarative format and execution path.
3. **Evidence before interpretation:** Show sample scope, calculation details, source references, exclusions, and limitations wherever applicable; distinguish observed facts from interpretations and hypothetical scenarios.
4. **Capability honesty:** A request only runs when its registered capabilities and required data are available. Missing or partial support is visible and never filled with fabricated statistics.
5. **Deterministic verified metrics:** A metric is reproducible from documented inputs, filters, calculation version, and validated records.
6. **Game-specific correctness:** Shared infrastructure does not flatten game-specific rules, event meaning, or visualization semantics into incorrect generic behavior.
7. **Reusable, configurable applications:** Compose analytical products from typed registered components and validated declarative configurations instead of screen-specific duplicate implementations.
8. **Governed data handling:** Use only authorized data for its permitted purpose and period. The current MatchBraid policy prohibits sending raw or restricted/reconstructable GRID data to external AI providers; see [`DATA_GOVERNANCE.md`](DATA_GOVERNANCE.md).
9. **Human-authored coaching remains visible:** Coach notes and interpretations are attributable as authored content, not mislabeled as observed events or verified calculations.

## Core user journeys

### Match preparation without AI

1. Select the game, team, opponent, series format, period, and available tournament context.
2. Start a preparation session and choose a predefined tool or validated template.
3. Inspect capability and data coverage, including unsupported requests and sample limitations.
4. Filter historical scouting or macro/tactical views and compare supported slices.
5. Open Evidence DNA for a finding, inspect eligible/excluded records and source references, and decide whether the sample is useful.
6. Save a workspace finding into an editable Coach Brief, draft plan, or checklist.
7. Reopen the saved materials and use them without AI access.

### AI-assisted custom workspace

1. Describe a coaching question and select the applicable game and context.
2. The AI compiler receives the user intent and approved capability descriptions/schema, not raw or reconstructable GRID data.
3. Review the proposed declarative `WorkspaceSpec`; the compiler identifies ambiguity or unsupported capability instead of claiming successful generation.
4. Validate referenced components, parameters, metric identifiers, filters, and data/capability requirements before any query executes.
5. Preview the workspace using the same renderer and deterministic query mechanism as predefined tools and templates.
6. Edit the layout/configuration, inspect limitations, save, and reopen it with AI disabled.

### Fearless Draft preparation

1. Configure a series format and select an explicit, versioned tournament draft-rules profile; do not assume an unverified tournament rule set.
2. Review available champion/team/player/role context only where source data and attribution are validated.
3. Plan game-by-game picks and bans; the rules engine deterministically validates legality and the configured Fearless restrictions.
4. Duplicate the scenario to explore alternatives, compare branches, and inspect remaining availability and applicable pool depletion.
5. Keep rule-based validation separate from historical observations, coach interpretations, and unsupported outcome prediction.
6. Save the plan and chosen findings to the preparation session or Coach Brief.

## Product capability map

### Shared workspace platform

Every workspace is a versioned declarative specification interpreted through a controlled registry: component IDs, metric IDs, capability IDs, parameters, layout, and supported interactions. A single validator checks the specification before the shared query mechanism can run registered deterministic analytics. One renderer presents results; shared filters and evidence actions behave consistently. Workspace persistence preserves the specification and its meaningful versions. No generated executable source or unrestricted SQL is accepted.

### League of Legends (primary)

Planned investigations include historical pick/ban and draft-order tendencies, side preferences, champion selection by validated role attribution, patch-specific patterns, historical team performance, pool overlap, observed composition patterns, and supported macro/objective context. These are candidate analytical capabilities, not verified support by the GRID files. Champion usage is evidence of recorded usage only, not proof of proficiency. Metric definitions and availability must be established after authorized schema and data validation.

Fearless Draft Lab is the flagship coaching workflow. It combines an explicit rules profile and deterministic constraint engine with a series of editable draft scenarios. It may show rule outcomes and historical context, but must not fabricate win probabilities or assert that a hypothetical draft guarantees a competitive result.

### VALORANT (secondary)

Planned investigations include historical map/side outcomes, agent composition, first-elimination patterns, round timelines, economy where data supports it, and positional events where semantics are verified. Utility Explorer and Operator Profiler are proposed specialized applications built from the same platform. An ability cast marker means only the event's supported recorded location; it is not an effect area or final landing position without validated data semantics. Incomplete event data must not be used to infer continuous movement, precise sightlines, or weapon purchasing behavior.

### Evidence DNA

Every applicable analytical component exposes a shared Evidence DNA drawer with metric definition and calculation, numerator/denominator when applicable, sample size, filters, eligible and excluded records with reasons, dataset and calculation versions, source references, and limitations. Evidence type labels distinguish directly observed event, verified derived calculation, deterministic rule validation, historical association, coach-authored observation, AI-generated interpretation, hypothetical scenario, and insufficient evidence. A rule validation identifies its ruleset/version and is not represented as historical evidence. A category is not a confidence score; the distinction must remain explicit in text and accessible visual treatment.

### Preparation and collaboration artifacts

- **Match Preparation:** A structured session for the selected matchup, objectives, checklist, findings, and linked workspaces.
- **Coach Brief:** An editable, organized preparation document for opponent tendencies, supported findings, risks, plans, discussion points, training priorities, and evidence. AI-assisted interpretations are labeled and reviewable.
- **Decision Drills (proposed extension):** A coach selects a historical decision point, hides future events, records a response, and reveals the actual later record only for discussion. The historical outcome does not prove a counterfactual.
- **Strategy Playbook (proposed extension):** Reusable strategic plans, alternatives, linked workspaces, evidence, map annotations, and coaching notes; coach annotations remain distinguishable from observed events.

## Scope and prioritization

Priority labels are product planning intent, not a delivery commitment. The complete requirements and dependencies are in [`REQUIREMENTS.md`](REQUIREMENTS.md).

### P0 — Essential product slice

- Shared application shell and shared component, metric, and capability registries.
- Declarative `WorkspaceSpec`, validation, safe query execution, renderer, interactions, evidence, and persistence shared by predefined tools, templates, and custom workspaces.
- Evidence DNA with supported provenance and missing/partial-data behavior.
- Predefined/template tools and Braid Studio with capability-aware AI, live preview, unsupported-capability feedback, and AI-disabled use.
- League of Legends opponent scouting, Fearless Draft Lab, and only those supporting macro capabilities validated against authorized data.
- Saved workspaces, match preparation, and a basic editable Coach Brief.
- At least one useful VALORANT workspace that demonstrates the shared architecture, only if data coverage and authorization support it; otherwise expose the gap instead of presenting fabricated analysis.

### P1 — Valuable extensions

- Advanced VALORANT Utility Explorer and Operator Profiler.
- Advanced cross-workspace comparisons and presentation mode.
- Strategy Playbook, Decision Drills, richer briefing, and expanded workspace customization.

### P2 — Future product development

- Collaborative editing, organization management, advanced permissions, and enterprise deployment.
- Additional games and authorized data providers.
- Predictive analytics only after a separately justified, validated, governed specification.

If capacity requires a tradeoff, protect the useful primary League of Legends preparation workflow and evidence correctness before expanding secondary-game or future-product breadth. Do not silently downgrade P0 requirements; record an explicit scope decision.

## Non-goals and boundaries

- A chatbot layered on fixed dashboards, or an AI requirement for everyday tool use.
- Arbitrary generated source execution, unrestricted SQL, unsupported analytics, fabricated records, or unvalidated predictions.
- Treating champion/agent/weapon usage as proof of skill, inferring causality from historical association, or claiming counterfactual match outcomes.
- Unverified claims about GRID schema, metric coverage, valid-record counts, or dataset quality.
- Making raw-data import a normal coach workflow. Ingestion/validation belongs to controlled data operations, subject to authorization.
- Treating local/demo use as a reason to expose data, disable security controls, or assume production identity requirements.
- Finalizing frameworks, package versions, storage architecture, deployment topology, or tournament-specific draft rules in this product document.
- Any right to use GRID data, third-party marks/assets, or data after the permitted period; see [`DATA_GOVERNANCE.md`](DATA_GOVERNANCE.md).

## Product decisions to validate

1. Test the described coach and analyst jobs with representative users and determine what makes a preparation artifact useful in practice.
2. Confirm how team, opponent, player, and tournament identities are selected, normalized, and attributed from authorized sources.
3. Validate which game metrics and event meanings are possible from permitted data before promoting any candidate capability.
4. Approve whether shared workspaces are initially single-user/local or need authenticated multi-user access; do not make auth block a suitably isolated local judge demonstration by default.
5. Establish data-retention, workspace-sharing, export, and post-hackathon behavior without exceeding data license or third-party rights.
6. Approve the technical architecture and versioned `WorkspaceSpec` contract after data and implementation feasibility review.