# MatchBraid methodology

## Scope

MatchBraid is a local-first coaching workspace for League of Legends and VALORANT. It answers coach-defined review questions with deterministic calculations over independently authored synthetic fixtures. It does not present synthetic results as real match evidence.

The release contains 17 registered analytical metrics and 19 predefined workspaces. Real GRID activation and real-metadata activation are disabled and are not required for any workflow.

## Evidence pipeline

```text
Coach intent
  → WorkspaceSpec (declarative configuration)
  → registry/capability validation
  → deterministic metric execution over the DuckDB boundary
  → shared workspace renderer
  → Evidence DNA + saved finding snapshot
  → preparation, drill, strategy, or Coach Brief
```

- **Intent:** The coach selects a game, a registered tool or metric, and filters. Braid Studio can draft a `WorkspaceSpec` from a natural-language request, but the request is not executed directly.
- **Validation:** The server rechecks the persisted workspace revision, content digest, component/metric compatibility, filter options, evidence policy, and execution authorization. Invalid or unavailable combinations fail closed.
- **Execution:** Metrics use parameterized queries over the same in-memory DuckDB boundary and return typed rows plus an explicit sample summary.
- **Rendering:** One shared renderer handles analytical charts/tables, draft components, and spatial maps. Structural previews are labeled separately from calculated results.
- **Provenance:** Evidence DNA records dataset identity/version/digest, registry version, metric calculation version, filters, source references, limitations, and classification. Saved findings retain the exact displayed snapshot after in-memory evidence expires.

## Eligibility and coverage

Eligibility rules are metric-specific, versioned, and tested. The interface reports game/map counts, included and excluded records, reason categories, and source boundaries. A missing record is not silently treated as zero evidence.

- League of Legends draft/usage metrics exclude invalid, unfinished, incomplete, duplicate, unknown-reference, and mis-attributed records according to the metric policy. Fearless locks distinguish completed games from coach-authored hypothetical branches.
- VALORANT map metrics require completed, session-valid, non-superseded synthetic maps. Agent compositions require complete rosters. First-elimination shares use rounds with a recorded elimination as the denominator; rounds without eliminations are reported separately. Cast markers require validated in-grid cast-location snapshots.
- Spatial output distinguishes cast locations from landing/effect locations and operator-event locations from continuous movement or sightlines.

## Analytical and coaching outputs

- Counts, rates, frequencies, changes, and overlaps are deterministic calculations with explicit denominators.
- Composition/outcome relationships are labeled historical associations, not causal synergy.
- No win probabilities, proficiency scores, future effectiveness, counterfactual outcomes, or strategic grades are produced.
- Coach-authored notes, map annotations, drill responses, strategies, and hypothetical branches are stored separately from analytical evidence.

## AI boundary

Runtime AI is disabled by default. When explicitly configured, Braid Studio sends only the coach's intent, the public registry manifest, and a sanitized revision configuration to the provider. It sends no Evidence DNA, query results, scenarios, raw records, local files, or credentials. The provider returns a typed `WorkspaceSpec` candidate that must pass the same validator as a hand-built workspace. Save is explicit. The demo's simulation-provider workspace is labeled as deterministic simulation, not live AI output.

Owner-authorized live evaluation is a separate command and is never run during normal tests or startup. See `docs/DEVELOPMENT.md` for the exact environment, cost estimate, and authorization guard.

## Verification

The release is checked with backend tests, Ruff, formatting, strict mypy, discovery utility tests, frontend unit tests, typecheck, lint, production build, Playwright journeys, and Docker health checks. The release also includes manual Chromium checks of both games, visual building, spatial exploration, drills, playbook, preparation, and Coach Brief. Historical test counts and implementation evidence are recorded in `AI_SHOWCASE.md`; they are not productivity claims.

## Known limitations

- All analytical results in the release are synthetic and do not establish real-team conclusions.
- The metadata runtime and owner-attestation tooling are implemented but not activated.
- VALORANT real-data capabilities remain unavailable; only synthetic tactical, spatial, and operator fixtures are exercised.
- Spatial geometry is independently authored and intentionally simple. It is not game artwork or a reconstruction of a real map.
