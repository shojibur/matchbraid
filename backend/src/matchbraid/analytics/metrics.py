"""Metric implementations bound to registry metric definitions.

The registry `Metric` already owns the identifier, version, game, supported filter kinds, required
capabilities, and compatible components; component parameter contracts live on registry
components. An implementation adds only what is needed to execute and explain the metric, and it is
checked against its registry definition at startup so the two can never silently diverge.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass

from pydantic import BaseModel

from matchbraid.analytics.lol_draft import (
    EXCLUSION_DESCRIPTIONS,
    ActionType,
    FilterOption,
    LolDraftAnalytics,
    MetricResult,
    MetricSourceReference,
    SortOrder,
)
from matchbraid.analytics.lol_usage import USAGE_EXCLUSION_DESCRIPTIONS, LolChampionUsageAnalytics
from matchbraid.analytics.valorant import ValorantAnalytics
from matchbraid.registries import METADATA_METRICS, DataMode, EvidenceClassification, Metric, Registry


def _available_for_mode(metric: Metric, data_mode: DataMode) -> bool:
    value = metric.availability.metadata if data_mode == "grid_metadata" else metric.availability.synthetic
    return value == "available"


@dataclass(frozen=True)
class MetricRequest:
    component_id: str
    parameters: BaseModel  # validated against the registry component's parameter model
    filters: Mapping[str, str | None]  # effective value per registered filter kind


@dataclass(frozen=True)
class MetricOutput:
    result: MetricResult
    classification: EvidenceClassification
    source_references: Sequence[MetricSourceReference]
    source_references_truncated: bool


@dataclass(frozen=True)
class DatasetIdentity:
    dataset_id: str
    dataset_version: str
    dataset_digest: str
    synthetic: bool


@dataclass(frozen=True)
class MetricImplementation:
    metric_id: str
    version: int
    calculation_version: str
    calculation_definition: str
    unit_of_analysis: str
    eligibility_policy: tuple[str, ...]
    limitations: tuple[str, ...]
    dataset: DatasetIdentity
    filter_options: Callable[[], dict[str, list[FilterOption]]]
    execute: Callable[[MetricRequest], MetricOutput]


class MetricBindingError(RuntimeError):
    pass


def lol_draft_observed_counts(analytics: LolDraftAnalytics) -> MetricImplementation:
    def execute(request: MetricRequest) -> MetricOutput:
        parameters = request.parameters
        split = getattr(parameters, "split_by", None)
        series: tuple[ActionType, ...] = tuple(split) if split else ("pick", "ban")
        sort: SortOrder = getattr(parameters, "sort", None) or "count_desc"
        run = analytics.observed_counts(
            team=request.filters.get("team"), patch=request.filters.get("patch"), series=series, sort=sort
        )
        classification: EvidenceClassification = (
            "verified_derived_calculation" if run.result.sample.eligible_game_count > 0 else "insufficient_evidence"
        )
        return MetricOutput(
            result=run.result,
            classification=classification,
            source_references=run.source_references,
            source_references_truncated=run.source_references_truncated,
        )

    return MetricImplementation(
        metric_id="lol.draft.observed-counts.v1",
        version=1,
        calculation_version="lol.draft.observed-counts/1.0.0",
        calculation_definition=(
            "For each champion, count the pick actions and, separately, the ban actions recorded in eligible games "
            "within the selected patch. With an opponent selected, only games that team played are in scope and "
            "only that team's own picks and bans are counted; otherwise every participating team's actions count."
        ),
        unit_of_analysis="One draft action (pick or ban) by a participating team in an eligible game.",
        eligibility_policy=(
            *(EXCLUSION_DESCRIPTIONS[reason] + " Such games are excluded." for reason in EXCLUSION_DESCRIPTIONS),
            "Identical repeated action records are collapsed and counted once.",
        ),
        limitations=(
            "Synthetic, independently authored records only; says nothing about real teams or GRID data.",
            "Counts describe observed selections, not champion proficiency, priority, or likelihood of future picks.",
            "No rates, win probabilities, or recommendations are calculated.",
            "Draft order and role attribution are not considered.",
            "Evidence records are held in memory and expire on restart or when the bounded store is full.",
        ),
        dataset=DatasetIdentity(
            dataset_id=analytics.dataset_id,
            dataset_version=analytics.dataset_version,
            dataset_digest=analytics.dataset_digest,
            synthetic=analytics.synthetic,
        ),
        filter_options=analytics.filter_options,
        execute=execute,
    )


def lol_metadata_observed_usage(analytics: LolChampionUsageAnalytics) -> MetricImplementation:
    def execute(request: MetricRequest) -> MetricOutput:
        parameters = request.parameters
        split = getattr(parameters, "split_by", None)
        series = tuple(split) if split else ("observed_game",)
        if series != ("observed_game",):
            raise ValueError("invalid_usage_parameters")
        sort: SortOrder = getattr(parameters, "sort", None) or "count_desc"
        run = analytics.observed_usage(team=request.filters.get("team"), patch=request.filters.get("patch"), sort=sort)
        classification: EvidenceClassification = (
            "verified_derived_calculation" if run.result.sample.eligible_game_count > 0 else "insufficient_evidence"
        )
        return MetricOutput(
            result=run.result,
            classification=classification,
            source_references=run.source_references,
            source_references_truncated=run.source_references_truncated,
        )

    return MetricImplementation(
        metric_id="lol.metadata.observed-champion-usage.v1",
        version=1,
        calculation_version="lol.metadata.observed-champion-usage/1.0.0",
        calculation_definition=(
            "For each team and champion, count distinct eligible completed games with a validated active roster "
            "assignment for that champion. Duplicate roster rows do not increase the count; roster rows are not "
            "interpreted as draft pick events."
        ),
        unit_of_analysis="One team-champion assignment in an eligible completed game.",
        eligibility_policy=(
            *(
                USAGE_EXCLUSION_DESCRIPTIONS[reason] + " Such games are excluded."
                for reason in USAGE_EXCLUSION_DESCRIPTIONS
            ),
            "Identical repeated roster rows are collapsed and counted once.",
        ),
        limitations=(
            (
                "Synthetic, independently authored records only; says nothing about real teams or GRID data."
                if analytics.synthetic
                else "Owner-attested GRID metadata only; no event feeds or reconstructed draft actions are read."
            ),
            "Counts metadata-observed champion assignments, not draft picks, bans, proficiency, or future priority.",
            "Historical bans and draft order are unavailable.",
            "No rates, win probabilities, role attribution, or recommendations are calculated.",
            "Evidence records are held in memory and expire on restart or when the bounded store is full.",
        ),
        dataset=DatasetIdentity(
            dataset_id=analytics.dataset_id,
            dataset_version=analytics.dataset_version,
            dataset_digest=analytics.dataset_digest,
            synthetic=analytics.synthetic,
        ),
        filter_options=lambda: {
            kind: options for kind, options in analytics.filter_options().items() if kind in {"team", "patch"}
        },
        execute=execute,
    )


def _scouting_filter_options(
    analytics: LolChampionUsageAnalytics, kinds: tuple[str, ...]
) -> Callable[[], dict[str, list[FilterOption]]]:
    def options() -> dict[str, list[FilterOption]]:
        available = analytics.filter_options()
        return {kind: available.get(kind, []) for kind in kinds}

    return options


def _scouting_classification(
    analytics: LolChampionUsageAnalytics, eligible_games: int, *, historical: bool = False
) -> EvidenceClassification:
    if eligible_games <= 0:
        return "insufficient_evidence"
    if historical:
        return "historical_association"
    return "verified_derived_calculation"


def _scouting_limitations(analytics: LolChampionUsageAnalytics, *extra: str) -> tuple[str, ...]:
    source = (
        "Synthetic, independently authored records only; says nothing about real teams or GRID data."
        if analytics.synthetic
        else "Owner-attested GRID metadata only; no event feeds or reconstructed draft actions are read."
    )
    return (
        source,
        *extra,
        "Evidence records are held in memory and expire on restart or when the bounded store is full.",
    )


def _scouting_dataset(analytics: LolChampionUsageAnalytics) -> DatasetIdentity:
    return DatasetIdentity(
        dataset_id=analytics.dataset_id,
        dataset_version=analytics.dataset_version,
        dataset_digest=analytics.dataset_digest,
        synthetic=analytics.synthetic,
    )


_SCOUTING_ELIGIBILITY = (
    *(USAGE_EXCLUSION_DESCRIPTIONS[reason] + " Such games are excluded." for reason in USAGE_EXCLUSION_DESCRIPTIONS),
    "Identical repeated roster rows are collapsed and counted once.",
)


def lol_player_champion_pool(analytics: LolChampionUsageAnalytics) -> MetricImplementation:
    def execute(request: MetricRequest) -> MetricOutput:
        sort: SortOrder = getattr(request.parameters, "sort", None) or "count_desc"
        run = analytics.player_champion_pool(
            team=request.filters.get("team"),
            player=request.filters.get("player"),
            comparison_player=request.filters.get("comparison_player"),
            patch=request.filters.get("patch"),
            sort=sort,
        )
        return MetricOutput(
            result=run.result,
            classification=_scouting_classification(analytics, run.result.sample.eligible_game_count),
            source_references=run.source_references,
            source_references_truncated=run.source_references_truncated,
        )

    return MetricImplementation(
        metric_id="lol.player.champion-pool.v1",
        version=1,
        calculation_version="lol.player.champion-pool/1.0.0",
        calculation_definition=(
            "For each player and champion, count distinct eligible games with a validated roster assignment. "
            "Usage frequency divides that count by the player's eligible games in scope. Champion diversity is "
            "the number of distinct champions observed for the player."
        ),
        unit_of_analysis="One player-champion assignment in an eligible completed game.",
        eligibility_policy=_SCOUTING_ELIGIBILITY,
        limitations=_scouting_limitations(
            analytics,
            "Counts describe observed assignments, not player roles, proficiency, or coach preferences.",
            "Player comparison uses shared and exclusive observed champions; it is not a recommendation.",
        ),
        dataset=_scouting_dataset(analytics),
        filter_options=_scouting_filter_options(analytics, ("team", "patch", "player", "comparison_player")),
        execute=execute,
    )


def lol_team_compositions(analytics: LolChampionUsageAnalytics) -> MetricImplementation:
    def execute(request: MetricRequest) -> MetricOutput:
        sort: SortOrder = getattr(request.parameters, "sort", None) or "count_desc"
        run = analytics.team_compositions(
            team=request.filters.get("team"),
            opponent=request.filters.get("opponent"),
            patch=request.filters.get("patch"),
            sort=sort,
        )
        return MetricOutput(
            result=run.result,
            classification=_scouting_classification(analytics, run.result.sample.eligible_game_count, historical=True),
            source_references=run.source_references,
            source_references_truncated=run.source_references_truncated,
        )

    return MetricImplementation(
        metric_id="lol.team.compositions.v1",
        version=1,
        calculation_version="lol.team.compositions/1.0.0",
        calculation_definition=(
            "Group each eligible team game by its five validated champion assignments, then count distinct "
            "games per composition and per champion pair. Wins and losses are historical outcomes for the same "
            "team; win rate is wins divided by games in that row."
        ),
        unit_of_analysis="One team's five-champion composition in an eligible completed game.",
        eligibility_policy=_SCOUTING_ELIGIBILITY,
        limitations=_scouting_limitations(
            analytics,
            "Composition frequency and outcomes are historical associations, not causal synergy.",
            "No future performance, role assignment, or recommendation is inferred.",
        ),
        dataset=_scouting_dataset(analytics),
        filter_options=_scouting_filter_options(analytics, ("team", "opponent", "patch")),
        execute=execute,
    )


def lol_opponent_performance(analytics: LolChampionUsageAnalytics) -> MetricImplementation:
    def execute(request: MetricRequest) -> MetricOutput:
        sort: SortOrder = getattr(request.parameters, "sort", None) or "count_desc"
        run = analytics.opponent_performance(
            team=request.filters.get("team"),
            opponent=request.filters.get("opponent"),
            patch=request.filters.get("patch"),
            sort=sort,
        )
        return MetricOutput(
            result=run.result,
            classification=_scouting_classification(analytics, run.result.sample.eligible_game_count, historical=True),
            source_references=run.source_references,
            source_references_truncated=run.source_references_truncated,
        )

    return MetricImplementation(
        metric_id="lol.opponent.performance.v1",
        version=1,
        calculation_version="lol.opponent.performance/1.0.0",
        calculation_definition=(
            "For the selected team, count eligible games, wins, and losses against each opponent. Win rate is "
            "wins divided by that row's game count. Patch rows repeat the calculation per patch; recent games "
            "and cumulative trends are ordered by played date and game identifier."
        ),
        unit_of_analysis="One eligible completed game for the selected team.",
        eligibility_policy=_SCOUTING_ELIGIBILITY,
        limitations=_scouting_limitations(
            analytics,
            "Historical performance does not predict future results.",
            "A team filter is required; an empty opponent filter includes every opponent in scope.",
        ),
        dataset=_scouting_dataset(analytics),
        filter_options=_scouting_filter_options(analytics, ("team", "opponent", "patch")),
        execute=execute,
    )


def lol_side_performance(analytics: LolChampionUsageAnalytics) -> MetricImplementation:
    def execute(request: MetricRequest) -> MetricOutput:
        sort: SortOrder = getattr(request.parameters, "sort", None) or "count_desc"
        run = analytics.side_performance(
            team=request.filters.get("team"),
            opponent=request.filters.get("opponent"),
            patch=request.filters.get("patch"),
            sort=sort,
        )
        return MetricOutput(
            result=run.result,
            classification=_scouting_classification(analytics, run.result.sample.eligible_game_count, historical=True),
            source_references=run.source_references,
            source_references_truncated=run.source_references_truncated,
        )

    return MetricImplementation(
        metric_id="lol.side.performance.v1",
        version=1,
        calculation_version="lol.side.performance/1.0.0",
        calculation_definition=(
            "For each team and side, count eligible games, wins, and losses. Win rate is wins divided by that "
            "side's game count. Games without a resolvable blue/red assignment for the selected team are "
            "reported as an unresolved side row and included in the unassigned count."
        ),
        unit_of_analysis="One team-side assignment in an eligible completed game.",
        eligibility_policy=_SCOUTING_ELIGIBILITY,
        limitations=_scouting_limitations(
            analytics,
            "Side outcomes are historical associations, not evidence that side caused the result.",
            "Unresolved side assignments remain visible and are not silently assigned to blue or red.",
        ),
        dataset=_scouting_dataset(analytics),
        filter_options=_scouting_filter_options(analytics, ("team", "opponent", "patch")),
        execute=execute,
    )


def lol_patch_intelligence(analytics: LolChampionUsageAnalytics) -> MetricImplementation:
    def execute(request: MetricRequest) -> MetricOutput:
        sort: SortOrder = getattr(request.parameters, "sort", None) or "count_desc"
        run = analytics.patch_intelligence(
            team=request.filters.get("team"),
            patch=request.filters.get("patch"),
            comparison_patch=request.filters.get("comparison_patch"),
            sort=sort,
        )
        return MetricOutput(
            result=run.result,
            classification=_scouting_classification(analytics, run.result.sample.eligible_game_count, historical=True),
            source_references=run.source_references,
            source_references_truncated=run.source_references_truncated,
        )

    return MetricImplementation(
        metric_id="lol.patch.intelligence.v1",
        version=1,
        calculation_version="lol.patch.intelligence/1.0.0",
        calculation_definition=(
            "Compare two selected patches using the same eligible-game policy: champion usage counts, distinct "
            "team champion pools, five-champion composition frequencies, and historical win/loss counts. Deltas "
            "are current minus comparison; a percentage change is omitted when the comparison denominator is zero."
        ),
        unit_of_analysis="One team's observed usage, composition, or outcome in a selected patch.",
        eligibility_policy=_SCOUTING_ELIGIBILITY,
        limitations=_scouting_limitations(
            analytics,
            "Patch changes describe observed history, not balance causation or future performance.",
            "A comparison patch is required for a two-sided comparison; missing patches produce empty sections.",
        ),
        dataset=_scouting_dataset(analytics),
        filter_options=_scouting_filter_options(analytics, ("team", "patch", "comparison_patch")),
        execute=execute,
    )


def lol_champion_pool_overlap(analytics: LolChampionUsageAnalytics) -> MetricImplementation:
    def execute(request: MetricRequest) -> MetricOutput:
        sort: SortOrder = getattr(request.parameters, "sort", None) or "label_asc"
        run = analytics.champion_pool_overlap(
            team=request.filters.get("team"),
            comparison_team=request.filters.get("comparison_team"),
            player=request.filters.get("player"),
            comparison_player=request.filters.get("comparison_player"),
            patch=request.filters.get("patch"),
            sort=sort,
        )
        return MetricOutput(
            result=run.result,
            classification=_scouting_classification(analytics, run.result.sample.eligible_game_count),
            source_references=run.source_references,
            source_references_truncated=run.source_references_truncated,
        )

    return MetricImplementation(
        metric_id="lol.champion-pool.overlap.v1",
        version=1,
        calculation_version="lol.champion-pool.overlap/1.0.0",
        calculation_definition=(
            "Compare observed champion sets for two teams or two players. Shared champions appear in both sets; "
            "exclusive champions appear in only one. The overlap coefficient is shared champions divided by the "
            "smaller observed pool size."
        ),
        unit_of_analysis="One observed champion in a team or player pool.",
        eligibility_policy=_SCOUTING_ELIGIBILITY,
        limitations=_scouting_limitations(
            analytics,
            "Only observed historical assignments are used; coach-authored preferences are not read or inferred.",
            "Overlap is a descriptive set calculation, not a prediction or recommendation.",
        ),
        dataset=_scouting_dataset(analytics),
        filter_options=_scouting_filter_options(
            analytics, ("team", "comparison_team", "player", "comparison_player", "patch")
        ),
        execute=execute,
    )


def _valorant_filter_options(
    analytics: ValorantAnalytics, kinds: tuple[str, ...]
) -> Callable[[], dict[str, list[FilterOption]]]:
    def options() -> dict[str, list[FilterOption]]:
        available = analytics.filter_options()
        return {kind: available.get(kind, []) for kind in kinds}

    return options


def _valorant_dataset(analytics: ValorantAnalytics) -> DatasetIdentity:
    return DatasetIdentity(
        dataset_id=analytics.dataset_id,
        dataset_version=analytics.dataset_version,
        dataset_digest=analytics.dataset_digest,
        synthetic=analytics.synthetic,
    )


def _valorant_limitations(analytics: ValorantAnalytics, *extra: str) -> tuple[str, ...]:
    return (
        (
            "Independently authored synthetic VALORANT fixtures only; no real GRID records or game assets."
            if analytics.synthetic
            else "Validated VALORANT data only."
        ),
        *extra,
        "Evidence records are held in memory and expire on restart or when the bounded store is full.",
    )


def val_map_performance(analytics: ValorantAnalytics) -> MetricImplementation:
    def execute(request: MetricRequest) -> MetricOutput:
        run = analytics.map_performance(
            team=request.filters.get("team"),
            opponent=request.filters.get("opponent"),
            map_id=request.filters.get("map"),
            side=request.filters.get("side"),
        )
        return MetricOutput(
            result=run.result,
            classification="historical_association",
            source_references=run.source_references,
            source_references_truncated=run.source_references_truncated,
        )

    return MetricImplementation(
        metric_id="val.map.outcome-counts.v1",
        version=1,
        calculation_version="val.map.outcome-counts/2.0.0",
        calculation_definition=(
            "Count eligible completed synthetic maps for each map, team, and starting side. Wins are maps "
            "won by that team; win rate is wins divided by that row's game count."
        ),
        unit_of_analysis="One team's eligible completed map with a recorded starting side.",
        eligibility_policy=(
            "Only completed, session-valid, non-superseded synthetic maps are counted.",
            "Restart-superseded maps are excluded to avoid double counting.",
            "Starting side is labeled separately from round-side assignments.",
        ),
        limitations=_valorant_limitations(
            analytics,
            "Map outcomes are historical associations, not causal map-strength claims.",
            "Only independently authored synthetic map and match records are used.",
        ),
        dataset=_valorant_dataset(analytics),
        filter_options=_valorant_filter_options(analytics, ("team", "opponent", "map", "side")),
        execute=execute,
    )


def val_agent_composition(analytics: ValorantAnalytics) -> MetricImplementation:
    def execute(request: MetricRequest) -> MetricOutput:
        run = analytics.agent_composition(
            team=request.filters.get("team"),
            opponent=request.filters.get("opponent"),
            map_id=request.filters.get("map"),
            player=request.filters.get("player"),
            agent=request.filters.get("agent"),
        )
        return MetricOutput(
            result=run.result,
            classification="verified_derived_calculation",
            source_references=run.source_references,
            source_references_truncated=run.source_references_truncated,
        )

    return MetricImplementation(
        metric_id="val.agent.composition.v1",
        version=1,
        calculation_version="val.agent.composition/1.0.0",
        calculation_definition=(
            "Count distinct eligible maps with each observed agent assignment per team. Usage frequency is "
            "the agent's map count divided by the team's eligible maps. Compositions group the five observed "
            "agent assignments per team and map."
        ),
        unit_of_analysis="One player-agent assignment in an eligible completed synthetic map.",
        eligibility_policy=(
            "Only completed, session-valid, non-superseded maps with complete five-player rosters are counted.",
            "Incomplete rosters are excluded and reported.",
        ),
        limitations=_valorant_limitations(
            analytics,
            "Observed agent use is not proficiency, role assignment, or a recommendation.",
            "Composition outcomes are historical associations, not causal synergy.",
        ),
        dataset=_valorant_dataset(analytics),
        filter_options=_valorant_filter_options(analytics, ("team", "opponent", "map", "player", "agent")),
        execute=execute,
    )


def val_round_side_performance(analytics: ValorantAnalytics) -> MetricImplementation:
    def execute(request: MetricRequest) -> MetricOutput:
        run = analytics.round_side_performance(
            team=request.filters.get("team"),
            opponent=request.filters.get("opponent"),
            map_id=request.filters.get("map"),
            side=request.filters.get("side"),
            round_phase=request.filters.get("round_phase"),
        )
        return MetricOutput(
            result=run.result,
            classification="historical_association",
            source_references=run.source_references,
            source_references_truncated=run.source_references_truncated,
        )

    return MetricImplementation(
        metric_id="val.round.side-performance.v1",
        version=1,
        calculation_version="val.round.side-performance/1.0.0",
        calculation_definition=(
            "Count rounds by the recorded team side in each round. Round win rate is rounds won divided by "
            "rounds played for that side; sides switch between halves."
        ),
        unit_of_analysis="One team-side assignment in a completed synthetic round.",
        eligibility_policy=(
            "Only rounds from completed, session-valid, non-superseded maps with recorded sides are counted.",
            "Missing side assignments are not guessed.",
        ),
        limitations=_valorant_limitations(
            analytics,
            "Side outcomes are historical associations, not evidence that side caused the result.",
        ),
        dataset=_valorant_dataset(analytics),
        filter_options=_valorant_filter_options(analytics, ("team", "opponent", "map", "side", "round_phase")),
        execute=execute,
    )


def val_opponent_performance(analytics: ValorantAnalytics) -> MetricImplementation:
    def execute(request: MetricRequest) -> MetricOutput:
        run = analytics.opponent_performance(
            team=request.filters.get("team"),
            opponent=request.filters.get("opponent"),
            map_id=request.filters.get("map"),
        )
        return MetricOutput(
            result=run.result,
            classification="historical_association",
            source_references=run.source_references,
            source_references_truncated=run.source_references_truncated,
        )

    return MetricImplementation(
        metric_id="val.opponent.performance.v1",
        version=1,
        calculation_version="val.opponent.performance/1.0.0",
        calculation_definition=(
            "For the selected team, count eligible maps against each opponent by map. Win rate is map wins "
            "divided by the row's game count."
        ),
        unit_of_analysis="One eligible completed map for the selected team.",
        eligibility_policy=(
            "Only completed, session-valid, non-superseded synthetic maps are counted.",
            "A team filter is required to assign the opponent perspective.",
        ),
        limitations=_valorant_limitations(
            analytics,
            "Historical opponent results do not predict future outcomes.",
        ),
        dataset=_valorant_dataset(analytics),
        filter_options=_valorant_filter_options(analytics, ("team", "opponent", "map")),
        execute=execute,
    )


def val_round_outcomes(analytics: ValorantAnalytics) -> MetricImplementation:
    def execute(request: MetricRequest) -> MetricOutput:
        run = analytics.round_outcomes(
            team=request.filters.get("team"),
            opponent=request.filters.get("opponent"),
            map_id=request.filters.get("map"),
            side=request.filters.get("side"),
            round_phase=request.filters.get("round_phase"),
        )
        return MetricOutput(
            result=run.result,
            classification="historical_association",
            source_references=run.source_references,
            source_references_truncated=run.source_references_truncated,
        )

    return MetricImplementation(
        metric_id="val.round.outcomes.v1",
        version=1,
        calculation_version="val.round.outcomes/1.0.0",
        calculation_definition=(
            "List synthetic rounds in chronological order with winner, recorded side, phase, and synthetic "
            "economy values. When a team is selected, cumulative round wins and losses follow the same order."
        ),
        unit_of_analysis="One completed synthetic round.",
        eligibility_policy=(
            "Only rounds from completed, session-valid, non-superseded maps are included.",
            "Round order is deterministic by date, game identifier, and round number.",
        ),
        limitations=_valorant_limitations(
            analytics,
            "Round history and cumulative trends do not predict future rounds.",
            "Economy values are synthetic fixture inputs, not observed purchases or player behavior.",
        ),
        dataset=_valorant_dataset(analytics),
        filter_options=_valorant_filter_options(analytics, ("team", "opponent", "map", "side", "round_phase")),
        execute=execute,
    )


def val_first_eliminations(analytics: ValorantAnalytics) -> MetricImplementation:
    def execute(request: MetricRequest) -> MetricOutput:
        run = analytics.first_eliminations(
            team=request.filters.get("team"),
            opponent=request.filters.get("opponent"),
            map_id=request.filters.get("map"),
            player=request.filters.get("player"),
            agent=request.filters.get("agent"),
            side=request.filters.get("side"),
            round_phase=request.filters.get("round_phase"),
        )
        return MetricOutput(
            result=run.result,
            classification="historical_association",
            source_references=run.source_references,
            source_references_truncated=run.source_references_truncated,
        )

    return MetricImplementation(
        metric_id="val.first-elimination.v1",
        version=1,
        calculation_version="val.first-elimination/1.0.0",
        calculation_definition=(
            "Within each synthetic round, select the elimination with the lowest recorded event order. "
            "Counts are grouped by player, agent, and side; the share denominator is rounds with at least "
            "one recorded elimination. Rounds without eliminations are reported separately, not treated as zero."
        ),
        unit_of_analysis="The first recorded elimination in a synthetic round.",
        eligibility_policy=(
            "Only completed, session-valid, non-superseded maps with recorded elimination events are used.",
            "Rounds without elimination records are excluded from the first-elimination denominator.",
        ),
        limitations=_valorant_limitations(
            analytics,
            "First eliminations describe observed event order, not continuous movement or future effectiveness.",
        ),
        dataset=_valorant_dataset(analytics),
        filter_options=_valorant_filter_options(
            analytics, ("team", "opponent", "map", "player", "agent", "side", "round_phase")
        ),
        execute=execute,
    )


def val_economy(analytics: ValorantAnalytics) -> MetricImplementation:
    def execute(request: MetricRequest) -> MetricOutput:
        run = analytics.economy(
            team=request.filters.get("team"),
            opponent=request.filters.get("opponent"),
            map_id=request.filters.get("map"),
            side=request.filters.get("side"),
            round_phase=request.filters.get("round_phase"),
        )
        return MetricOutput(
            result=run.result,
            classification="historical_association",
            source_references=run.source_references,
            source_references_truncated=run.source_references_truncated,
        )

    return MetricImplementation(
        metric_id="val.economy.v1",
        version=1,
        calculation_version="val.economy/1.0.0",
        calculation_definition=(
            "Average the synthetic credit values supplied for each team, side, and round phase; round wins "
            "and losses use the same round scope."
        ),
        unit_of_analysis="One team's synthetic credit value in a completed round.",
        eligibility_policy=(
            "Only the independently authored synthetic economy values are used; missing values are not imputed.",
            "Real economy and purchasing behavior remain unavailable.",
        ),
        limitations=_valorant_limitations(
            analytics,
            "Economy values are synthetic inputs, not purchasing or loadout inference.",
            "No real-data economy claim is made.",
        ),
        dataset=_valorant_dataset(analytics),
        filter_options=_valorant_filter_options(analytics, ("team", "opponent", "map", "side", "round_phase")),
        execute=execute,
    )


def val_ability_casts(analytics: ValorantAnalytics) -> MetricImplementation:
    def execute(request: MetricRequest) -> MetricOutput:
        run = analytics.ability_casts(
            map_id=request.filters.get("map"),
            team=request.filters.get("team"),
            player=request.filters.get("player"),
            agent=request.filters.get("agent"),
            ability=request.filters.get("ability"),
            side=request.filters.get("side"),
            round_number=request.filters.get("round"),
            comparison_team=request.filters.get("comparison_team"),
            comparison_player=request.filters.get("comparison_player"),
            comparison_agent=request.filters.get("comparison_agent"),
            comparison_ability=request.filters.get("comparison_ability"),
        )
        return MetricOutput(
            result=run.result,
            classification="verified_derived_calculation",
            source_references=run.source_references,
            source_references_truncated=run.source_references_truncated,
        )

    return MetricImplementation(
        metric_id="val.ability-casts.v1",
        version=1,
        calculation_version="val.ability-casts/1.0.0",
        calculation_definition=(
            "Filter synthetic ability-cast snapshots by map, team, player, agent, ability, side, round, and "
            "comparison group. Only validated, in-grid snapshots are plotted. Density cells count recorded "
            "cast-location snapshots in a 10 by 10 grid over the selected map."
        ),
        unit_of_analysis="One validated in-grid synthetic ability-cast location snapshot.",
        eligibility_policy=(
            "Only validated in-grid synthetic cast snapshots are plotted.",
            "Low-quality and out-of-grid snapshots are excluded with reasons.",
            "The map geometry and events are independently authored synthetic fixtures.",
        ),
        limitations=_valorant_limitations(
            analytics,
            "Markers show recorded cast locations at use, not landing points, projectile endpoints, or effect areas.",
            "No trajectories, continuous movement, or effect geometry are inferred.",
        ),
        dataset=_valorant_dataset(analytics),
        filter_options=_valorant_filter_options(
            analytics,
            (
                "map",
                "team",
                "player",
                "agent",
                "ability",
                "side",
                "round",
                "comparison_team",
                "comparison_player",
                "comparison_agent",
                "comparison_ability",
            ),
        ),
        execute=execute,
    )


def val_operator_events(analytics: ValorantAnalytics) -> MetricImplementation:
    def execute(request: MetricRequest) -> MetricOutput:
        run = analytics.operator_events(
            map_id=request.filters.get("map"),
            team=request.filters.get("team"),
            player=request.filters.get("player"),
            agent=request.filters.get("agent"),
            side=request.filters.get("side"),
            round_phase=request.filters.get("round_phase"),
        )
        return MetricOutput(
            result=run.result,
            classification="verified_derived_calculation",
            source_references=run.source_references,
            source_references_truncated=run.source_references_truncated,
        )

    return MetricImplementation(
        metric_id="val.operator-events.v1",
        version=1,
        calculation_version="val.operator-events/1.0.0",
        calculation_definition=(
            "Filter the synthetic operator-related event records by map, team, player, agent, side, and round "
            "phase. Events with coordinates are plotted; events without coordinates remain in the event table."
        ),
        unit_of_analysis="One recorded synthetic operator-related event.",
        eligibility_policy=(
            "Only explicitly classified synthetic operator event types are included.",
            "Coordinates are optional and missing coordinates are reported, not interpolated.",
        ),
        limitations=_valorant_limitations(
            analytics,
            "Operator events are synthetic classifications, not weapon purchases, sightlines, or continuous movement.",
            "No future effectiveness or causal claim is inferred.",
        ),
        dataset=_valorant_dataset(analytics),
        filter_options=_valorant_filter_options(analytics, ("map", "team", "player", "agent", "side", "round_phase")),
        execute=execute,
    )


def bind_implementations(
    registry: Registry,
    implementations: list[MetricImplementation],
    *,
    data_mode: DataMode = "synthetic",
) -> dict[str, MetricImplementation]:
    """Check each implementation against its registry definition and the game's dataset descriptor.

    Implementations of metrics the registry does not mark available in the active mode are not bound,
    so they can never execute; every available metric must have an implementation. A metadata-mode
    binding must use the validated non-synthetic metadata dataset and may not bind draft metrics.
    """
    bound: dict[str, MetricImplementation] = {}
    for implementation in implementations:
        metric = registry.metrics.get(implementation.metric_id)
        if metric is None or metric.version != implementation.version:
            raise MetricBindingError("metric_implementation_not_registered")
        if not _available_for_mode(metric, data_mode):
            continue
        descriptor = registry.dataset(metric.game, data_mode)
        if (descriptor.dataset_id, descriptor.dataset_version) != (
            implementation.dataset.dataset_id,
            implementation.dataset.dataset_version,
        ):
            raise MetricBindingError("metric_dataset_does_not_match_registry")
        if data_mode == "synthetic" and not implementation.dataset.synthetic:
            raise MetricBindingError("non_synthetic_dataset_rejected")
        if data_mode == "grid_metadata":
            if implementation.dataset.synthetic:
                raise MetricBindingError("synthetic_dataset_rejected_in_metadata_mode")
            if implementation.metric_id not in METADATA_METRICS:
                raise MetricBindingError("metric_not_authorized_for_metadata_mode")
        if not set(implementation.filter_options()) <= set(metric.filter_kinds):
            raise MetricBindingError("filter_options_for_unsupported_kind")
        bound[implementation.metric_id] = implementation
    for metric in registry.metrics.values():
        if _available_for_mode(metric, data_mode) and metric.metric_id not in bound:
            raise MetricBindingError("available_metric_without_implementation")
    identities: dict[str, set[tuple[bool, str, str]]] = {}
    for implementation in bound.values():
        game = registry.metrics[implementation.metric_id].game
        identities.setdefault(game, set()).add(
            (
                implementation.dataset.synthetic,
                implementation.dataset.dataset_id,
                implementation.dataset.dataset_version,
            )
        )
    for values in identities.values():
        if len({value[0] for value in values}) > 1:
            raise MetricBindingError("mixed_data_modes")
        if len({(value[1], value[2]) for value in values}) > 1:
            raise MetricBindingError("mixed_dataset_identities")
    if data_mode == "grid_metadata" and set(bound) != set(METADATA_METRICS):
        raise MetricBindingError("metadata_mode_metric_set_mismatch")
    return bound
