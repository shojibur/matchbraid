# GRID Data Discovery and Capability Assessment

**Status:** Preliminary data assessment. The owner has authorized bounded, local Phase 2B validation for the hackathon under the current GRID license and MatchBraid policy. A safe-summary-only metadata inventory passed; a bounded feed validation completed but failed schema/reconciliation checks, so no analytical metric is validated. This is not general data authorization, final product approval, or a production-ingestion decision.

This document maps source documentation to existing requirements in [`REQUIREMENTS.md`](REQUIREMENTS.md). The GRID data is proprietary; the current license, MatchBraid's stricter handling policy, and required access approval are described in [`DATA_GOVERNANCE.md`](DATA_GOVERNANCE.md). Published counts below describe the source inventory only, not eligible analytical sample sizes.

## 1. Official sources reviewed

| Ref. | Official source | Use in this assessment |
|---|---|---|
| S1 | [GRID starter README](https://github.com/cloud9esports/stl-hackathon-2026-grid-starter/blob/main/README.md) | Published inventory, metadata purpose, event-feed overview, documented event categories, dataset limitations, and data handling. |
| S2 | [GRID agent instructions](https://github.com/cloud9esports/stl-hackathon-2026-grid-starter/blob/main/AGENTS.md) | File/encoding contract, metadata-first workflow, session and validity handling, partial state, reversals, streaming, and joins. |
| S3 | [VALORANT ability supplement README](https://github.com/cloud9esports/stl-hackathon-2026-grid-starter/blob/main/val-ability-supplements/README.md) | Supplement purpose, recorded spatial context, quality information, and relationship to series feeds. |
| S4 | [GRID Data License](https://github.com/cloud9esports/stl-hackathon-2026-grid-starter/blob/main/LICENSE.md) | Full current license reviewed before the authorized bounded sample. Access remains limited to the hackathon purpose and license period. |
| S5 | [Official GRID repository tree](https://api.github.com/repos/cloud9esports/stl-hackathon-2026-grid-starter/git/trees/main?recursive=1) | Documentation-only inventory snapshot, commit `af2355877299e99b27e247951415e6fb5a40fc82`; this is not a data processing or validation result. |
| S6 | [Hackathon submission specifics](https://cloud9.devpost.com/details/submission-specifics) | Competition context only: Category 2 accepts relevant draft-tendency or draft-organization approaches; this does not establish product data support or make GRID mandatory. |

The official README, agent instructions, and complete current license were reviewed before the bounded validation. The owner authorized this local hackathon use; MatchBraid's stricter prohibition on sending raw or reconstructable GRID data to external AI providers remains in force. The repository-tree commit in S5 remains an earlier documentation-only snapshot, not a record-level validation source.

## 2. Source inventory and documented format

### Inventory described by the source documentation

- The repository documents one compressed JSON Lines event feed per GRID series under `lol/` and `val/`, with series indexes at `lol/series.csv` and `val/series.csv`. The documented filename pattern is `events_{seriesId}_grid.jsonl.zst` [S1, S2].
- The reviewed inventory reports 745 LoL event feeds (about 371 MB), 857 VALORANT event feeds (about 852.5 MB), and 856 VALORANT ability supplements (about 169 MB), plus metadata indexes. These are repository file counts and approximate compressed storage, **not** counts of valid games, eligible records, or independent samples [S1, S5].
- The source documents six CSV indexes under `meta/` for cross-game reference and game information, including games, rosters, and characters. It describes `games.csv` information such as map, patch, start time, completion, winner, team sides/scores, session, and session validity; `rosters.csv` describes team/side/player/character/participation relationships. The documentation does not establish a validated player-role field [S1, S2]. Use the live documentation and CSV headers in an approved Phase 2B review before relying on any field or catalog completeness.
- The source describes unstable display names for some teams; use documented IDs for joins and keep display names as source labels, not durable identity keys [S1, S2].
- The compressed corpus is approximately 1.4 GB by the published inventory. The source warns that uncompressed content can be 50–150 times larger, describes about 160 GB for VALORANT and up to about 1 GB per match [S1, S2]. Neither figure means that an individual selected feed will fit a particular machine or that decompression is necessary.

### Event feeds and supplements

- Each `.jsonl.zst` feed is a zstd-compressed UTF-8 JSON Lines file; each line is an event envelope. The documented feeds have a standard zstd frame, no dictionary, and default decoder settings. The source recommends streaming rather than expanding the corpus [S2].
- Events are ordered by `sequenceNumber` within a feed session. The documented envelope/event references include `occurredAt`, `seriesState`, `includesFullState`, and event IDs; supplement joins use the documented `grid_event_id`, `occurred_at`, `player_id`, and `game_id` relationships [S2, S3]. IDs are strings. Do not infer fields beyond the currently documented contract.
- `seriesState` is partial unless `includesFullState` is true. Missing keys in a partial state are not deletions. The source documents explicit `!` reversal events; a consumer must reconcile the corresponding prior state/event rather than count both the original and its reversal [S2].
- A feed can contain multiple sessions. The source identifies three feeds with two sessions, including LoL series `2885343`; sequence ordering must therefore be interpreted within the session, not as one unqualified series-wide sequence [S2].
- The source identifies 58 series ending with an invalid session status (18 LoL and 40 VALORANT). It directs users to validity metadata before counting outcomes. A documented VALORANT restart case rolls back a prior map/session; a result must not be double-counted or combined across restarted sessions without reconciliation [S1, S2].
- The source notes feed gaps and a lower, approximately 1 Hz event cadence in VCT Americas 2025. This can limit event-level timing and spatial conclusions; do not interpolate missing events or generalize that cadence to every competition or feed [S1].
- LoL documentation describes pick/ban activity (including `draftActions`), tower/fortifier/base events, dragon slays by dragon type, Baron, Void Grub, Rift Herald, kills, purchases, and level events [S1]. This establishes that event categories are documented, not that every feed includes complete records or that a metric is valid. The documentation reviewed here does not establish ward-event coverage [S1, S2].
- The VALORANT supplement adds event-time caster spatial information such as position, view, and velocity, quality flags, an `in_grid` indicator, and join references to the series feed [S3]. It describes a snapshot at ability use, not a validated final ability landing/effect location. It is a separate series-linked source; missing, unjoinable, out-of-grid, or poor-quality supplement entries must not be silently treated as valid points.

### Dataset version identification

The documentation does not specify a stable semantic dataset release/version contract. For a future authorized local run, record the GRID repository revision (commit SHA), relevant source-file path and cryptographic digest, metadata snapshot, ingestion adapter/calculation versions, and processing timestamp. A commit SHA identifies a repository snapshot; file digests detect content changes. Neither alone proves license authorization, record validity, or analytical equivalence. Preserve these as provenance fields in an external/ignored local location; do not copy source indexes or event data into the public repository.

## 3. Capability status vocabulary

Every row below is a candidate registry entry, not a runtime-ready capability:

- **DOCUMENTED** — official documentation describes the necessary source information; actual records and coverage have not been validated.
- **RECONSTRUCTION_REQUIRED** — useful calculation depends on session/state reconciliation, event processing, joins, or derived aggregation.
- **RULE_BASED** — deterministic behavior depends on an independently verified game/tournament rule profile rather than match-history evidence.
- **UNVERIFIED** — available authoritative documentation is insufficient to establish the required source semantics or coverage.
- **UNSUPPORTED** — authoritative source information establishes that the capability cannot be provided as proposed from the documented source.

These statuses describe discovery evidence only. None means tested on actual records, production-ready, or authorized for use. A documented source concept can still need extensive reconstruction and record-level validation.

## 4. League of Legends capability matrix

Existing requirement references: `FR-LOL-001`–`FR-LOL-004`, `FR-LOL-008`, `FR-DATA-001`–`FR-DATA-002`, and `FR-EVIDENCE-001`–`FR-EVIDENCE-004` [see requirements](REQUIREMENTS.md#3-functional-requirements).

| Capability / requirement | Coaching purpose; required source information | Official documentation | Proposed calculation; eligibility and quality concerns | Missing-data behavior; required validation | Status |
|---|---|---|---|---|---|
| `CAP-LOL-001` team/opponent identity; `FR-LOL-001`, `FR-LOL-003` | Select an opponent and distinguish teams across series; team IDs, series/game references, display labels. | Team references and metadata indexes [S1, S2]. | Resolve using stable source IDs; never merge records by display name alone. Check aliases/name changes and opponent identity at game/session scope. | Mark unresolved identities unavailable; test joins, name changes, and ambiguous team mappings against approved metadata. | DOCUMENTED |
| `CAP-LOL-002` series/game outcomes; `FR-LOL-003`, `FR-DATA-001`–`002` | Establish eligible historical results; game/session, winner/result and validity references. | `games.csv` result/session fields and invalid-session guidance [S1, S2]. | Reconcile sessions/restarts and apply validity before aggregation; published invalid-series counts are not analytical exclusions until matched to the chosen unit. | Exclude or quarantine unresolved/invalid sessions with reasons; reconcile feed and metadata results on an approved sample. | RECONSTRUCTION_REQUIRED |
| `CAP-LOL-003` champion picks; `FR-LOL-001` | Inspect which champions an opponent selected; team, champion, game and draft-event references. | Pick events and `draftActions` are documented [S1]. | Reconstruct final eligible selections; account for reversed events and duplicate/replayed event risks. | Report incomplete draft records as unavailable; reconcile event stream to final state and metadata identities. | RECONSTRUCTION_REQUIRED |
| `CAP-LOL-004` champion bans; `FR-LOL-001` | Inspect opponent ban behavior; team, champion, game and ban-event references. | Ban events and `draftActions` are documented [S1]. | Reconstruct bans by team and game, retaining order only when validated. | Missing/ambiguous ban records remain unavailable; test reversals and counts against an independently inspected authorized sample. | RECONSTRUCTION_REQUIRED |
| `CAP-LOL-005` pick/ban order; `FR-LOL-001` | Understand draft sequencing and order tendencies; ordered events and session identity. | Event ordering and session semantics [S1, S2]. | Order by documented session sequence and reconcile reversals; do not compare sequence numbers across sessions without a validated rule. | Mark broken order/session joins unavailable; test order against source states and restart boundaries. | RECONSTRUCTION_REQUIRED |
| `CAP-LOL-006` champion selection frequency; `FR-LOL-001` | Prioritize opponent-specific scouting; eligible pick/ban observations, champion/team IDs, patch/side context where available. | Pick/ban events and metadata context [S1, S2]. | Count observed picks and bans separately; if showing rates, define the eligible game/series denominator and treatment of repeats. Do not call use proficiency. | Show counts and sample scope; suppress rates when denominator or filter attribution is incomplete; test aggregation and exclusions. | RECONSTRUCTION_REQUIRED |
| `CAP-LOL-007` observed player champion pool; `FR-LOL-002`, `FR-LOL-008` | Review recorded picks for a player; validated roster/player/champion/game linkage. | Roster and character references plus draft events [S1, S2]. | Aggregate observed usage only after player-to-team/game attribution is verified; role-specific pools depend on `CAP-LOL-008`. | Do not assign a player when attribution is missing; validate roster joins, substitutions, and participation status. | RECONSTRUCTION_REQUIRED |
| `CAP-LOL-008` role attribution; `FR-LOL-002`, `FR-LOL-008` | Compare champion usage by lane/role; a validated role for player, game and pick. | Reviewed documentation describes roster relationships but does not establish a role field [S1, S2]. | Do not infer role from champion, position, or common convention without a validated source/algorithm and approved definition. | Role-filtered views remain unavailable; validate any future role source against labeled records and ambiguity cases. | UNVERIFIED |
| `CAP-LOL-009` champion-pool overlap; `FR-LOL-002`, `FR-LOL-008` | Identify observed champion options shared across selected players/teams; eligible player/champion/role samples. | Requires documented pick, roster and character references [S1, S2]. | Intersect explicitly defined observed champion sets over the same period; distinguish coach-entered pools from historical pools; usage is not proficiency. | Show no overlap result when attribution or period comparability is absent; test set membership and sample boundaries. | RECONSTRUCTION_REQUIRED |
| `CAP-LOL-010` side-specific tendencies; `FR-LOL-001`, `FR-LOL-003` | Compare draft/results by side; team side and game context. | Game/roster side context is documented [S1]. | Group eligible games by recorded side; validate side meaning and consistency across metadata/session joins. | Do not infer missing side; expose unavailable side filters and test all supported side labels. | DOCUMENTED |
| `CAP-LOL-011` historical win rate; `FR-LOL-003` | Contextualize historical performance; valid game winner and team identity. | Winner/result and session validity metadata [S1, S2]. | Wins divided by explicitly eligible completed games; never count invalid/restarted records twice; association is not causal strength. | No rate for missing denominator/outcome; test invalid sessions, ties/unknowns if present, and independent result reconciliation. | RECONSTRUCTION_REQUIRED |
| `CAP-LOL-012` patch-specific tendencies; `FR-LOL-003` | Compare observations within comparable game versions; patch, game and draft/event attribution. | Patch context is documented in game metadata [S1]. | Filter/group only by validated patch labels; do not infer a patch from dates. | Missing patch means the patch-filtered result is unavailable; test patch joins, formatting and period boundaries. | DOCUMENTED |
| `CAP-LOL-013` observed composition patterns; `FR-LOL-003` | Discuss repeated champion combinations; complete eligible team drafts and game IDs. | Draft choices and game references are documented [S1, S2]. | Derive observed sets from completed team drafts; a role-labeled composition requires validated role attribution. Do not assert composition causes outcomes. | Incomplete drafts are excluded with reasons; show no composition result if coverage is insufficient; test duplicate/reversal and grouping rules. | RECONSTRUCTION_REQUIRED |
| `CAP-LOL-014` dragon control / first dragon; `FR-LOL-004` | Review objective acquisition patterns; dragon events/types, team, game and event time. | Dragon slay events and timestamps are documented [S1, S2]. | Reconstruct the surviving event sequence; define control/first-acquisition precisely and distinguish dragon type. | Missing/reversed/ambiguous events are not imputed; compare event result to validated final state and manual approved sample. | RECONSTRUCTION_REQUIRED |
| `CAP-LOL-015` turret events; `FR-LOL-004` | Review structure-taking context; tower/fortifier/base events and team/game/time. | Relevant event categories are documented [S1]. | Count only validated surviving event semantics; clarify whether an event denotes damage, destruction, or another state before defining a metric. | Unsupported event meaning stays unavailable; test event semantics, reversals, duplicate processing and team attribution. | RECONSTRUCTION_REQUIRED |
| `CAP-LOL-016` Rift Herald events; `FR-LOL-004` | Review Herald acquisition/use context; Herald events and team/game/time. | Rift Herald events are documented [S1]. | Derive only the event meaning explicitly validated; avoid treating spawn/kill/use as interchangeable. | Missing or ambiguous transitions stay unavailable; inspect synthetic edge cases and approved source examples. | RECONSTRUCTION_REQUIRED |
| `CAP-LOL-017` Baron events; `FR-LOL-004` | Review Baron acquisition and timing; Baron event/team/game/time. | Baron events are documented [S1]. | Reconstruct validated acquisition events; define the numerator and eligible-game denominator before rate reporting. | No inferred Baron event from absence; validate reversals, timestamps, duplicate events and attribution. | RECONSTRUCTION_REQUIRED |
| `CAP-LOL-018` objective timing; `FR-LOL-004` | Compare objective/event timing; event timestamps, game/session, objective identity. | Event timestamps and objective event categories are documented [S1, S2]. | Derive elapsed times only from a validated time origin/time unit and reconstructed event chronology; no interpolation across gaps. | Hide timing when origin, timestamp, or event state is missing; test UTC conversion, session restart, ordering and outliers. | RECONSTRUCTION_REQUIRED |
| `CAP-LOL-019` game duration; `FR-LOL-004` | Provide match-length context; validated start/end or equivalent game-time semantics. | Start/completion metadata and event times are documented [S1, S2]. | Calculate only from validated timestamps or an explicitly documented game clock; do not equate file end with match end without checking. | Duration unavailable for incomplete/restarted records; reconcile with documented completion and manual source inspection. | RECONSTRUCTION_REQUIRED |
| `CAP-LOL-020` gold-difference progression; `FR-LOL-004` | Assess resource progression; time-aligned team/player gold values and side/team mapping. | The reviewed documentation does not establish complete gold samples or a validated progression field [S1, S2]. | No interpolation or proxy from kills/purchases; define time alignment and missing-state rules only after source validation. | Capability stays unavailable until field coverage, semantics and partial-state behavior are verified. | UNVERIFIED |
| `CAP-LOL-021` historical event timeline; `FR-LOL-004`, `FR-COACH-003` | Inspect relevant events chronologically; ordered session events, timestamps, game links, reversals. | Event order, timestamps, partial states and reversals are documented [S1, S2]. | Build a session-aware reconciled timeline and support a future cutoff without exposing future events in Decision Drills. | Gaps and uncertain order are visible; validate no reversal duplication, restart leakage, or events after a drill cutoff. | RECONSTRUCTION_REQUIRED |
| `CAP-LOL-022` metadata-observed champion usage; `FR-LOL-001` | Review which champions appear for a team in eligible completed games using documented roster assignments; team, champion, game, session and participation references. | `rosters.csv` and `games.csv` are documented [S1, S2]. | Count distinct eligible completed games per team/champion with an active roster assignment; do not interpret rows as picks, bans, draft order, proficiency, or outcomes. | Unknown joins, duplicate conflicts, invalid sessions, and incomplete rosters exclude games; duplicate rows are collapsed. The participation/completeness policy requires owner review before real exposure. | DOCUMENTED |

## 5. Smallest useful LoL opponent-preparation set

The narrowest coach-useful historical workflow supported by documentation is opponent identity + eligible series/game selection + champion picks/bans and their observed frequency, with patch and side context only where validated (`CAP-LOL-001`–`006`, `010`, `012`). This directly supports the question “what has this opponent repeatedly picked or banned in the available sample?” and can be inspected without claiming player proficiency. It requires valid session/outcome handling, draft reconstruction, a defined denominator for any rate, and Evidence DNA. Role-based pools, compositions, macro statistics and win rates are not prerequisites for this first scouting slice and remain separately gated.

## 6. Fearless Draft rule dependencies

Historical scouting and the deterministic draft simulator are separate capabilities. The simulator can remain useful without GRID champion-pool observations: coaches can enter their own candidate pools and draft plans, while a versioned, authoritative champion catalog and explicit rules profile drive legality. Such inputs must be labeled coach-authored; absent historical pool data must not block rule checks.

| Capability / requirement | Dependency and proposed behavior | Eligibility, uncertainty and validation | Status |
|---|---|---|---|
| `CAP-RULE-001` configurable series; `FR-LOL-005` | Explicit best-of length and versioned rules profile; validate each game slot under that profile. | Source must be the applicable tournament rulebook for the target event/season; reject unknown or conflicting variants. Test supported lengths and invalid profiles. | RULE_BASED |
| `CAP-RULE-002` champion catalog; `FR-LOL-006`–`007` | Versioned champion identity/catalog and any applicable availability/disable list. | `characters.csv` is a documented reference, not proof of a complete current patch/tournament-legal catalog. Verify source, aliases, patch and update process. | UNVERIFIED |
| `CAP-RULE-003` standard pick/ban legality; `FR-LOL-006`–`007` | Apply an explicitly sourced pick/ban sequence, uniqueness and availability constraints. | Require official game/tournament rules for exact turn/order semantics, champion eligibility, side, and exceptions; do not assume a universal format. | RULE_BASED |
| `CAP-RULE-004` Fearless restrictions; `FR-LOL-005`–`007` | Apply the selected tournament's cross-game restriction profile to series choices. | Verify whether restrictions apply to a team, both teams, picks only, bans, or other dimensions from the event's authoritative rulebook; version and cite the profile. No one universal Fearless ruleset is assumed. | RULE_BASED |
| `CAP-RULE-005` role/player pool depletion; `FR-LOL-008` | Compare remaining legal choices with an explicitly attributed observed or coach-entered pool. | Historical input requires validated player/role attribution and a declared window; coach-entered pools are a distinct evidence class. Missing pools do not invalidate legal rules checking. | RULE_BASED |
| `CAP-RULE-006` branch/compare/stress test; `FR-LOL-009` | Duplicate independent scenarios and recompute legality/availability under the same or explicitly changed profile. | Validate that changes do not mutate the baseline; display rule effects only, not strategic quality or win probability. | RULE_BASED |
| `CAP-RULE-007` save and explain validation; `FR-LOL-010`–`011`, `FR-EVIDENCE-002` | Record selections, profile/version/source, validation result, and coach notes separately from historical evidence. | Test reproducibility, rule-source traceability, invalid selection handling, and correct labeling as deterministic rule validation. | RULE_BASED |

Authoritative sources required before configuring a real competition include the target tournament's current official rulebook/format, official Riot/game rules where applicable, the applicable versioned champion catalog and disable rules, and any organizer clarification that changes draft constraints. Record source URL, title, version/effective date, retrieval date, and an owner-approved profile. If rules are ambiguous, block validation and ask for clarification. No tournament rule profile is selected in this discovery.

## 7. VALORANT capability matrix

Existing requirement references: `FR-VAL-001`–`FR-VAL-004`, `FR-DATA-001`–`FR-DATA-002`, and `FR-EVIDENCE-001`–`FR-EVIDENCE-004` [see requirements](REQUIREMENTS.md#3-functional-requirements).

| Capability / requirement | Coaching purpose; required source information | Official documentation | Proposed calculation; eligibility and quality concerns | Missing-data behavior; required validation | Status |
|---|---|---|---|---|---|
| `CAP-VAL-001` team/player identity; `FR-VAL-001`–`004` | Select a team/player and join roster, map and event context. | Team/player references and roster metadata are documented [S1, S2]. | Join by source IDs; test roster substitutions, duplicate names and session scope. | Unresolved IDs remain unavailable; verify joins on approved metadata. | DOCUMENTED |
| `CAP-VAL-002` map/game result; `FR-VAL-001` | Provide opponent map and game-level outcome context; map, winner, side/score and game/session. | `games.csv` documents map, winner and team side/score context [S1]. | Aggregate map/game outcomes only from eligible reconciled games; report sample counts and not infer causal map strength. | Hide unsupported map/outcome fields; reconcile result and session validity before reporting. | RECONSTRUCTION_REQUIRED |
| `CAP-VAL-003` round outcomes/timelines; `FR-VAL-001` | Inspect round-by-round patterns; round identity, winner, side, timestamp/order and session. | Event-by-event feed and ordering are documented, but actual round-level coverage/semantics have not been validated [S1, S2]. | Reconstruct rounds by game/session and validated round/event boundaries; do not equate feed order alone with a complete round record. | Partial/gapped rounds remain unavailable; validate round boundaries, score transitions, restart and reversal behavior. | RECONSTRUCTION_REQUIRED |
| `CAP-VAL-004` attack/defense context; `FR-VAL-001`–`002` | Compare results/events by recorded side; side assignment and game/round. | Roster/game side context is documented [S1, S2]. | Use recorded sides only after confirming when side is assigned and how it changes between halves/rounds. | Do not infer attack/defense from map or team name; validate side transitions against an authorized sample. | DOCUMENTED |
| `CAP-VAL-005` agent compositions; `FR-VAL-001` | Review agents selected for a team/map/period; roster, character, game and player joins. | Roster and character metadata is documented [S1]. | Aggregate observed composition by a validated game/round unit; call it observed use, not proficiency or causal performance. | Incomplete roster/participation data yields partial coverage; reconcile substitutions, agent IDs and game links. | RECONSTRUCTION_REQUIRED |
| `CAP-VAL-006` elimination / first elimination; `FR-VAL-001` | Analyze recorded elimination sequences and first elimination; event identity, actor/target/team, game, round and order. | Event feeds are documented, but complete elimination semantics and coverage must be verified [S1, S2]. | Derive first elimination only after validating the elimination definition, ordering, reversals and side attribution. | Ambiguous or missing events do not become zero; compare reconstructed sample with final state and manually reviewed cases. | RECONSTRUCTION_REQUIRED |
| `CAP-VAL-007` ability casts and recorded cast locations; `FR-VAL-002`–`003` | Inspect where documented ability-cast events were recorded; supplement/series join, actor, ability, game/map and spatial quality. | Supplement describes caster position/view/velocity at ability use, quality indicators, `in_grid`, and feed joins [S2, S3]. | Display only validated joined cast snapshots; filter low-quality/out-of-grid observations transparently; require approved map coordinate transforms. | Unmatched/poor-quality points are excluded with reasons; validate joins, coordinate orientation/scale, missingness and semantic labels. | DOCUMENTED |
| `CAP-VAL-008` spatial regions/density; `FR-VAL-002` | Compare observed cast snapshots in map regions; validated cast points, map geometry and context filters. | Source documents spatial cast information but does not validate MatchBraid's geometry or aggregation [S3]. | Aggregate recorded event-time positions only; define region/binning, normalization and sample threshold. | No map/transform or insufficient sample means no heatmap; test coordinate transforms with synthetic fixtures and authorized source checks. | RECONSTRUCTION_REQUIRED |
| `CAP-VAL-009` operator-related events; `FR-VAL-004` | Investigate supported operator-specific events by map/player/side/phase. | Documentation reviewed does not establish a complete operator event contract [S1–S3]. | Define event classification only after source semantics and attribution are verified; no inference from unrelated events. | Keep the profiler unavailable until event coverage/meaning is validated; test false-positive classifications. | UNVERIFIED |
| `CAP-VAL-010` weapon context; `FR-VAL-001`, `FR-VAL-004` | Contextualize events by weapon only if a validated event/source provides it. | The reviewed documentation is insufficient to establish complete weapon event/purchase semantics [S1, S2]. | Do not infer purchase from eliminations, operator use or loadout assumptions. | Omit weapon filters/context when absent; validate event meaning and coverage first. | UNVERIFIED |
| `CAP-VAL-011` economy; `FR-VAL-001` | Compare supported round economy; validated buy/spend/inventory values at defined round points. | The reviewed documentation does not establish complete economy fields or semantics [S1, S2]. | Calculate only from validated values and explicit round timing; no inferred purchases or missing-value imputation. | Feature stays unavailable until field/coverage validation; test partial states, resets and reconciliation. | UNVERIFIED |
| `CAP-VAL-012` equipment; `FR-VAL-001` | Assess supported equipment state; item/ownership/time/round and player identity. | Equipment coverage and state semantics are not established by reviewed documentation [S1, S2]. | Avoid interpreting incomplete snapshots as purchase behavior or full loadouts. | Mark absent coverage unavailable; validate item/owner/time semantics before any aggregate. | UNVERIFIED |
| `CAP-VAL-013` round event timeline; `FR-VAL-001`, `FR-COACH-003` | Review event chronology and support leakage-safe drills; ordered events, timestamps, game/round/session. | Session ordering, timestamps, partial state and reversals are documented [S1, S2]. | Reconstruct chronology within sessions and preserve cutoff semantics; feed gaps and cadence constrain claims. | Surface gaps/uncertainty; test ordering, reversals, restart and future-event exclusion. | RECONSTRUCTION_REQUIRED |
| `CAP-VAL-014` final landing/effect location; `FR-VAL-003` | Would depict ability endpoint/effect rather than caster event position. | Supplement documents caster position/view/velocity at use, not a validated final landing/effect position [S3]. | Do not calculate or label the cast snapshot as a landing/effect point. | Keep such visualization unavailable unless a separately authorized authoritative source supports the exact semantics. | UNSUPPORTED |
| `CAP-VAL-015` continuous movement/exact sightlines; `FR-VAL-002`–`004` | Would infer trajectories or precise vision from sparse spatial events. | The supplement provides use-time spatial snapshots and documented cadence limitations, not a validated continuous trajectory/sightline contract [S1–S3]. | Do not interpolate motion or infer line-of-sight. | Exclude these interpretations; revisit only with authoritative source data and a separately validated model. | UNVERIFIED |

### Recommended initial VALORANT workspace

After authorized validation, a compact **map and starting-side result summary** is a useful first shared-architecture demonstration: compare an opponent's eligible game-level results by documented map and team-side context, with counts and Evidence DNA (`CAP-VAL-001`–`004`, `FR-VAL-001`). Keep round outcomes, economy, ability spatial plots, operator profiling and causal claims out of this slice unless independently validated. If the required metadata is incomplete or the sample too small, show the limitation and do not manufacture a result.

## 8. Data integrity and analytical risks

1. **Session identity:** sequence numbers are session-scoped. Partition by feed/session and keep restart boundaries; never merge solely by series ID.
2. **Partial state:** absence from a partial state is not deletion. Apply documented explicit reversals and preserve before/after provenance.
3. **Invalidity and finality:** use session validity and completion semantics before outcome calculations. Distinguish discovery, parsed, eligible, excluded and unresolved records.
4. **Restart/reversal double counts:** a restarted VALORANT map and `!` events can invalidate naive event totals. Ingestion must be replay-safe and recompute affected derived state deterministically.
5. **Gaps and cadence:** missing events and 1 Hz samples in a documented competition reduce temporal/spatial resolution; do not interpolate or generalize cadence across the corpus.
6. **Metadata joins:** IDs are authoritative join keys where documented; team display names can change. Player participation, substitutes and role attribution need explicit validation.
7. **Incomplete semantics:** an event name or position snapshot is not enough to assign a business meaning. Confirm what tower, objective, elimination, ability, weapon or round event states represent before metric design.
8. **Selection bias/denominators:** file counts are not valid game counts. Every rate needs an explicit eligibility rule, unit of analysis, denominator and exclusion trail; sample sizes and filters must be visible.
9. **Patch/catalog changes:** patch labels and character references require version/context validation; historical use does not establish current availability or skill.
10. **Restricted outputs:** metadata, raw feeds, extracts, local databases and reconstructable derivatives remain governed data. Keep them outside the MatchBraid checkout and AI context; synthetic public fixtures must be independently authored and checked for provenance.

## 9. Preliminary reusable processing design

This is a conceptual responsibility flow, not a final storage or schema decision:

```text
Source discovery → Metadata inventory → Streaming event reader → Game adapter
                 → State reconciliation → Integrity validation
                 → Analytical storage → Metric registry → Evidence DNA
```

| Responsibility | Shared platform behavior | Game/source-specific behavior |
|---|---|---|
| Source discovery and versioning | Require an approved external `STL_DATA_DIR`; record repository revision, source-file digest, metadata snapshot and processing versions. | Recognize LoL/VAL paths, series indexes and VAL ability supplement. |
| Metadata inventory | Inventory before event feeds; record discovered counts separately from validated/eligible counts. | Interpret game, tournament, team, roster, character, map, patch and session context only where documented and validated. |
| Streaming reader | Read one compressed JSONL feed incrementally; preserve line/event references and bounded memory. | Zstd reader and supplement join; source docs indicate Python 3.14 `compression.zstd` or the `zstandard` package. Current Python is 3.13.5, so the standard-library path is not available in this environment; no package is installed or selected here. |
| Adapter and reconciliation | Keep source semantics, record lineage, parser errors and deterministic replay contracts explicit. | Game-specific event reducers for LoL draft/objectives and VAL rounds/eliminations/spatial supplement; merge partial states and process session-local sequence/reversals. |
| Integrity and eligibility | Maintain per-record status and exclusion reason; validate identity, chronology, duplicates, missing fields, references, and deterministic outcomes. | Apply session validity, restart handling, game-specific event rules and supplement quality/join validation. |
| Analytical storage and metric registry | Store only validated derived structures required by registered queries; retain calculation/version/filter contracts and source references. | Separate game-specific metrics and semantics; choose storage format, retention, migrations and query engine only after approved architecture review. All data-bearing artifacts remain external/ignored. |
| Evidence DNA | Attach source version, eligible/excluded references, parameters, metric/calculation version, sample, numerator/denominator and limitations. | Expose game-aware source references; keep rule validation provenance separate from historical record evidence. |

**Incremental/idempotent processing proposal:** identify each source input by repository revision + file digest + series/session identity; key normalized events by documented source identity and session context; rerunning the same adapter/version must not duplicate records. A changed source digest or adapter version creates a traceable new processing snapshot. Reversals retract or revise the affected derived facts, not merely append a second count. Restarted sessions are isolated until a source-validated reconciliation rule says how to treat them. Missing fields are represented as missing/unknown, not zero or inferred values. These are design proposals to validate; no ingestion implementation or database schema is selected.

## 10. Evidence DNA feasibility

The required trace appears feasible as a product contract, but source completeness and practical disclosure limits remain to be tested. For each result, retain locally:

- dataset/repository snapshot, relevant file digest and metadata version;
- game, series, game/session identity and source event references (including event/sequence references only where the source documents them);
- eligibility policy, eligible unit count, excluded/unresolved records and explicit reasons;
- user filters/parameters, metric definition, calculation/adapter version and deterministic query version;
- numerator and denominator for rates, or count/unit for non-rate results;
- source time scope, known feed gaps/partial-state/restart caveats and limitations;
- for rules: rules profile/version, authoritative source, configured inputs and validation result, stored separately from historical evidence.

The UI can expose a human-readable lineage summary and local, authorized source references without exposing unrestricted raw GRID records or offering raw-feed downloads. Public/demo surfaces must use only human-reviewed, permitted summaries; MatchBraid's policy is stricter than the narrow license demo provisions and bars raw/reconstructable GRID data from external AI providers. If a lineage field cannot be established, mark it unavailable and prevent the result from being called fully verified.

## 11. First League of Legends vertical slice

Recommend **opponent pick/ban frequency by champion**, with patch and side context only when those metadata fields validate. It directly supports opponent preparation and stays independent of uncertain role attribution, gold progression or predictive claims. The initial result should prefer observed counts; any normalized rate requires an explicitly documented eligible-game denominator.

After data access is approved and Phase 2B confirms support, the slice should include:

1. Local, external GRID path and metadata-first selection of a small set of completed, valid LoL series for one opponent/period.
2. Streaming event ingestion with source revision/digests, feed/session boundaries, pick/ban reconciliation and record exclusion reasons.
3. One registered deterministic metric: observed pick or ban count per champion for the selected opponent and eligible games (with a rate deferred until its denominator policy is approved).
4. One deterministic query grouped by champion and filtered by opponent plus validated patch/side context.
5. One declarative reusable workspace specification referencing the registered metric and component.
6. One reusable analytical component rendering the observed champion counts, eligible sample size and unavailable/partial state.
7. A context filter that changes the query and the evidence scope consistently.
8. Evidence DNA with dataset/file version, eligible games, exclusions, filters, calculation version, source references and limitations.
9. Synthetic automated fixtures for valid/reversed/invalid sessions, missing identity/context, duplicate processing and expected deterministic counts; fixtures must contain no GRID-derived records.
10. A local validation procedure comparing the result and exclusions with manually reviewed, authorized source records, without transferring raw or reconstructable data to AI providers or public outputs.

This recommendation does not approve data access, define a GRID parser/schema, or claim that the metric is already supported. If pick/ban coverage or identity joins fail sample validation, stop and revise the slice rather than substitute fabricated data.

## 12. Controlled Phase 2B sample validation plan

### Preconditions and storage

1. Obtain explicit owner/task approval for the intended local purpose and period; reread the current GRID README, `AGENTS.md`, complete license, and applicable official rules. Confirm that use is still within the license period and terms.
2. Keep the GRID repository outside MatchBraid, referenced by `STL_DATA_DIR` (default `../stl-hackathon-2026-grid-starter`). Keep raw feeds, metadata copies, derived records, logs containing restricted details and analytical databases outside agent-accessible/project paths wherever practical.
3. Start with metadata-only inventory and record its source commit/digest, counts and limitations. Select the smallest relevant series sample by documented identity, valid session status, patch/period and completeness indicators; do not select by feed count alone.
4. **Historical storage estimate:** Phase 2A observed 5.0 GiB free. Official documentation reports about 1.4 GB compressed for the corpus and about 160 GB expanded VALORANT data; full-corpus expansion remains out of scope. The documentation provides no guaranteed per-series minimum or working-database size. The current utility uses a configurable default 20 GiB free-space reserve and a 2 GiB total compressed-source limit; these are conservative operational defaults, not GRID requirements. Recheck storage before every owner-run validation.
5. Python 3.13.5 is installed. The GRID instructions' standard-library `compression.zstd` option requires Python 3.14+, while `zstandard` is an alternative. No Python zstd package was installed for this spike; a local `zstd` executable was available. The utility prefers the Python package/standard-library reader when present and falls back to the `zstd` executable.

### Phase 2B local validation utility

The isolated discovery utility is [`tools/grid_validation/`](../tools/grid_validation/). It is not production ingestion or a metric implementation. It inventories only the LoL series index and the documented games/characters metadata first, then deterministically selects a bounded series sample and streams selected compressed feeds. It checks documented envelope identity/correlation/timestamp/series/sequence fields and event identity/type/full-state markers, detects session/game boundaries and duplicates, and checks champion/team attribution. It counts only explicit team pick/ban events; it does not calculate rates, proficiency, win probabilities, or other analytics. M3B adds a gated normalized-export helper in `tools/grid_validation/adapter.py` and a strict offline loader in `backend/src/matchbraid/analytics/grid_draft.py`; neither is imported by the application, registry, API, or renderer. The exporter produces no records unless the existing validation/reconciliation gate passes, an authoritative draft-rules reference is present, and normalized metadata is complete. The backend loader reuses the existing DuckDB metric engine and rejects duplicate catalog identifiers, identical game participants, and invalid action types. Expected pick/ban counts remain owner-supplied per rules profile; they are never inferred from a tournament name or applied as a universal default.

The owner authorized this bounded local run after review of the current official README, `AGENTS.md`, and complete license. `--confirm-data-authorization` is an operator attestation, not a license check. The utility refuses data paths inside the MatchBraid checkout and rejects report paths inside/overlapping the checkout, data repository, `.junie/`, or `.air/`. The configured GRID checkout was confirmed at the expected sibling path outside MatchBraid; only the presence of its root, `lol/`, and `meta/` directories was checked before execution, and restricted contents were not displayed. The obsolete in-checkout-path warning has been removed.

#### Isolated setup (not executed)

The current environment has Python 3.13.5 and `uv` 0.13.9. The available `zstd` executable is sufficient to run without a Python dependency. If the owner prefers the Python reader, the only additional package needed is `zstandard` 0.26.0, compatible with the existing Python 3.13 environment; isolate it rather than changing global Python:

```sh
uv venv --python "$(command -v python3)" .venv
uv pip install --python .venv/bin/python zstandard==0.26.0
. .venv/bin/activate
```

These commands are provided for a future owner-approved run; no environment or dependency was changed in this task.

#### Owner-run sequence

From the MatchBraid project root, after placing the authorized GRID checkout outside the project:

```sh
RUN_TAG="$(date +%Y%m%d-%H%M%S)"
export STL_DATA_DIR="../stl-hackathon-2026-grid-starter"
python3 -m tools.grid_validation inventory \
  --data-dir "$STL_DATA_DIR" \
  --confirm-data-authorization \
  --report-mode restricted \
  --report-dir "../matchbraid-grid-inventory-$RUN_TAG"
```

The inventory report is restricted: inspect it only locally to choose three to five completed, valid LoL series and an opponent team ID. Do not paste IDs, report contents, or derived counts into an AI session. A bounded validation invocation uses the owner-selected values locally:

```sh
python3 -m tools.grid_validation validate \
  --data-dir "$STL_DATA_DIR" \
  --confirm-data-authorization \
  --report-mode restricted \
  --report-dir "../matchbraid-grid-validation-$RUN_TAG" \
  --max-series 3 \
  --max-files 3 \
  --series-id "$SERIES_ID_1" \
  --series-id "$SERIES_ID_2" \
  --series-id "$SERIES_ID_3" \
  --team-id "$TEAM_ID"
```

Replace the shell variables locally with values reviewed from the restricted inventory; do not share them. Use a new report directory for each run. To include one invalid or multi-session edge case, set `--edge-case invalid` or `--edge-case multi-session` and allow one additional file (`--max-files 4`). Default limits are at most five feeds, 500,000 envelopes and events per feed, 1 MiB per line, 1,100 MiB decompressed per feed, 2 GiB compressed source bytes total, a 20 GiB free-space reserve, 64 MiB per metadata file, and a 10 MiB report. Each limit can be adjusted explicitly; keep the sample bounded and retain substantial storage headroom. The selected series are processed in metadata-selected or command-line order, not by reading the corpus.

`--report-mode restricted` writes a mode-`0700` directory and mode-`0600` `restricted-report.json` outside the project and dataset; it can contain team/champion/series/event references and restricted counts. The command's standard output is always a source-safe JSON diagnostic summary containing status/check categories only. `--report-mode safe-summary-only` suppresses the restricted report entirely. The summary includes schema compatibility, per-check pass/fail/review status, missing-field and unsupported-semantic categories, reconciliation, storage, processing, and outstanding issue categories; it contains no source IDs, payloads, champion/team names, or analytical counts. Review it locally before sharing even this summary externally.

For the remaining `draftActions` blocker, use this owner-local procedure: (1) run the restricted validation above for one owner-selected series; (2) open only `feeds[].draft_action_state_checks[]` in the external `restricted-report.json` and review `in_final_full_state`, `state_draft_action_count`, `event_draft_action_count`, `count_matches`, and `element_shape` (`element_keys`/`element_key_types`, never element values); (3) if those keys/types do not establish the team, action, champion, and ordering mapping, inspect only those elements in the local feed with a local JSON viewer and record schema-level findings in this specification without copying values or identifiers; (4) independently author synthetic fixtures for the reviewed mapping and add regression tests before enabling any adapter. Do not paste the report, key names, or inspected values into an AI session; only a reviewed, value-free schema description may be added to the specification by the owner.

Expected pick/ban counts are deliberately not assumed. Optional `--expected-picks-per-game` and `--expected-bans-per-game` require both values plus an owner-reviewed `--draft-rules-reference`; those values are applied to total per-game observed events and are not enabled in the example command. Without them, the utility reports `draft_completeness_unverified`. The utility now separates documented ordering from unsupported continuity assumptions: sequence numbers must start at one and increase without regression or duplication within a session, while forward gaps are recorded only in the restricted report because the official contract does not promise contiguous numbers. Feed-session boundary events may set `includesFullState` without a `seriesState` payload; they are control markers, and only actual state payloads advance reconstruction. For picks and bans, a `series-started-game` window is used when active; otherwise the unique game reference in the event's partial `seriesState` or `seriesStateDelta` supplies context, and missing, ambiguous, or metadata-unknown references remain errors. Feed/metadata session identity is verified only when ordinal session labels and per-session final-state game IDs match the metadata game scope; otherwise `feed_to_metadata_session_identity_unverified` remains explicit. Partial state is counted as partial but never reduced (`partial_state_not_reduced`); non-draft event semantics are reported as unassessed and not calculated. Draft reversals are flagged and affected games excluded rather than reduced; `draftActions` elements are not interpreted because their element schema is undocumented. The restricted report records only local structural shape and per-game state/event count comparisons; it does not resolve element identity. This tool is intentionally fail-safe, not evidence that these semantics are supported.

#### Synthetic validation and actual-data status

The independently authored test fixtures are generated by `tools/grid_validation/tests/synthetic.py`; they do not contain or derive from GRID records. In addition to the prior cases, tests cover repository-relative LoL feed paths, filtering the cross-game `games.csv` index by `title`, title-scoped champion IDs, safe-summary category allowlisting, and rejection of unexpected summary fields. Regression cases also cover session-boundary control markers, non-boundary full-state payload failures, non-contiguous but ordered sequences, regressions, pre-game draft state/delta game attribution, state-referenced reversals, and ordinal/game-scope session identity. Command run: `python3 -m unittest discover -s tools/grid_validation/tests -t .` — **49 tests passed**. This verifies utility behavior on synthetic contracts only.

**Bounded actual-data result (safe summary only):** The metadata inventory completed with `schema_compatibility=compatible`, `validation_status=passed`, and no diagnostic categories. After correcting the parser assumptions above, one automatically selected validation attempt completed within storage limits with `schema_compatibility=compatible`, `validation_status=needs_review`, `reconciliation_status=unresolved`, and storage/processing checks passed. `full_state_payload_missing`, `sequence_gap_or_regression`, `draft_without_game_context`, and `feed_to_metadata_session_identity_unverified` were no longer emitted. Remaining safe diagnostics were `draft_actions_element_schema_unresolved`, `draft_event_state_reconciliation_unresolved`, `draft_completeness_unverified`, `partial_state_not_reduced`, `non_draft_reversal_not_reduced`, and `non_draft_event_semantics_not_assessed`. Local structural probes confirmed ordinal/game-scope session identity and matching per-game `draftActions`/event counts, but element identity and action mapping remain unverified, so reconciliation was not relabeled. The state-root `draftActions` collection did not reconcile series-wide; only the per-game arrays matched observed events. No restricted report was written or viewed; probes emitted only fixed category/boolean results, and no raw identifiers, event payloads, analytical counts, or champion/team names were emitted to the agent session. Because semantic blockers remain, the requested expansion to three series was not run. Actual record compatibility and the pick/ban metric remain **UNVERIFIED**; owner-local manual reconciliation is required.

**M3B bounded result (safe summary only):** The same six diagnostics remain; no `draft_game_context_conflict` was observed. Active-game/partial-state conflicts now fail closed in synthetic regression tests. Safe probes found the sampled metadata sufficient for normalized game construction (game number, ISO date prefix, patch, sides, and team names) without emitting those values. The offline adapter remains blocked with `existing_validation_gate_not_passed` and produced no records. Draft completeness remains unverified because no authoritative per-tournament rules reference has been approved; expected counts without such a reference now fail closed. The three-series and edge-case runs were not performed because one-series event/state identity reconciliation has not passed.

**Official GRID support question required before further implementation:** "For LoL `seriesState.games[].draftActions[]`, what are the authoritative element fields and semantics for (1) action identity, (2) pick versus ban type, (3) acting team, (4) champion, and (5) sequence/order? Are the arrays cumulative per game, do entries correspond one-to-one with `team-picked-character`/`team-banned-character` events, and how are reversals or replayed records represented? Please also identify the authoritative source for tournament-specific pick/ban counts." This question may be sent without record values, identifiers, or payloads. Do not implement a parser from inferred field names; use the owner-local procedure above or GRID's documented answer.

### Validation sequence

1. **Metadata first:** inspect only approved local indexes and headers; verify source IDs, game/series/session validity, identity joins, patch/map/side/roster coverage, and candidate sample size. Do not copy restricted indexes into this repository.
2. **Choose a bounded sample:** start with the smallest number of series that can exercise valid and known negative/edge conditions; include an invalid/restarted/multi-session case only if present and authorized. Limit file count and output size before opening any event feed.
3. **Stream locally:** use the bounded utility on selected compressed feeds; do not decompress whole directories or print raw events. Keep its detailed output local and external to the checkout; stdout is limited to the safe diagnostic format.
4. **Build synthetic fixtures separately:** the spike's independent synthetic fixtures cover valid draft actions, partial state, reversals, multiple sessions, restart/rollback, invalidity, duplicates, missing fields/references, limits, and report safety. Extend them only with independently authored contracts, never copied or transformed GRID records.
5. **Validate metric eligibility:** specify the unit, filters, denominator (if any), valid-session policy and exclusions before calculating. Reconcile a small set manually against authorized local records; compare parser events, final state and metadata results where available.
6. **Verify Evidence DNA:** ensure each test result resolves locally to its source version/reference, eligible/excluded records and reasons, filter/metric version and limitations. Check that public UI/logs/exports contain no raw or reconstructable data.
7. **Security/license review:** confirm no GRID files, raw-derived fixtures, credentials, or restricted outputs enter Git staging, project/AI context, screenshots or provider requests. Do not send raw or reconstructable data to external AI providers. Stop and report any licensing, provenance, disk, or data-integrity blocker.
8. **Report only verified findings:** distinguish source-documented facts, records inspected locally, exclusions, unresolved semantics, synthetic test outcomes, and metrics validated on the authorized sample. The current utility and its synthetic tests do not establish actual-data compatibility or validate a metric.

## 12A. Metadata-first champion usage (M3C)

A separate metadata-only gate reads `lol/series.csv`, `meta/games.csv`, `meta/teams.csv`, `meta/characters.csv`, and `meta/rosters.csv`. It never opens a compressed event feed and does not depend on `FeedValidation`, feed/session identity, expected pick/ban counts, or `draftActions`. The metric is: **for each team and champion, count distinct eligible completed games with a validated active roster assignment**. Roster rows are not draft picks; historical bans and draft order remain unavailable.

The gate checks title scope, catalog and series identity, game/session consistency, completion, winner attribution, two distinct participants, roster joins, participation status, five active players per team, duplicate/conflicting rows, and champion identity. Exact duplicate rows are collapsed; inactive rows are not counted. The participation/completeness policy is versioned and must be explicitly owner-reviewed; unknown statuses, active rows without champions, incomplete rosters, and conflicting assignments exclude the affected game. Only the five source digests, policy version, and gate version may form the dataset version. The offline export reuses opaque source references and the shared `DraftDataset`/DuckDB boundary; the application still does not load real metadata.

Bounded local result (safe summary only, `metadata-usage-gate-v2`): `schema_compatibility=compatible`, `validation_status=needs_review`, `coverage_status=partial`, `policy_reviewed=false`, `attestation_verified=false`, and storage/processing passed. Categories were `metadata_policy_attestation_required`, `metadata_game_not_finished`, `metadata_incomplete`, `metadata_session_invalid`, `metadata_winner_unresolved`, `metadata_roster_incomplete`, and `metadata_roster_champion_unresolved`. No dataset-level blocker was detected; eligible and excluded games were both present, and the excluded games remain in normalized scope with their categorized reasons. A synthetic-only attestation test verified the export path and exclusion preservation, but it is not owner authorization and no real export was written. The active/inactive vocabulary was observed locally; active rows with empty champion assignments are excluded rather than reinterpreted. Real activation remains blocked pending an owner-issued attestation and local reconciliation of the excluded games. The event-backed draft gate is separate and unchanged.

**Owner attestation procedure (required):** (1) run `metadata-validate --report-mode restricted --report-dir <new external directory>` and review every excluded game and reason in the local `restricted-report.json`; (2) run `metadata-attest --report <that report> --output <new external attestation.json> --reviewer <name> --confirm-review`; (3) rerun `metadata-validate --policy-attestation <attestation.json>`. The attestation must match policy `lol-metadata-usage-v1` and all five source digests, and is invalid after any source change. The safe summary never prints the reviewer, digests, or record values. Real mode must remain disabled until this procedure and the activation review are complete.

## 12B. Fearless Draft planning profile (M4A)

The planner implements the documented [2025 First Stand Fearless restrictions](https://lolesports.com/en-AU/news/fst-2025-primer), with the [official FST ruleset](https://cmsassets.rgpub.io/sanity/files/dsfx7636/news/1696c93dc7040eba9f6194668d3402dcb8b74dca.pdf) as the standard-draft reference. Any champion picked in an earlier game is unavailable to both teams in later games; standard bans remain ten per game, and completed FST games supply ten Fearless Bans per prior game. The app supports Bo1/Bo3/Bo5 planning, but does not claim FST used Bo1 or that this profile applies to other tournaments or 2026 competitions.

The deterministic rules module uses a five-pick/five-standard-ban-per-team 5v5 planning model, consistent with the FST ruleset's five-player roster minimum and ten standard bans. It distinguishes confirmed locks from completed games from projected locks from earlier hypothetical games, blocks duplicate champions and over-limit selections, and recomputes all later availability from saved inputs. Completed games are immutable and require the full standard draft. Coach-authored role pools and remaining/depleted pools are labeled separately from historical evidence; no proficiency, win probability, or strategic score is calculated.

Scenario inputs persist in the optional bounded `WorkspaceSpec.scenarios` collection; derived validity, availability, and evidence are not stored as analytical results. The draft API performs deterministic assessment/apply operations, and Evidence DNA records `hypothetical_scenario` with the rule source, scenario digest, and findings. The profile and synthetic champion catalog are versioned; unknown profiles/catalogs fail closed. Real GRID activation remains unchanged and blocked.

**Real champion catalog investigation:** Riot's Data Dragon exposes versioned public JSON (for example `16.24.1` and `cdn/<version>/data/en_US/champion.json`) with no API key or runtime SDK requirement. It is not automatically authorized for this application: Riot's Legal Jibber Jabber limits commercial projects and app use unless a written license or valid project-specific Riot API key and API terms cover it, with a fan-project notice required for permitted noncommercial community projects. Keep the independently authored 80-champion synthetic catalog for this milestone. A real catalog requires an owner-reviewed license/authorization, a pinned version and digest, attribution, and a local import step; it must not be fetched at runtime.

## 12C. Match preparation and saved evidence (M7A)

Match preparation is a local coach-authored artifact, not an analytical dataset. The SQLite schema stores one row per preparation session, workspace links with pinned workspace revisions/digests and optional scenario IDs/digests, and saved findings. A preparation session records game, teams, planned date, best-of, title, notes, historical period, tournament context, objectives, checklist/brief content, and linked workspaces; unavailable context is explicitly labeled `Unavailable`. Workspace links may become stale or disappear if the source workspace changes or is deleted; saved findings are independent snapshots and are not deleted with a workspace.

A saved finding is captured server-side at save time from the in-memory evidence entry and its exact displayed result. The versioned snapshot envelope contains the complete Evidence DNA record (classification, metric/calculation, sample, filters, dataset/version/digest, source references, limitations, rule/comparison context) plus the metric/comparison result payload and a snapshot digest. Client-supplied snapshots are not accepted. If evidence has expired or been evicted, saving fails with `EVIDENCE_NOT_FOUND` and requires a fresh execution; an already-saved snapshot remains available after restart or eviction. Snapshots are bounded to 256 KiB per finding and 50 findings per session, live only in the local application database, and are never added to `WorkspaceSpec`, Git, prompts, or external AI context. They contain derived coaching evidence, not raw GRID records. Coach-authored observations remain a separate class and are never relabeled as observed evidence.

## 13. Environment and outstanding questions

Read-only environment check on 2026-12-10:

| Check | Observation |
|---|---|
| Available disk | 5.0 GiB free on the project volume (98% capacity used), as observed during Phase 2A. |
| Python | `python3` 3.13.5. |
| Node.js | 26.13.1. |
| `uv` | 0.13.9. |
| `pnpm` | 11.22.0. |
| Docker | Daemon reachable; server 29.8.2. |
| Git origin | `https://github.com/shojibur/matchbird.git`; differed from canonical `https://github.com/shojibur/matchbraid` at that historical check. |

Read-only recheck on 2026-12-10:

| Check | Current observation |
|---|---|
| Available disk | 49 GiB free of 228 GiB (74% used). |
| Python | `python3` 3.13.5; `zstandard` is not installed. |
| `uv` | 0.13.9. |
| `zstd` | CLI 1.6.0 available; no Python package installation performed. |
| Docker | Daemon reachable; server 29.8.2. |
| Git origin | `https://github.com/shojibur/matchbraid.git` (canonical URL); not changed during this task. |
| Data path safety | The GRID checkout is at the expected sibling path outside MatchBraid; only directory presence was checked before the authorized run. |

Outstanding before production ingestion or a real-data metric claim:

- Owner authorization and the current official license were reviewed for this bounded hackathon run; any broader, continued, or post-period data use needs fresh authorization and license review.
- The safe metadata inventory passed; reconcile exact current source mappings and the failed feed diagnostics locally against official semantics and authorized records.
- Confirm whether metadata/series counts and identities are complete and what session validity means for each game.
- Establish event-level schemas/semantics, team/player/role attribution, patch/catalog coverage, event gaps, and restart/reversal reconciliation with a bounded authorized sample.
- Verify objective, economy, weapon, elimination, round, spatial and supplement quality semantics before adding capabilities.
- Obtain an authoritative target-tournament draft rules profile and champion catalog/version; do not use a generic Fearless assumption.
- Approve storage, retention, dependency/runtime, data versioning and evidence-reference contracts after sample and architecture review.
- Owner-run local validation and review of the restricted report remain outstanding; the utility's safe summary alone is not data approval or metric validation.

### Recommended next phase

Proceed with the independent Phase 3 architecture baseline and synthetic implementation scaffolding. Keep the real-data adapter and metric behind an explicit validation gate until the owner locally resolves the remaining `draftActions` element semantics, event/state identity reconciliation, draft completeness, and evidence references. Do not increase the data sample merely to make the utility pass.