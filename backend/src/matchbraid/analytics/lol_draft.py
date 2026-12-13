"""League of Legends draft analytics: normalized contract, eligibility policy, and observed counts.

Normalized contract (minimal, not a universal esports schema): teams, champions, games, and draft
actions. Any source adapter (the synthetic fixture today; an authorized GRID adapter later, once
the real-data validation gate passes) must produce these records. This module never reads files.

Metric `lol.draft.observed-counts.v1`
- Unit of analysis: one draft action (pick or ban) performed by a participating team in an
  eligible game. Picks and bans are counted and reported separately.
- Game scope: games matching the patch filter and, when an opponent is selected, games that team
  played. Counted actions are that team's own picks and bans (all teams when no opponent is set).
- Dataset integrity: game, team, and champion catalog identifiers are unique, a game names two
  distinct participants, and every action type is pick or ban; violations reject the whole load.
- Eligibility: a game counts only when its session is valid, it finished, both participants are
  catalogued, its action records have no conflicting duplicates, every action names a catalogued
  champion and a participating team, no champion appears twice, and each team has exactly five
  picks and at most five bans. Each excluded game gets one reason, checked in that order.
- Identical repeated action records (same action identifier and content) are collapsed and
  reported; they are never counted twice.
- No rates, win probabilities, proficiency scores, or recommendations are produced. Coverage is
  reported as an explicit numerator/denominator of eligible games in scope.
"""

from __future__ import annotations

import hashlib
import json
from collections import Counter, defaultdict
from dataclasses import asdict, dataclass
from enum import StrEnum
from typing import Literal

from pydantic import BaseModel

from matchbraid.analytics.store import AnalyticsStore, RegisteredQuery, TableDefinition

PICKS_PER_TEAM = 5
MAX_BANS_PER_TEAM = 5
MAX_SOURCE_REFERENCES = 50

ActionType = Literal["pick", "ban"]
SortOrder = Literal["count_desc", "count_asc", "label_asc"]


@dataclass(frozen=True)
class Team:
    team_id: str
    name: str


@dataclass(frozen=True)
class Champion:
    champion_id: str
    name: str


@dataclass(frozen=True)
class Game:
    game_id: str
    series_id: str
    game_number: int | None
    patch: str
    played_on: str
    session_valid: bool | None
    finished: bool | None
    blue_team_id: str
    red_team_id: str
    source_ref: str
    session_id: str | None = None
    winner_team_id: str | None = None
    participant_team_ids: tuple[str, ...] = ()
    usage_exclusion_reasons: tuple[str, ...] = ()


@dataclass(frozen=True)
class RosterEntry:
    game_id: str
    team_id: str
    player_id: str
    champion_id: str
    source_ref: str
    game_number: int | None = None


@dataclass(frozen=True)
class DraftAction:
    action_id: str
    game_id: str
    sequence: int
    team_id: str
    action_type: ActionType
    champion_id: str
    source_ref: str


@dataclass(frozen=True)
class DraftDataset:
    dataset_id: str
    dataset_version: str
    synthetic: bool
    teams: tuple[Team, ...]
    champions: tuple[Champion, ...]
    games: tuple[Game, ...]
    actions: tuple[DraftAction, ...]
    roster_entries: tuple[RosterEntry, ...] = ()


class ExclusionReason(StrEnum):
    SESSION_INVALID = "session_invalid"
    GAME_NOT_FINISHED = "game_not_finished"
    TEAM_REFERENCE_UNKNOWN = "team_reference_unknown"
    CONFLICTING_DUPLICATE_ACTION = "conflicting_duplicate_action"
    CHAMPION_REFERENCE_UNKNOWN = "champion_reference_unknown"
    ACTION_TEAM_NOT_IN_GAME = "action_team_not_in_game"
    CHAMPION_REPEATED_IN_DRAFT = "champion_repeated_in_draft"
    DRAFT_INCOMPLETE = "draft_incomplete"
    DRAFT_COUNT_EXCEEDED = "draft_count_exceeded"


EXCLUSION_DESCRIPTIONS: dict[ExclusionReason, str] = {
    ExclusionReason.SESSION_INVALID: "The game session is marked invalid.",
    ExclusionReason.GAME_NOT_FINISHED: "The game did not finish.",
    ExclusionReason.TEAM_REFERENCE_UNKNOWN: "A participating team is missing from the team catalog.",
    ExclusionReason.CONFLICTING_DUPLICATE_ACTION: "Two records share an action identifier but disagree.",
    ExclusionReason.CHAMPION_REFERENCE_UNKNOWN: "A draft action names a champion missing from the catalog.",
    ExclusionReason.ACTION_TEAM_NOT_IN_GAME: "A draft action is attributed to a team that did not play the game.",
    ExclusionReason.CHAMPION_REPEATED_IN_DRAFT: "The same champion appears more than once in the draft.",
    ExclusionReason.DRAFT_INCOMPLETE: "A team has fewer than five picks.",
    ExclusionReason.DRAFT_COUNT_EXCEEDED: "A team has more than five picks or more than five bans.",
}
_REASON_ORDER = {reason: index for index, reason in enumerate(ExclusionReason)}


