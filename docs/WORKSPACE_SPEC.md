# WorkspaceSpec v1 Contract

**Status:** Proposed Phase 3 declarative contract for owner/architecture review. It is not application code, does not imply any capability is registered or data-supported, and does not authorize actual GRID-backed execution. The examples below are independently authored schema examples; they contain no GRID data or results.

## 1. Purpose and invariants

`WorkspaceSpec` is the single declarative input format for predefined tools, reusable templates, and AI-generated custom workspaces. All entry paths pass through the same parser, validator, capability/metric registries, query executor, Evidence DNA contract, renderer, interactions, and persistence system described in [`ARCHITECTURE.md`](ARCHITECTURE.md).

The contract is configuration, not a program. It must never contain executable source code, JavaScript expressions, arbitrary SQL, shell commands, provider instructions that bypass validation, raw GRID events, copied restricted records, or results presented as factual without a registered metric and evidence record. Unknown fields and unknown registry identifiers are rejected. Defaults are explicit and type-checked; unsupported behavior is not guessed or silently substituted.

## 2. Version 1 shape

The JSON examples use the same top-level keys and typed structures. Identifier values shown are illustrative registry IDs only; they must be registered before a spec can validate as executable.

| Field | Type | Contract |
|---|---|---|
| `schema_version` | Integer; v1 is `1` | Required. Reject unsupported versions before execution; migrations must be explicit and version-to-version. |
| `workspace` | Object | Required identity/content: optional server-assigned `id`, title, description, game (`lol` or `valorant`), spec revision, and creation origin. Client specs may use `id: null` for a new workspace. |
| `data_requirements` | Object | Required capability IDs, metric IDs, and a policy: `require_all` or `allow_partial`. It describes prerequisites; it does not assert availability. |
| `layout` | Object | Required responsive grid configuration with bounded columns, row height, and gap. Coordinates are integers; dimensions and canvas limits are validated. |
| `components` | Array | Required registered instances. Each instance has a stable local `instance_id`, `component_id` and version, nullable registered `metric_id`, typed `parameters`, position, required capabilities, and evidence policy. |
| `shared_filters` | Array | Typed reusable filter definitions with registered kind, label, default value, and applicable component IDs. Filter values are not source records. |
| `interactions` | Array | Allowlisted declarative links between known filters/components and registered events/actions only. Reject unknown targets, event names, and cycles not supported by the interaction registry. |
| `evidence_references` | Array of opaque app references | Optional, application-owned references only; no source paths, raw IDs, event payloads, or free-form provenance claims. Usually empty in a newly created spec. |

`WorkspaceSpec` intentionally excludes computed validation results and analytical output. Validation is returned as a separately typed `WorkspaceValidation` bound to the exact spec digest, registry versions, and data/capability snapshot. Recompute it when any of those inputs change. A stale report never authorizes a query.

### Component instance

```json
{
  "instance_id": "draft-counts",
  "component_id": "chart.distribution",
  "component_version": 1,
  "metric_id": "lol.draft.observed-counts.v1",
  "parameters": {"measure": "count", "split_by": ["pick", "ban"]},
  "position": {"x": 0, "y": 0, "w": 8, "h": 10},
  "required_capabilities": ["CAP-LOL-003", "CAP-LOL-004", "CAP-LOL-006"],
  "evidence_policy": {
    "required": true,
    "allowed_classifications": ["directly_observed_event", "verified_derived_calculation", "insufficient_evidence"]
  }
}
```

Parameters are validated against the registered component/metric schema and game. `metric_id: null` is reserved for registered rule/coach-authored components that do not execute historical analytics; it is not permission for arbitrary custom behavior. A component's declared capabilities must be a subset of the workspace requirements.

## 3. Shared data and validation behavior

Validation is ordered and side-effect free:

1. Parse JSON and reject unknown keys, invalid types, excessive sizes/depth, duplicate IDs, and unsupported `schema_version`.
2. Verify game, layout bounds, component/metric registrations, parameter schemas, and component/game compatibility.
3. Check all referenced capabilities and metrics against the registry and current dataset status.
4. Validate filter kinds/defaults, component scopes, interaction endpoints/actions, evidence policies, and required evidence classification.
5. Return `ready`, `partial`, `unavailable`, or `invalid`, with a `spec_digest`, registry/data version stamps, and stable issue codes plus affected field paths.

Fearless scenarios are bounded, declarative inputs. `game_number` values must be consecutive, game and selection identities must be unique, and a `draft.selection-board` component's `best_of`, rules profile, and catalog version must match a stored scenario when one exists. Rule violations are intentionally not structural errors: coaches may save and inspect an illegal or incomplete hypothetical draft. Completed-game immutability and Fearless restrictions are enforced by the deterministic draft API, not by WorkspaceSpec.

No query executes during validation. An unknown or unavailable capability produces an explicit issue and a disabled/unavailable component state. `require_all` prevents execution if any required data capability is missing; `allow_partial` may render supported components but must label missing components and must not replace their metrics. Invalid configuration is not a partial success.

The validation response separates overall `status` from each component's readiness `status` and server-computed `executable` authorization. `ready` permits individually available components; `partial` permits only individually available components under `allow_partial`; `unavailable` permits none, including ready components blocked by `require_all`; `invalid` has no component entries and permits none. The query endpoint recomputes validation for the persisted spec and enforces authorization server-side rather than trusting the frontend or client-supplied validation.

Common v1 runtime states are `loading`, `ready`, `partial`, `empty`, `no_matches`, `insufficient_sample`, `unavailable`, `invalid`, and `error`. They must be distinct in the renderer; zero is a valid metric only when it is calculated from eligible records, not a substitute for missing data.

### Validation response (not embedded in the spec)

This illustrative mixed-readiness response shows `require_all` policy: the first component is ready but not authorized because another required component is unavailable. In the current registry only the LoL pick/ban metric, its chart/table components, and their capabilities are available (synthetic mode), so example A validates `ready`; responses also carry `dataset_version`.

```json
{
  "status": "unavailable",
  "spec_digest": "0000000000000000000000000000000000000000000000000000000000000000",
  "schema_version": 1,
  "registry_version": "m1.1",
  "data_mode": "synthetic",
  "dataset_status": "not_configured",
  "issues": [
    {"code": "CAPABILITY_UNAVAILABLE", "severity": "unavailable", "field_path": "data_requirements.capabilities[0]", "reference_id": "CAP-LOL-003", "message": "The capability is registered but not available in the active data mode."}
  ],
  "components": [
    {"instance_id": "draft-counts", "status": "available", "executable": false},
    {"instance_id": "draft-table", "status": "unavailable", "executable": false}
  ]
}
```

Issue codes are enums, not provider-generated prose. User-facing text is localized/rendered from known codes. Do not copy raw metadata values into validation errors.

## 4. Query and evidence contract

A query request identifies the validated spec digest, component instance, typed filter values, and an optional bounded result cursor. It does not accept a SQL string, source filename, raw record identifier, expression, or code. The backend derives a parameterized operation from the registered metric and rejects execution if the spec digest, dataset version, registry version, game, filter schema, or evidence policy has changed since validation.

The aggregate response includes a state, typed metric-specific rows, explicit sample/coverage metadata where approved, and an opaque `evidence_ref`. Evidence DNA resolves that handle to:

- metric definition, numerator/denominator if applicable, and calculation version;
- selected filters and eligible/excluded record categories with reasons;
- permitted sample boundary and source dataset/file-version references;
- limitations, partial coverage, and the evidence classification.

Evidence classes remain distinct: directly observed event, verified derived calculation, historical association, deterministic rule validation, coach-authored observation, AI-generated interpretation, hypothetical scenario, and insufficient evidence. A category is not a confidence score. AI interpretations cannot be represented as verified calculations. Source references are available only in the authorized local context; the public renderer/API does not provide raw source payload downloads.

Implemented in M2: a request binds to a persisted workspace by `workspace_id`, `revision`, and `spec_digest` (the smallest server-side binding; no execution tokens). Filters are keyed by shared `filter_id`; an omitted filter uses the saved `default` and `null` means all values. Saving the active filter values writes them as `shared_filters[].default` through the normal revisioned update, which changes the revision and digest, so clients re-query with the new record. Only `filter.changed` → `requery` is executed, for the declared targets.