@dataclass(frozen=True)
class GameAssessment:
    game_id: str
    reason: ExclusionReason | None
    duplicate_records_ignored: int
    actions: tuple[DraftAction, ...]  # deduplicated; counted only when `reason` is None


def assess_game(game: Game, raw_actions: list[DraftAction], teams: set[str], champions: set[str]) -> GameAssessment:
    """Apply the eligibility policy to one game. Pure and deterministic."""

    def excluded(reason: ExclusionReason, ignored: int = 0) -> GameAssessment:
        return GameAssessment(game.game_id, reason, ignored, ())

    if not game.session_valid:
        return excluded(ExclusionReason.SESSION_INVALID)
    if not game.finished:
        return excluded(ExclusionReason.GAME_NOT_FINISHED)
    if game.blue_team_id not in teams or game.red_team_id not in teams:
        return excluded(ExclusionReason.TEAM_REFERENCE_UNKNOWN)

    by_id: dict[str, list[DraftAction]] = defaultdict(list)
    for action in raw_actions:
        by_id[action.action_id].append(action)
    unique: list[DraftAction] = []
    ignored = 0
    for records in by_id.values():
        if any(record != records[0] for record in records[1:]):
            return excluded(ExclusionReason.CONFLICTING_DUPLICATE_ACTION)
        unique.append(records[0])
        ignored += len(records) - 1
    unique.sort(key=lambda action: (action.sequence, action.action_id))

    participants = {game.blue_team_id, game.red_team_id}
    if any(action.champion_id not in champions for action in unique):
        return excluded(ExclusionReason.CHAMPION_REFERENCE_UNKNOWN, ignored)
    if any(action.team_id not in participants for action in unique):
        return excluded(ExclusionReason.ACTION_TEAM_NOT_IN_GAME, ignored)
    if len({action.champion_id for action in unique}) != len(unique):
        return excluded(ExclusionReason.CHAMPION_REPEATED_IN_DRAFT, ignored)
    counts = Counter((action.team_id, action.action_type) for action in unique)
    picks = [counts[(team, "pick")] for team in sorted(participants)]
    bans = [counts[(team, "ban")] for team in sorted(participants)]
    if any(count > PICKS_PER_TEAM for count in picks) or any(count > MAX_BANS_PER_TEAM for count in bans):
        return excluded(ExclusionReason.DRAFT_COUNT_EXCEEDED, ignored)
    if any(count < PICKS_PER_TEAM for count in picks):
        return excluded(ExclusionReason.DRAFT_INCOMPLETE, ignored)
    return GameAssessment(game.game_id, None, ignored, tuple(unique))


class DatasetIntegrityError(ValueError):
    """The normalized dataset violates a structural invariant; it is not loaded at all."""


def assess_dataset(dataset: DraftDataset) -> list[GameAssessment]:
    game_ids = [game.game_id for game in dataset.games]
    if len(set(game_ids)) != len(game_ids):
        raise DatasetIntegrityError("duplicate_game_identifier")
    known_games = set(game_ids)
    if any(action.game_id not in known_games for action in dataset.actions):
        raise DatasetIntegrityError("action_without_game")
    team_ids = [team.team_id for team in dataset.teams]
    if len(set(team_ids)) != len(team_ids):
        raise DatasetIntegrityError("duplicate_team_identifier")
    champion_ids = [champion.champion_id for champion in dataset.champions]
    if len(set(champion_ids)) != len(champion_ids):
        raise DatasetIntegrityError("duplicate_champion_identifier")
    if any(game.blue_team_id == game.red_team_id for game in dataset.games):
        raise DatasetIntegrityError("identical_game_participants")
    if any(action.action_type not in ("pick", "ban") for action in dataset.actions):
        raise DatasetIntegrityError("invalid_action_type")
    teams = set(team_ids)
    champions = set(champion_ids)
    grouped: dict[str, list[DraftAction]] = defaultdict(list)
    for action in dataset.actions:
        grouped[action.game_id].append(action)
    return [assess_game(game, grouped[game.game_id], teams, champions) for game in dataset.games]