Workspace persistence stores the declarative spec and meaningful versions, not query results as if they were part of the spec. Coach-authored notes and selected evidence handles may be stored as separate coaching artifacts under an approved retention policy. Dataset/calc version changes invalidate cached query results and validation state; do not silently migrate an old spec to a different metric meaning.

## 5. Synthetic examples

These examples share the same v1 contract. The identifiers and values are synthetic; none of the examples is claimed to validate against an implemented registry or actual GRID records. A future validator may correctly mark a workspace unavailable until its listed capabilities are implemented and data is approved.

### A. League of Legends pick/ban explorer

```json
{
  "schema_version": 1,
  "workspace": {"id": null, "title": "Opponent Pick/Ban Explorer", "description": "Inspect observed synthetic pick and ban counts.", "game": "lol", "revision": 1, "origin": {"kind": "predefined_tool", "template_id": null}},
  "data_requirements": {"capabilities": ["CAP-LOL-001", "CAP-LOL-003", "CAP-LOL-004", "CAP-LOL-006"], "metrics": ["lol.draft.observed-counts.v1"], "coverage_policy": "require_all"},
  "layout": {"columns": 12, "row_height": 24, "gap": 16},
  "components": [
    {"instance_id": "draft-counts", "component_id": "chart.distribution", "component_version": 1, "metric_id": "lol.draft.observed-counts.v1", "parameters": {"measure": "count", "split_by": ["pick", "ban"]}, "position": {"x": 0, "y": 0, "w": 8, "h": 10}, "required_capabilities": ["CAP-LOL-003", "CAP-LOL-004", "CAP-LOL-006"], "evidence_policy": {"required": true, "allowed_classifications": ["directly_observed_event", "verified_derived_calculation", "insufficient_evidence"]}},
    {"instance_id": "draft-table", "component_id": "table.data", "component_version": 1, "metric_id": "lol.draft.observed-counts.v1", "parameters": {"sort": "count_desc"}, "position": {"x": 8, "y": 0, "w": 4, "h": 10}, "required_capabilities": ["CAP-LOL-003", "CAP-LOL-004", "CAP-LOL-006"], "evidence_policy": {"required": true, "allowed_classifications": ["directly_observed_event", "verified_derived_calculation", "insufficient_evidence"]}}
  ],
  "shared_filters": [{"filter_id": "opponent", "kind": "team", "label": "Opponent", "default": null, "component_scope": ["draft-counts", "draft-table"]}, {"filter_id": "patch", "kind": "patch", "label": "Patch", "default": null, "component_scope": ["draft-counts", "draft-table"]}],
  "interactions": [{"interaction_id": "opponent-filter", "source_filter_id": "opponent", "event": "filter.changed", "targets": ["draft-counts", "draft-table"], "action": "requery"}, {"interaction_id": "patch-filter", "source_filter_id": "patch", "event": "filter.changed", "targets": ["draft-counts", "draft-table"], "action": "requery"}],
  "evidence_references": []
}
```

### B. Fearless Draft workspace

This example deliberately has no implicit tournament ruleset or assumed historical pool. A real rule-validation component remains unavailable until an owner-selected authoritative profile and champion catalog are registered.