def dataset_digest(dataset: DraftDataset) -> str:
    content = json.dumps(asdict(dataset), sort_keys=True, separators=(",", ":"))
    return "sha256:" + hashlib.sha256(content.encode("utf-8")).hexdigest()


# --- Result contract ---------------------------------------------------------------------------


class ChampionCount(BaseModel):
    champion_id: str
    champion_name: str
    pick_count: int
    ban_count: int


class ExclusionCount(BaseModel):
    code: ExclusionReason
    game_count: int
    description: str


class SampleSummary(BaseModel):
    in_scope_game_count: int
    eligible_game_count: int
    excluded_game_count: int
    coverage_numerator: int
    coverage_denominator: int
    counted_pick_actions: int
    counted_ban_actions: int
    duplicate_records_ignored: int
    eligible_series_count: int
    eligible_patches: list[str]
    first_played_on: str | None
    last_played_on: str | None
    exclusion_reasons: list[ExclusionCount]


class SourceReference(BaseModel):
    ref: str
    status: Literal["eligible", "excluded"]
    exclusion_reason: ExclusionReason | UsageExclusionReason | None


class DraftCountsResult(BaseModel):
    kind: Literal["lol.draft.observed-counts"]
    series: list[ActionType]
    sort: SortOrder
    rows: list[ChampionCount]
    sample: SampleSummary


@dataclass(frozen=True)
class DraftCountsRun:
    result: DraftCountsResult
    source_references: list[SourceReference]
    source_references_truncated: bool


class UsageExclusionReason(StrEnum):
    SESSION_INVALID = "session_invalid"
    GAME_NOT_FINISHED = "game_not_finished"
    WINNER_UNRESOLVED = "winner_unresolved"
    PARTICIPANTS_INVALID = "participants_invalid"
    METADATA_INCOMPLETE = "metadata_incomplete"
    ROSTER_INCOMPLETE = "roster_incomplete"
    ROSTER_INTEGRITY = "roster_integrity"
    METADATA_GAME_IDENTITY_UNRESOLVED = "metadata_game_identity_unresolved"
    METADATA_SESSION_INVALID = "metadata_session_invalid"
    METADATA_GAME_NOT_FINISHED = "metadata_game_not_finished"
    METADATA_WINNER_UNRESOLVED = "metadata_winner_unresolved"
    METADATA_ROSTER_INCOMPLETE = "metadata_roster_incomplete"
    METADATA_ROSTER_INTEGRITY = "metadata_roster_integrity"
    METADATA_SESSION_IDENTITY_UNRESOLVED = "metadata_session_identity_unresolved"
    METADATA_SESSION_CONSISTENCY_UNRESOLVED = "metadata_session_consistency_unresolved"
    METADATA_SERIES_JOIN_UNRESOLVED = "metadata_series_join_unresolved"
    METADATA_TEAM_IDENTITY_UNRESOLVED = "metadata_team_identity_unresolved"
    METADATA_TEAM_REFERENCE_UNRESOLVED = "metadata_team_reference_unresolved"
    METADATA_ROSTER_JOIN_UNRESOLVED = "metadata_roster_join_unresolved"
    METADATA_ROSTER_SESSION_MISMATCH = "metadata_roster_session_mismatch"
    METADATA_ROSTER_GAME_NUMBER_MISMATCH = "metadata_roster_game_number_mismatch"
    METADATA_ROSTER_TEAM_NOT_IN_GAME = "metadata_roster_team_not_in_game"
    METADATA_ROSTER_PLAYER_IDENTITY_UNRESOLVED = "metadata_roster_player_identity_unresolved"
    METADATA_ROSTER_CHAMPION_UNRESOLVED = "metadata_roster_champion_unresolved"
    METADATA_PARTICIPATION_STATUS_UNRESOLVED = "metadata_participation_status_unresolved"
    METADATA_ROSTER_CONFLICTING_DUPLICATE = "metadata_roster_conflicting_duplicate"
    METADATA_ROSTER_CHAMPION_REPEATED = "metadata_roster_champion_repeated"


class UsageExclusionCount(BaseModel):
    code: UsageExclusionReason
    game_count: int
    description: str


class UsageSampleSummary(BaseModel):
    in_scope_game_count: int
    eligible_game_count: int
    excluded_game_count: int
    coverage_numerator: int
    coverage_denominator: int
    counted_roster_observations: int
    duplicate_records_ignored: int
    eligible_series_count: int
    eligible_patches: list[str]
    first_played_on: str | None
    last_played_on: str | None
    exclusion_reasons: list[UsageExclusionCount]


class UsageSourceReference(BaseModel):
    ref: str
    status: Literal["eligible", "excluded"]
    exclusion_reason: UsageExclusionReason | None


class TeamChampionUsageRow(BaseModel):
    team_id: str
    team_name: str
    champion_id: str
    champion_name: str
    observed_game_count: int


class ChampionUsageResult(BaseModel):
    kind: Literal["lol.metadata.observed-champion-usage"]
    series: list[Literal["observed_game"]]
    sort: SortOrder
    rows: list[TeamChampionUsageRow]
    sample: UsageSampleSummary


class PlayerChampionPoolRow(BaseModel):
    team_id: str
    team_name: str
    player_id: str
    player_name: str
    champion_id: str
    champion_name: str
    observed_game_count: int
    player_game_count: int
    usage_frequency: float


class PlayerPoolSummary(BaseModel):
    team_id: str
    team_name: str
    player_id: str
    player_name: str
    observed_game_count: int
    distinct_champion_count: int


class PlayerChampionPoolResult(BaseModel):
    kind: Literal["lol.player.champion-pool"]
    rows: list[PlayerChampionPoolRow]
    players: list[PlayerPoolSummary]
    shared_champion_ids: list[str]
    shared_champion_count: int
    overlap_coefficient: float | None
    sample: UsageSampleSummary


class CompositionRow(BaseModel):
    composition_id: str
    team_id: str
    team_name: str
    champion_ids: list[str]
    champion_names: list[str]
    observed_game_count: int
    wins: int
    losses: int
    win_rate: float


class CompositionPairRow(BaseModel):
    team_id: str
    team_name: str
    champion_a_id: str
    champion_a_name: str
    champion_b_id: str
    champion_b_name: str
    observed_game_count: int
    wins: int
    losses: int
    win_rate: float


class TeamCompositionsResult(BaseModel):
    kind: Literal["lol.team.compositions"]
    rows: list[CompositionRow]
    pairs: list[CompositionPairRow]
    sample: UsageSampleSummary


class OpponentPerformanceRow(BaseModel):
    opponent_id: str
    opponent_name: str
    game_count: int
    wins: int
    losses: int
    win_rate: float


class PatchPerformanceRow(BaseModel):
    opponent_id: str
    opponent_name: str
    patch: str
    game_count: int
    wins: int
    losses: int
    win_rate: float


class RecentGameRow(BaseModel):
    game_id: str
    played_on: str
    patch: str
    opponent_id: str
    opponent_name: str
    side: Literal["blue", "red", "unknown"]
    result: Literal["win", "loss"]


class TrendRow(BaseModel):
    game_id: str
    played_on: str
    patch: str
    opponent_id: str
    opponent_name: str
    result: Literal["win", "loss"]
    cumulative_wins: int
    cumulative_losses: int
    cumulative_win_rate: float


class OpponentPerformanceResult(BaseModel):
    kind: Literal["lol.opponent.performance"]
    rows: list[OpponentPerformanceRow]
    patch_rows: list[PatchPerformanceRow]
    recent_games: list[RecentGameRow]
    trend_rows: list[TrendRow]
    sample: UsageSampleSummary


class SidePerformanceRow(BaseModel):
    team_id: str
    team_name: str
    side: Literal["blue", "red", "unknown"]
    game_count: int
    wins: int
    losses: int
    win_rate: float | None


class SidePerformanceResult(BaseModel):
    kind: Literal["lol.side.performance"]
    rows: list[SidePerformanceRow]
    unassigned_game_count: int
    sample: UsageSampleSummary


class ChampionPatchChangeRow(BaseModel):
    team_id: str
    team_name: str
    champion_id: str
    champion_name: str
    current_count: int
    comparison_count: int
    delta: int
    usage_change: float | None


class TeamPoolPatchChangeRow(BaseModel):
    team_id: str
    team_name: str
    current_distinct_champions: int
    comparison_distinct_champions: int
    added_champion_ids: list[str]
    added_champion_names: list[str]
    removed_champion_ids: list[str]
    removed_champion_names: list[str]
    current_observed_games: int
    comparison_observed_games: int


class CompositionPatchChangeRow(BaseModel):
    team_id: str
    team_name: str
    champion_ids: list[str]
    champion_names: list[str]
    current_count: int
    comparison_count: int
    delta: int


class PerformancePatchChangeRow(BaseModel):
    team_id: str
    team_name: str
    current_game_count: int
    current_wins: int
    current_losses: int
    current_win_rate: float | None
    comparison_game_count: int
    comparison_wins: int
    comparison_losses: int
    comparison_win_rate: float | None
    win_rate_delta: float | None