```json
{
  "schema_version": 1,
  "workspace": {
    "id": null,
    "title": "Series Draft Scenario",
    "description": "Plan coach-entered alternatives under an explicitly selected rules profile.",
    "game": "lol",
    "revision": 1,
    "origin": {
      "kind": "template",
      "template_id": "synthetic.fearless-series.v1"
    }
  },
  "data_requirements": {
    "capabilities": [
      "CAP-RULE-001",
      "CAP-RULE-002",
      "CAP-RULE-003",
      "CAP-RULE-004"
    ],
    "metrics": [],
    "coverage_policy": "require_all"
  },
  "layout": {
    "columns": 12,
    "row_height": 24,
    "gap": 16
  },
  "components": [
    {
      "instance_id": "draft-board",
      "component_id": "draft.selection-board",
      "component_version": 1,
      "metric_id": null,
      "parameters": {
        "best_of": 3,
        "rules_profile_id": "lol-fst-2025-fearless-v1",
        "champion_catalog_version": "synthetic-fearless-champions-v1",
        "pool_source": "coach_authored"
      },
      "position": {
        "x": 0,
        "y": 0,
        "w": 8,
        "h": 12
      },
      "required_capabilities": [
        "CAP-RULE-001",
        "CAP-RULE-002",
        "CAP-RULE-003",
        "CAP-RULE-004"
      ],
      "evidence_policy": {
        "required": true,
        "allowed_classifications": [
          "deterministic_rule_validation",
          "coach_authored_observation",
          "hypothetical_scenario",
          "insufficient_evidence"
        ]
      }
    },
    {
      "instance_id": "draft-validation",
      "component_id": "draft.validation-summary",
      "component_version": 1,
      "metric_id": null,
      "parameters": {
        "show_rule_sources": true
      },
      "position": {
        "x": 8,
        "y": 0,
        "w": 4,
        "h": 12
      },
      "required_capabilities": [
        "CAP-RULE-001",
        "CAP-RULE-003",
        "CAP-RULE-004"
      ],
      "evidence_policy": {
        "required": true,
        "allowed_classifications": [
          "deterministic_rule_validation",
          "insufficient_evidence"
        ]
      }
    }
  ],
  "shared_filters": [
    {
      "filter_id": "series-format",
      "kind": "series_format",
      "label": "Series format",
      "default": "best_of_3",
      "component_scope": [
        "draft-board",
        "draft-validation"
      ]
    }
  ],
  "interactions": [],
  "evidence_references": [],
  "scenarios": [
    {
      "scenario_id": "baseline",
      "name": "Baseline",
      "rules_profile_id": "lol-fst-2025-fearless-v1",
      "champion_catalog_version": "synthetic-fearless-champions-v1",
      "best_of": 3,
      "team_ids": [
        "coach-team-a",
        "coach-team-b"
      ],
      "games": [
        {
          "game_id": "game-1",
          "game_number": 1,
          "status": "hypothetical",
          "blue_team_id": "coach-team-a",
          "red_team_id": "coach-team-b",
          "selections": []
        },
        {
          "game_id": "game-2",
          "game_number": 2,
          "status": "hypothetical",
          "blue_team_id": "coach-team-a",
          "red_team_id": "coach-team-b",
          "selections": []
        },
        {
          "game_id": "game-3",
          "game_number": 3,
          "status": "hypothetical",
          "blue_team_id": "coach-team-a",
          "red_team_id": "coach-team-b",
          "selections": []
        }
      ],
      "pools": []
    }
  ]
}
```

### C. VALORANT map performance workspace

The counts are not embedded. A registered metric must define whether the result is based on validated completed rounds/maps and how side, restart, and invalid-session records are handled.

```json
{
  "schema_version": 1,
  "workspace": {"id": null, "title": "Map Performance Review", "description": "Compare supported synthetic map outcomes by side.", "game": "valorant", "revision": 1, "origin": {"kind": "template", "template_id": "synthetic.val-map-review.v1"}},
  "data_requirements": {"capabilities": ["CAP-VAL-001", "CAP-VAL-002", "CAP-VAL-003", "CAP-VAL-004"], "metrics": ["val.map.outcome-counts.v1"], "coverage_policy": "allow_partial"},
  "layout": {"columns": 12, "row_height": 24, "gap": 16},
  "components": [
    {"instance_id": "map-comparison", "component_id": "chart.comparison", "component_version": 1, "metric_id": "val.map.outcome-counts.v1", "parameters": {"group_by": ["map", "side"], "measure": "eligible_outcome_count"}, "position": {"x": 0, "y": 0, "w": 8, "h": 10}, "required_capabilities": ["CAP-VAL-001", "CAP-VAL-002", "CAP-VAL-003", "CAP-VAL-004"], "evidence_policy": {"required": true, "allowed_classifications": ["directly_observed_event", "verified_derived_calculation", "historical_association", "insufficient_evidence"]}},
    {"instance_id": "map-events", "component_id": "table.data", "component_version": 1, "metric_id": "val.map.outcome-counts.v1", "parameters": {"show_sample_status": true}, "position": {"x": 8, "y": 0, "w": 4, "h": 10}, "required_capabilities": ["CAP-VAL-001", "CAP-VAL-002", "CAP-VAL-003", "CAP-VAL-004"], "evidence_policy": {"required": true, "allowed_classifications": ["directly_observed_event", "verified_derived_calculation", "historical_association", "insufficient_evidence"]}}
  ],
  "shared_filters": [{"filter_id": "team", "kind": "team", "label": "Team", "default": null, "component_scope": ["map-comparison", "map-events"]}, {"filter_id": "map", "kind": "map", "label": "Map", "default": null, "component_scope": ["map-comparison", "map-events"]}],
  "interactions": [{"interaction_id": "map-filter", "source_filter_id": "map", "event": "filter.changed", "targets": ["map-comparison", "map-events"], "action": "requery"}],
  "evidence_references": []
}
```