class PatchIntelligenceResult(BaseModel):
    kind: Literal["lol.patch.intelligence"]
    current_patch: str | None
    comparison_patch: str | None
    rows: list[ChampionPatchChangeRow]
    team_pool_changes: list[TeamPoolPatchChangeRow]
    composition_changes: list[CompositionPatchChangeRow]
    performance_changes: list[PerformancePatchChangeRow]
    sample: UsageSampleSummary


class ChampionPoolOverlapRow(BaseModel):
    champion_id: str
    champion_name: str
    primary_observed_game_count: int
    comparison_observed_game_count: int
    in_primary: bool
    in_comparison: bool
    shared: bool


class ChampionPoolOverlapResult(BaseModel):
    kind: Literal["lol.champion-pool.overlap"]
    mode: Literal["team", "player"]
    primary_label: str
    comparison_label: str
    rows: list[ChampionPoolOverlapRow]
    primary_champion_count: int
    comparison_champion_count: int
    shared_champion_count: int
    primary_exclusive_count: int
    comparison_exclusive_count: int
    overlap_coefficient: float | None
    sample: UsageSampleSummary


class ValorantExclusionCount(BaseModel):
    code: str
    game_count: int
    description: str


class ValorantSampleSummary(BaseModel):
    in_scope_game_count: int
    eligible_game_count: int
    excluded_game_count: int
    coverage_numerator: int
    coverage_denominator: int
    counted_events: int
    duplicate_records_ignored: int
    eligible_series_count: int
    map_names: list[str]
    first_played_on: str | None
    last_played_on: str | None
    exclusion_reasons: list[ValorantExclusionCount]
    excluded_event_count: int = 0
    event_exclusion_reasons: list[ValorantExclusionCount] = []


class ValorantSourceReference(BaseModel):
    ref: str
    status: Literal["eligible", "excluded"]
    exclusion_reason: str | None = None


class ValMapRow(BaseModel):
    map_id: str
    map_name: str
    team_id: str
    team_name: str
    side: Literal["attack", "defense", "unknown"]
    game_count: int
    wins: int
    losses: int
    win_rate: float


class ValMapPerformanceResult(BaseModel):
    kind: Literal["val.map.outcome-counts"]
    rows: list[ValMapRow]
    sample: ValorantSampleSummary


class ValAgentUsageRow(BaseModel):
    agent_id: str
    agent_name: str
    team_id: str
    team_name: str
    game_count: int
    usage_frequency: float


class ValAgentCompositionRow(BaseModel):
    composition_id: str
    team_id: str
    team_name: str
    map_id: str
    map_name: str
    agent_ids: list[str]
    agent_names: list[str]
    game_count: int
    wins: int
    losses: int
    win_rate: float


class ValAgentCompositionResult(BaseModel):
    kind: Literal["val.agent.composition"]
    rows: list[ValAgentUsageRow]
    compositions: list[ValAgentCompositionRow]
    sample: ValorantSampleSummary


class ValSidePerformanceRow(BaseModel):
    team_id: str
    team_name: str
    side: Literal["attack", "defense", "unknown"]
    rounds_played: int
    round_wins: int
    round_losses: int
    round_win_rate: float


class ValRoundSidePerformanceResult(BaseModel):
    kind: Literal["val.round.side-performance"]
    rows: list[ValSidePerformanceRow]
    sample: ValorantSampleSummary


class ValOpponentPerformanceRow(BaseModel):
    opponent_id: str
    opponent_name: str
    map_id: str
    map_name: str
    game_count: int
    wins: int
    losses: int
    win_rate: float


class ValOpponentPerformanceResult(BaseModel):
    kind: Literal["val.opponent.performance"]
    rows: list[ValOpponentPerformanceRow]
    sample: ValorantSampleSummary


class ValRoundOutcomeRow(BaseModel):
    round_id: str
    game_id: str
    map_id: str
    map_name: str
    round_number: int
    round_phase: str
    winning_team_id: str
    winning_team_name: str
    side: Literal["attack", "defense", "unknown"] | None
    economy_credits: dict[str, int]
    played_on: str


class ValRoundTrendRow(BaseModel):
    round_id: str
    game_id: str
    played_on: str
    map_id: str
    map_name: str
    round_number: int
    result: Literal["win", "loss"]
    cumulative_wins: int
    cumulative_losses: int
    cumulative_win_rate: float


class ValRoundOutcomesResult(BaseModel):
    kind: Literal["val.round.outcomes"]
    rows: list[ValRoundOutcomeRow]
    trend_rows: list[ValRoundTrendRow]
    sample: ValorantSampleSummary


class ValFirstEliminationRow(BaseModel):
    team_id: str
    team_name: str
    player_id: str
    player_name: str
    agent_id: str
    agent_name: str
    side: Literal["attack", "defense", "unknown"]
    first_elimination_count: int
    rounds_with_first_elimination: int
    share_of_rounds_with_first_elimination: float


class ValFirstEliminationResult(BaseModel):
    kind: Literal["val.first-elimination"]
    rows: list[ValFirstEliminationRow]
    rounds_with_first_elimination: int
    rounds_without_elimination: int
    sample: ValorantSampleSummary


class ValEconomyRow(BaseModel):
    team_id: str
    team_name: str
    side: Literal["attack", "defense", "unknown"]
    round_phase: str
    rounds_played: int
    average_credits: float
    round_wins: int
    round_losses: int
    round_win_rate: float


class ValEconomyResult(BaseModel):
    kind: Literal["val.economy"]
    rows: list[ValEconomyRow]
    sample: ValorantSampleSummary


class ValMapRegion(BaseModel):
    region_id: str
    name: str
    polygon: list[list[float]]


class ValMapCallout(BaseModel):
    label: str
    x: float
    y: float


class ValMapGeometry(BaseModel):
    map_id: str
    map_name: str
    width: float
    height: float
    regions: list[ValMapRegion]
    callouts: list[ValMapCallout]


class ValAbilityCastRow(BaseModel):
    event_id: str
    game_id: str
    round_id: str
    map_id: str
    map_name: str
    team_id: str
    team_name: str
    player_id: str
    player_name: str
    agent_id: str
    agent_name: str
    ability_id: str
    ability_name: str
    side: Literal["attack", "defense", "unknown"]
    round_number: int
    x: float
    y: float
    quality: str
    in_grid: bool
    location_semantics: Literal["cast_location"]
    source_ref: str


class ValDensityCell(BaseModel):
    group: Literal["primary", "comparison"]
    x: float
    y: float
    w: float
    h: float
    count: int


class ValAbilityCastResult(BaseModel):
    kind: Literal["val.ability-casts"]
    rows: list[ValAbilityCastRow]
    geometry: ValMapGeometry | None
    density_cells: list[ValDensityCell]
    sample: ValorantSampleSummary


class ValOperatorEventRow(BaseModel):
    event_id: str
    game_id: str
    round_id: str
    map_id: str
    map_name: str
    team_id: str
    team_name: str
    player_id: str
    player_name: str
    agent_id: str
    agent_name: str
    side: Literal["attack", "defense", "unknown"]
    round_phase: str
    event_type: str
    x: float | None
    y: float | None
    location_semantics: Literal["operator_event_location"]
    source_ref: str


class ValOperatorDistributionRow(BaseModel):
    map_id: str
    map_name: str
    team_id: str
    team_name: str
    player_id: str
    player_name: str
    agent_id: str
    agent_name: str
    side: Literal["attack", "defense", "unknown"]
    round_phase: str
    event_type: str
    event_count: int


class ValOperatorEventResult(BaseModel):
    kind: Literal["val.operator-events"]
    rows: list[ValOperatorEventRow]
    distribution: list[ValOperatorDistributionRow]
    geometry: ValMapGeometry | None
    sample: ValorantSampleSummary


@dataclass(frozen=True)
class ChampionUsageRun:
    result: ChampionUsageResult
    source_references: list[UsageSourceReference]
    source_references_truncated: bool


@dataclass(frozen=True)
class ScoutingRun:
    result: (
        PlayerChampionPoolResult
        | TeamCompositionsResult
        | OpponentPerformanceResult
        | SidePerformanceResult
        | PatchIntelligenceResult
        | ChampionPoolOverlapResult
        | ValMapPerformanceResult
        | ValAgentCompositionResult
        | ValRoundSidePerformanceResult
        | ValOpponentPerformanceResult
        | ValRoundOutcomesResult
        | ValFirstEliminationResult
        | ValEconomyResult
        | ValAbilityCastResult
        | ValOperatorEventResult
    )
    source_references: list[UsageSourceReference]
    source_references_truncated: bool


MetricResult = (
    DraftCountsResult
    | ChampionUsageResult
    | PlayerChampionPoolResult
    | TeamCompositionsResult
    | OpponentPerformanceResult
    | SidePerformanceResult
    | PatchIntelligenceResult
    | ChampionPoolOverlapResult
    | ValMapPerformanceResult
    | ValAgentCompositionResult
    | ValRoundSidePerformanceResult
    | ValOpponentPerformanceResult
    | ValRoundOutcomesResult
    | ValFirstEliminationResult
    | ValEconomyResult
    | ValAbilityCastResult
    | ValOperatorEventResult
)
MetricSourceReference = SourceReference | UsageSourceReference | ValorantSourceReference