### D. AI-generated custom analytical workspace

The `origin` only records how the draft was proposed; it does not confer trust. The exact same schema validator and capability checks apply as for the other entry paths.

```json
{
  "schema_version": 1,
  "workspace": {"id": null, "title": "Custom Draft Investigation", "description": "AI-proposed composition for coach review using registered synthetic capabilities.", "game": "lol", "revision": 1, "origin": {"kind": "ai_generated", "template_id": null}},
  "data_requirements": {"capabilities": ["CAP-LOL-001", "CAP-LOL-003", "CAP-LOL-004", "CAP-LOL-006"], "metrics": ["lol.draft.observed-counts.v1"], "coverage_policy": "require_all"},
  "layout": {"columns": 12, "row_height": 24, "gap": 16},
  "components": [
    {"instance_id": "custom-counts", "component_id": "chart.distribution", "component_version": 1, "metric_id": "lol.draft.observed-counts.v1", "parameters": {"measure": "count", "split_by": ["pick", "ban"], "sort": "count_desc"}, "position": {"x": 0, "y": 0, "w": 12, "h": 10}, "required_capabilities": ["CAP-LOL-003", "CAP-LOL-004", "CAP-LOL-006"], "evidence_policy": {"required": true, "allowed_classifications": ["directly_observed_event", "verified_derived_calculation", "insufficient_evidence"]}}
  ],
  "shared_filters": [{"filter_id": "opponent", "kind": "team", "label": "Opponent", "default": null, "component_scope": ["custom-counts"]}],
  "interactions": [],
  "evidence_references": []
}
```

## 6. API, templates, and persistence mapping

- `POST /api/v1/workspaces/validate` accepts a candidate spec and returns `WorkspaceValidation`; it does not save or query.
- `POST /api/v1/queries` accepts the validated digest, component instance, and schema-checked filters; it returns typed aggregate data and an opaque evidence reference.
- `POST /api/v1/templates/{template_id}/instantiate` performs typed substitutions and returns the same candidate spec; it does not bypass validation.
- `POST /api/v1/studio/generate` returns a candidate spec plus clarification/unsupported-capability status; a human previews and explicitly saves it.
- A save stores the spec, schema version, meaningful revision, and content digest. Runtime validation is recomputed against current registries and dataset version.
- Migrations are explicit. If a spec version cannot be safely migrated, open it read-only with a clear reason; never silently change metric meaning.

## 7. Requirement traceability and decisions

The contract primarily supports `FR-CORE-001`–`FR-CORE-006`, `FR-WORKSPACE-001`–`FR-WORKSPACE-004`, `FR-STUDIO-002`–`FR-STUDIO-006`, `FR-TEMPLATE-001`–`FR-TEMPLATE-002`, `FR-INTERACTION-001`–`FR-INTERACTION-004`, `FR-EVIDENCE-001`–`FR-EVIDENCE-004`, and `NFR-SECURITY-001`, `NFR-CORRECTNESS-001`, and `NFR-ERROR-001` in [`REQUIREMENTS.md`](REQUIREMENTS.md). Exact names, limits, migrations, registry IDs, and app identity/ownership policies remain subject to owner approval and implementation tests.

Before implementation, approve the JSON Schema/Pydantic details, ID and migration policy, registry versioning, component parameter ownership, cursor/result limits, workspace retention/sharing, evidence reference permissions, and behavior for partial capabilities. No example is an implemented or validated product capability.