# --- Registered queries ------------------------------------------------------------------------

_SCOPE = "(CAST($patch AS VARCHAR) IS NULL OR g.patch = $patch)"
_TEAM_SCOPE = "(CAST($team AS VARCHAR) IS NULL OR g.blue_team_id = $team OR g.red_team_id = $team)"

_SCOPE_COUNTS = RegisteredQuery(
    "lol.draft.scope-counts.v1",
    f"""
    SELECT g.exclusion_reason, count(*) AS games, sum(g.duplicates_ignored) AS ignored
    FROM games g
    WHERE {_SCOPE} AND {_TEAM_SCOPE}
    GROUP BY g.exclusion_reason
    """,  # noqa: S608 - fixed text; only DuckDB-bound parameters vary
)
_ELIGIBLE_BOUNDARIES = RegisteredQuery(
    "lol.draft.eligible-boundaries.v1",
    f"""
    SELECT count(DISTINCT g.series_id), min(g.played_on), max(g.played_on), list(DISTINCT g.patch ORDER BY g.patch)
    FROM games g
    WHERE g.exclusion_reason IS NULL AND {_SCOPE} AND {_TEAM_SCOPE}
    """,  # noqa: S608
)
_CHAMPION_COUNTS = RegisteredQuery(
    "lol.draft.champion-counts.v1",
    f"""
    SELECT a.champion_id, c.name,
           count(*) FILTER (WHERE a.action_type = 'pick') AS picks,
           count(*) FILTER (WHERE a.action_type = 'ban') AS bans
    FROM eligible_actions a
    JOIN games g ON g.game_id = a.game_id
    JOIN champions c ON c.champion_id = a.champion_id
    WHERE g.exclusion_reason IS NULL AND {_SCOPE}
      AND (CAST($team AS VARCHAR) IS NULL OR a.team_id = $team)
    GROUP BY a.champion_id, c.name
    ORDER BY a.champion_id
    """,  # noqa: S608
)
_SOURCE_REFERENCES = RegisteredQuery(
    "lol.draft.source-references.v1",
    f"""
    SELECT g.source_ref, g.exclusion_reason
    FROM games g
    WHERE {_SCOPE} AND {_TEAM_SCOPE}
    ORDER BY g.exclusion_reason IS NOT NULL, g.game_id
    LIMIT $limit
    """,  # noqa: S608
)
_TEAM_OPTIONS = RegisteredQuery(
    "lol.draft.team-options.v1",
    """
    SELECT t.team_id, t.name FROM teams t
    WHERE EXISTS (SELECT 1 FROM games g WHERE g.blue_team_id = t.team_id OR g.red_team_id = t.team_id)
    ORDER BY t.name, t.team_id
    """,
)
_PATCH_OPTIONS = RegisteredQuery("lol.draft.patch-options.v1", "SELECT DISTINCT patch FROM games ORDER BY patch")

_TABLES = (
    TableDefinition("teams", (("team_id", "VARCHAR"), ("name", "VARCHAR"))),
    TableDefinition("champions", (("champion_id", "VARCHAR"), ("name", "VARCHAR"))),
    TableDefinition(
        "games",
        (
            ("game_id", "VARCHAR"),
            ("series_id", "VARCHAR"),
            ("patch", "VARCHAR"),
            ("played_on", "VARCHAR"),
            ("blue_team_id", "VARCHAR"),
            ("red_team_id", "VARCHAR"),
            ("source_ref", "VARCHAR"),
            ("exclusion_reason", "VARCHAR"),
            ("duplicates_ignored", "INTEGER"),
        ),
    ),
    TableDefinition(
        "eligible_actions",
        (("game_id", "VARCHAR"), ("team_id", "VARCHAR"), ("action_type", "VARCHAR"), ("champion_id", "VARCHAR")),
    ),
)


class FilterOption(BaseModel):
    value: str
    label: str


class LolDraftAnalytics:
    """One loaded, assessed draft dataset plus the registered queries that read it."""

    def __init__(self, dataset: DraftDataset, store: AnalyticsStore | None = None) -> None:
        assessments = assess_dataset(dataset)
        self.dataset_id = dataset.dataset_id
        self.dataset_version = dataset.dataset_version
        self.dataset_digest = dataset_digest(dataset)
        self.synthetic = dataset.synthetic
        self.store = store or AnalyticsStore()
        by_game = {item.game_id: item for item in assessments}
        teams_table, champions_table, games_table, actions_table = _TABLES
        self.store.create_table(teams_table, ((team.team_id, team.name) for team in dataset.teams))
        self.store.create_table(
            champions_table, ((champion.champion_id, champion.name) for champion in dataset.champions)
        )
        self.store.create_table(
            games_table,
            (
                (
                    game.game_id,
                    game.series_id,
                    game.patch,
                    game.played_on,
                    game.blue_team_id,
                    game.red_team_id,
                    game.source_ref,
                    None if by_game[game.game_id].reason is None else str(by_game[game.game_id].reason),
                    by_game[game.game_id].duplicate_records_ignored,
                )
                for game in dataset.games
            ),
        )
        self.store.create_table(
            actions_table,
            (
                (action.game_id, action.team_id, action.action_type, action.champion_id)
                for item in assessments
                if item.reason is None
                for action in item.actions
            ),
        )
        reasons = {item.reason for item in assessments if item.reason is not None}
        self.integrity_categories = sorted(str(reason) for reason in reasons)
        if any(item.duplicate_records_ignored for item in assessments):
            self.integrity_categories.append("identical_duplicate_actions_collapsed")
        self._team_options = [FilterOption(value=row[0], label=row[1]) for row in self.store.fetch(_TEAM_OPTIONS, {})]
        self._patch_options = [FilterOption(value=row[0], label=row[0]) for row in self.store.fetch(_PATCH_OPTIONS, {})]

    def filter_options(self) -> dict[str, list[FilterOption]]:
        return {"team": list(self._team_options), "patch": list(self._patch_options)}

    def observed_counts(
        self, *, team: str | None, patch: str | None, series: tuple[ActionType, ...], sort: SortOrder
    ) -> DraftCountsRun:
        scope = {"team": team, "patch": patch}
        eligible = excluded = ignored = 0
        reason_counts: dict[ExclusionReason, int] = {}
        for reason, games, duplicates in self.store.fetch(_SCOPE_COUNTS, scope):
            ignored += int(duplicates or 0)
            if reason is None:
                eligible += int(games)
            else:
                excluded += int(games)
                reason_counts[ExclusionReason(reason)] = int(games)
        series_count, first, last, patches = self.store.fetch(_ELIGIBLE_BOUNDARIES, scope)[0]

        rows = [
            ChampionCount(champion_id=row[0], champion_name=row[1], pick_count=int(row[2]), ban_count=int(row[3]))
            for row in self.store.fetch(_CHAMPION_COUNTS, scope)
        ]

        def selected(row: ChampionCount) -> int:
            return (row.pick_count if "pick" in series else 0) + (row.ban_count if "ban" in series else 0)

        visible = [row for row in rows if selected(row) > 0]
        if sort == "label_asc":
            visible.sort(key=lambda row: (row.champion_name, row.champion_id))
        elif sort == "count_asc":
            visible.sort(key=lambda row: (selected(row), row.champion_name, row.champion_id))
        else:
            visible.sort(key=lambda row: (-selected(row), row.champion_name, row.champion_id))

        references = self.store.fetch(_SOURCE_REFERENCES, {**scope, "limit": MAX_SOURCE_REFERENCES + 1})
        sample = SampleSummary(
            in_scope_game_count=eligible + excluded,
            eligible_game_count=eligible,
            excluded_game_count=excluded,
            coverage_numerator=eligible,
            coverage_denominator=eligible + excluded,
            counted_pick_actions=sum(row.pick_count for row in rows),
            counted_ban_actions=sum(row.ban_count for row in rows),
            duplicate_records_ignored=ignored,
            eligible_series_count=int(series_count),
            eligible_patches=list(patches or []),
            first_played_on=first,
            last_played_on=last,
            exclusion_reasons=[
                ExclusionCount(code=reason, game_count=count, description=EXCLUSION_DESCRIPTIONS[reason])
                for reason, count in sorted(reason_counts.items(), key=lambda item: _REASON_ORDER[item[0]])
            ],
        )
        return DraftCountsRun(
            result=DraftCountsResult(
                kind="lol.draft.observed-counts", series=list(series), sort=sort, rows=visible, sample=sample
            ),
            source_references=[
                SourceReference(
                    ref=ref,
                    status="eligible" if reason is None else "excluded",
                    exclusion_reason=None if reason is None else ExclusionReason(reason),
                )
                for ref, reason in references[:MAX_SOURCE_REFERENCES]
            ],
            source_references_truncated=len(references) > MAX_SOURCE_REFERENCES,
        )
