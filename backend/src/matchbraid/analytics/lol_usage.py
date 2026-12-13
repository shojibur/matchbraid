"""Metadata-only champion usage analytics on the existing DuckDB boundary.

The metric counts distinct eligible completed games with a validated roster assignment for each
team and champion. It does not read event feeds, infer draft picks/bans, or calculate proficiency.
"""

from __future__ import annotations

import hashlib
from collections import defaultdict
from dataclasses import dataclass
from itertools import combinations
from typing import Any, Literal

from matchbraid.analytics.lol_draft import (
    ChampionPatchChangeRow,
    ChampionPoolOverlapResult,
    ChampionPoolOverlapRow,
    ChampionUsageResult,
    ChampionUsageRun,
    CompositionPairRow,
    CompositionPatchChangeRow,
    CompositionRow,
    DraftDataset,
    FilterOption,
    Game,
    OpponentPerformanceResult,
    OpponentPerformanceRow,
    PatchIntelligenceResult,
    PatchPerformanceRow,
    PerformancePatchChangeRow,
    PlayerChampionPoolResult,
    PlayerChampionPoolRow,
    PlayerPoolSummary,
    RecentGameRow,
    RosterEntry,
    ScoutingRun,
    SidePerformanceResult,
    SidePerformanceRow,
    SortOrder,
    TeamChampionUsageRow,
    TeamCompositionsResult,
    TeamPoolPatchChangeRow,
    TrendRow,
    UsageExclusionCount,
    UsageExclusionReason,
    UsageSampleSummary,
    UsageSourceReference,
    dataset_digest,
)
from matchbraid.analytics.store import AnalyticsStore, RegisteredQuery, TableDefinition

USAGE_EXCLUSION_DESCRIPTIONS = {
    UsageExclusionReason.SESSION_INVALID: "GRID marks the session invalid.",
    UsageExclusionReason.GAME_NOT_FINISHED: "The game is not marked finished.",
    UsageExclusionReason.WINNER_UNRESOLVED: "The recorded winner is not one of the two participants.",
    UsageExclusionReason.PARTICIPANTS_INVALID: "The game does not have two distinct catalogued participants.",
    UsageExclusionReason.METADATA_INCOMPLETE: "Required patch, date, session, or source metadata is missing.",
    UsageExclusionReason.ROSTER_INCOMPLETE: "A participating team does not have five distinct active players.",
    UsageExclusionReason.ROSTER_INTEGRITY: "The roster contains conflicting or repeated player/champion assignments.",
    UsageExclusionReason.METADATA_GAME_IDENTITY_UNRESOLVED: "The game identity or game number is missing or invalid.",
    UsageExclusionReason.METADATA_SESSION_INVALID: "GRID marks the session invalid.",
    UsageExclusionReason.METADATA_GAME_NOT_FINISHED: "The game is not marked finished.",
    UsageExclusionReason.METADATA_WINNER_UNRESOLVED: "The recorded winner is not one of the two participants.",
    UsageExclusionReason.METADATA_ROSTER_INCOMPLETE: "A participating team does not have five distinct active players.",
    UsageExclusionReason.METADATA_ROSTER_INTEGRITY: (
        "The roster contains conflicting or repeated player/champion assignments."
    ),
    UsageExclusionReason.METADATA_SESSION_IDENTITY_UNRESOLVED: (
        "The session identity or validity is missing or invalid."
    ),
    UsageExclusionReason.METADATA_SESSION_CONSISTENCY_UNRESOLVED: (
        "Session validity conflicts within the same series session."
    ),
    UsageExclusionReason.METADATA_SERIES_JOIN_UNRESOLVED: "The game does not resolve to the LoL series index.",
    UsageExclusionReason.METADATA_TEAM_IDENTITY_UNRESOLVED: "The game does not have two distinct participants.",
    UsageExclusionReason.METADATA_TEAM_REFERENCE_UNRESOLVED: "A game participant is absent from the team catalog.",
    UsageExclusionReason.METADATA_ROSTER_JOIN_UNRESOLVED: "A roster row does not resolve to its game or series.",
    UsageExclusionReason.METADATA_ROSTER_SESSION_MISMATCH: "A roster row's session does not match its game.",
    UsageExclusionReason.METADATA_ROSTER_GAME_NUMBER_MISMATCH: "A roster row's game number does not match its game.",
    UsageExclusionReason.METADATA_ROSTER_TEAM_NOT_IN_GAME: "A roster row names a team outside its game.",
    UsageExclusionReason.METADATA_ROSTER_PLAYER_IDENTITY_UNRESOLVED: "A roster row has no player identity.",
    UsageExclusionReason.METADATA_ROSTER_CHAMPION_UNRESOLVED: "A roster row has no resolvable champion identity.",
    UsageExclusionReason.METADATA_PARTICIPATION_STATUS_UNRESOLVED: "A roster row has an unknown participation status.",
    UsageExclusionReason.METADATA_ROSTER_CONFLICTING_DUPLICATE: "A player has conflicting roster rows in one game.",
    UsageExclusionReason.METADATA_ROSTER_CHAMPION_REPEATED: (
        "Two active players are assigned the same champion in one game."
    ),
}


@dataclass(frozen=True)
class UsageGameAssessment:
    game_id: str
    exclusion_reason: UsageExclusionReason | None
    duplicate_records_ignored: int


class UsageDatasetIntegrityError(ValueError):
    pass


def _participants(game: Game) -> tuple[str, ...]:
    return game.participant_team_ids or (game.blue_team_id, game.red_team_id)


def _reason_value(reason: UsageExclusionReason | None) -> str | None:
    return reason.value if reason is not None else None


def assess_usage_dataset(dataset: DraftDataset) -> list[UsageGameAssessment]:
    team_ids = [team.team_id for team in dataset.teams]
    champion_ids = [champion.champion_id for champion in dataset.champions]
    game_ids = [game.game_id for game in dataset.games]
    if len(set(team_ids)) != len(team_ids):
        raise UsageDatasetIntegrityError("duplicate_team_identifier")
    if len(set(champion_ids)) != len(champion_ids):
        raise UsageDatasetIntegrityError("duplicate_champion_identifier")
    if len(set(game_ids)) != len(game_ids):
        raise UsageDatasetIntegrityError("duplicate_game_identifier")
    teams = set(team_ids)
    champions = set(champion_ids)
    games = {game.game_id: game for game in dataset.games}
    entries_by_game: dict[str, list[RosterEntry]] = {game_id: [] for game_id in game_ids}
    for entry in dataset.roster_entries:
        game = games.get(entry.game_id)
        if game is None:
            raise UsageDatasetIntegrityError("roster_entry_without_game")
        if entry.team_id not in _participants(game) or entry.team_id not in teams:
            raise UsageDatasetIntegrityError("roster_entry_team_unresolved")
        if entry.champion_id not in champions:
            raise UsageDatasetIntegrityError("roster_entry_champion_unresolved")
        if not entry.player_id:
            raise UsageDatasetIntegrityError("roster_entry_player_unresolved")
        entries_by_game[entry.game_id].append(entry)

    assessments: list[UsageGameAssessment] = []
    for game in dataset.games:
        participants = _participants(game)
        entries = entries_by_game[game.game_id]
        duplicates = 0
        seen_rows: set[tuple[object, ...]] = set()
        player_champions: dict[tuple[str, str], set[str]] = {}
        player_rows: dict[tuple[str, str], set[tuple[int | None, str]]] = {}
        champion_players: dict[tuple[str, str], set[str]] = {}
        for entry in entries:
            row_key = (
                entry.game_id,
                entry.game_number,
                entry.team_id,
                entry.player_id,
                entry.champion_id,
            )
            if row_key in seen_rows:
                duplicates += 1
                continue
            seen_rows.add(row_key)
            player_champions.setdefault((entry.team_id, entry.player_id), set()).add(entry.champion_id)
            player_rows.setdefault((entry.team_id, entry.player_id), set()).add((entry.game_number, entry.champion_id))
            champion_players.setdefault((entry.team_id, entry.champion_id), set()).add(entry.player_id)
        reason: UsageExclusionReason | None = None
        if game.usage_exclusion_reasons:
            try:
                reason = UsageExclusionReason(game.usage_exclusion_reasons[0])
            except ValueError as exc:
                raise UsageDatasetIntegrityError("usage_exclusion_reason_unresolved") from exc
        elif (
            len(participants) != 2
            or len(set(participants)) != 2
            or any(team_id not in teams for team_id in participants)
        ):
            reason = UsageExclusionReason.PARTICIPANTS_INVALID
        elif game.session_valid is not True:
            reason = UsageExclusionReason.SESSION_INVALID
        elif game.finished is not True:
            reason = UsageExclusionReason.GAME_NOT_FINISHED
        elif game.winner_team_id not in participants:
            reason = UsageExclusionReason.WINNER_UNRESOLVED
        elif not game.patch or not game.played_on or not game.session_id:
            reason = UsageExclusionReason.METADATA_INCOMPLETE
        else:
            incomplete = False
            conflicted = False
            for team_id in participants:
                team_players = {
                    player_id
                    for (entry_team, player_id), champions in player_champions.items()
                    if entry_team == team_id and len(champions) == 1 and len(player_rows[(entry_team, player_id)]) == 1
                }
                if len(team_players) != 5:
                    incomplete = True
                if any(len(rows) > 1 for (entry_team, _), rows in player_rows.items() if entry_team == team_id):
                    conflicted = True
                if any(
                    len(players) > 1 for (entry_team, _), players in champion_players.items() if entry_team == team_id
                ):
                    conflicted = True
            if conflicted:
                reason = UsageExclusionReason.ROSTER_INTEGRITY
            elif incomplete:
                reason = UsageExclusionReason.ROSTER_INCOMPLETE
        assessments.append(
            UsageGameAssessment(game_id=game.game_id, exclusion_reason=reason, duplicate_records_ignored=duplicates)
        )
    return assessments


_USAGE_SCOPE = "(CAST($patch AS VARCHAR) IS NULL OR g.patch = CAST($patch AS VARCHAR))"
_USAGE_TEAM_SCOPE = """
    (CAST($team AS VARCHAR) IS NULL OR EXISTS (
        SELECT 1 FROM usage_game_teams gt
        WHERE gt.game_id = g.game_id AND gt.team_id = CAST($team AS VARCHAR)
    ))
"""
_USAGE_OPPONENT_SCOPE = """
    (CAST($opponent AS VARCHAR) IS NULL OR EXISTS (
        SELECT 1 FROM usage_game_teams ot
        WHERE ot.game_id = g.game_id AND ot.team_id = CAST($opponent AS VARCHAR)
          AND (CAST($team AS VARCHAR) IS NULL OR ot.team_id <> CAST($team AS VARCHAR))
    ))
"""
_USAGE_COUNTS = RegisteredQuery(
    "lol.metadata.usage-counts.v1",
    f"""
    SELECT e.team_id, t.name, e.champion_id, c.name, count(DISTINCT e.game_id) AS observed_games
    FROM usage_entries e
    JOIN usage_games g ON g.game_id = e.game_id
    JOIN usage_teams t ON t.team_id = e.team_id
    JOIN usage_champions c ON c.champion_id = e.champion_id
    WHERE g.eligible AND {_USAGE_SCOPE} AND {_USAGE_OPPONENT_SCOPE}
      AND (CAST($team AS VARCHAR) IS NULL OR e.team_id = CAST($team AS VARCHAR))
    GROUP BY e.team_id, t.name, e.champion_id, c.name
    """,  # noqa: S608 - fixed text; only bound parameters vary
)
_USAGE_SCOPE_COUNTS = RegisteredQuery(
    "lol.metadata.scope-counts.v1",
    f"""
    SELECT g.exclusion_reason, count(*) AS games, sum(g.duplicates_ignored) AS ignored
    FROM usage_games g
    WHERE {_USAGE_SCOPE} AND {_USAGE_TEAM_SCOPE} AND {_USAGE_OPPONENT_SCOPE}
    GROUP BY g.exclusion_reason
    """,  # noqa: S608
)
_USAGE_ELIGIBLE_BOUNDARIES = RegisteredQuery(
    "lol.metadata.eligible-boundaries.v1",
    f"""
    SELECT count(DISTINCT g.series_id), min(g.played_on), max(g.played_on),
           list(DISTINCT g.patch ORDER BY g.patch)
    FROM usage_games g
    WHERE g.exclusion_reason IS NULL AND {_USAGE_SCOPE} AND {_USAGE_TEAM_SCOPE} AND {_USAGE_OPPONENT_SCOPE}
    """,  # noqa: S608
)
_USAGE_OBSERVATION_COUNT = RegisteredQuery(
    "lol.metadata.observation-count.v1",
    f"""
    SELECT count(DISTINCT e.game_id || '|' || e.team_id || '|' || e.champion_id)
    FROM usage_entries e
    JOIN usage_games g ON g.game_id = e.game_id
    WHERE g.eligible AND {_USAGE_SCOPE} AND {_USAGE_OPPONENT_SCOPE}
      AND (CAST($team AS VARCHAR) IS NULL OR e.team_id = CAST($team AS VARCHAR))
    """,  # noqa: S608
)
_USAGE_SOURCE_REFERENCES = RegisteredQuery(
    "lol.metadata.source-references.v1",
    f"""
    SELECT g.source_ref, g.exclusion_reason
    FROM usage_games g
    WHERE {_USAGE_SCOPE} AND {_USAGE_TEAM_SCOPE} AND {_USAGE_OPPONENT_SCOPE}
    ORDER BY g.game_id
    LIMIT 41
    """,  # noqa: S608
)
_USAGE_TEAM_OPTIONS = RegisteredQuery(
    "lol.metadata.team-options.v1",
    "SELECT team_id, name FROM usage_teams ORDER BY name, team_id",
)
_USAGE_PATCH_OPTIONS = RegisteredQuery(
    "lol.metadata.patch-options.v1",
    "SELECT DISTINCT patch FROM usage_games WHERE patch IS NOT NULL ORDER BY patch",
)
_USAGE_TABLES = {
    "teams": TableDefinition("usage_teams", (("team_id", "VARCHAR"), ("name", "VARCHAR"))),
    "champions": TableDefinition("usage_champions", (("champion_id", "VARCHAR"), ("name", "VARCHAR"))),
    "games": TableDefinition(
        "usage_games",
        (
            ("game_id", "VARCHAR"),
            ("series_id", "VARCHAR"),
            ("game_number", "BIGINT"),
            ("patch", "VARCHAR"),
            ("played_on", "VARCHAR"),
            ("session_id", "VARCHAR"),
            ("session_valid", "BOOLEAN"),
            ("finished", "BOOLEAN"),
            ("winner_team_id", "VARCHAR"),
            ("blue_team_id", "VARCHAR"),
            ("red_team_id", "VARCHAR"),
            ("source_ref", "VARCHAR"),
            ("eligible", "BOOLEAN"),
            ("exclusion_reason", "VARCHAR"),
            ("duplicates_ignored", "BIGINT"),
        ),
    ),
    "game_teams": TableDefinition("usage_game_teams", (("game_id", "VARCHAR"), ("team_id", "VARCHAR"))),
    "entries": TableDefinition(
        "usage_entries",
        (
            ("game_id", "VARCHAR"),
            ("team_id", "VARCHAR"),
            ("player_id", "VARCHAR"),
            ("champion_id", "VARCHAR"),
            ("source_ref", "VARCHAR"),
        ),
    ),
}


class LolChampionUsageAnalytics:
    """One assessed metadata dataset plus fixed DuckDB queries for roster usage."""

    def __init__(self, dataset: DraftDataset, store: AnalyticsStore | None = None) -> None:
        self.dataset_id = dataset.dataset_id
        self.dataset_version = dataset.dataset_version
        self.synthetic = dataset.synthetic
        self.dataset_digest = dataset_digest(dataset)
        self._store = store or AnalyticsStore()
        self._team_names = {team.team_id: team.name for team in dataset.teams}
        self._champion_names = {champion.champion_id: champion.name for champion in dataset.champions}
        self._participants = {game.game_id: _participants(game) for game in dataset.games}
        assessments = assess_usage_dataset(dataset)
        assessment_by_game = {assessment.game_id: assessment for assessment in assessments}
        self._store.create_table(_USAGE_TABLES["teams"], ((team.team_id, team.name) for team in dataset.teams))
        self._store.create_table(
            _USAGE_TABLES["champions"],
            ((champion.champion_id, champion.name) for champion in dataset.champions),
        )
        self._store.create_table(
            _USAGE_TABLES["games"],
            (
                (
                    game.game_id,
                    game.series_id,
                    game.game_number,
                    game.patch,
                    game.played_on,
                    game.session_id,
                    game.session_valid,
                    game.finished,
                    game.winner_team_id,
                    game.blue_team_id,
                    game.red_team_id,
                    game.source_ref,
                    assessment_by_game[game.game_id].exclusion_reason is None,
                    _reason_value(assessment_by_game[game.game_id].exclusion_reason),
                    assessment_by_game[game.game_id].duplicate_records_ignored,
                )
                for game in dataset.games
            ),
        )
        self._store.create_table(
            _USAGE_TABLES["game_teams"],
            ((game.game_id, team_id) for game in dataset.games for team_id in _participants(game)),
        )
        self._store.create_table(
            _USAGE_TABLES["entries"],
            (
                (entry.game_id, entry.team_id, entry.player_id, entry.champion_id, entry.source_ref)
                for entry in dataset.roster_entries
            ),
        )

    def filter_options(self) -> dict[str, list[FilterOption]]:
        teams = [
            FilterOption(value=team_id, label=name) for team_id, name in self._store.fetch(_USAGE_TEAM_OPTIONS, {})
        ]
        patches = [FilterOption(value=patch, label=patch) for (patch,) in self._store.fetch(_USAGE_PATCH_OPTIONS, {})]
        players = [
            FilterOption(
                value=player_id,
                label=f"{self._player_name(player_id, team_id)} · {team_name}",
            )
            for player_id, team_id, team_name in self._store.fetch(_SCOUTING_PLAYER_OPTIONS, {})
        ]
        return {
            "team": teams,
            "patch": patches,
            "opponent": teams,
            "comparison_team": teams,
            "player": players,
            "comparison_player": players,
            "comparison_patch": patches,
        }

    def observed_usage(
        self,
        *,
        team: str | None,
        patch: str | None,
        sort: SortOrder,
    ) -> ChampionUsageRun:
        parameters = {"team": team, "patch": patch, "opponent": None}
        order = {
            "count_desc": "observed_games DESC, t.name ASC, c.name ASC, e.team_id ASC, e.champion_id ASC",
            "count_asc": "observed_games ASC, t.name ASC, c.name ASC, e.team_id ASC, e.champion_id ASC",
            "label_asc": "t.name ASC, c.name ASC, e.team_id ASC, e.champion_id ASC",
        }[sort]
        query = RegisteredQuery(
            f"lol.metadata.usage-counts.v1.{sort}",
            _USAGE_COUNTS.sql + f" ORDER BY {order}",
        )
        rows = [
            TeamChampionUsageRow(
                team_id=team_id,
                team_name=team_name,
                champion_id=champion_id,
                champion_name=champion_name,
                observed_game_count=int(count),
            )
            for team_id, team_name, champion_id, champion_name, count in self._store.fetch(query, parameters)
        ]
        scope_rows = self._store.fetch(_USAGE_SCOPE_COUNTS, parameters)
        in_scope = 0
        eligible = 0
        duplicates = 0
        exclusion_counts: list[UsageExclusionCount] = []
        for reason, count, ignored in scope_rows:
            count = int(count)
            in_scope += count
            duplicates += int(ignored or 0)
            if reason is None:
                eligible += count
            else:
                reason_enum = UsageExclusionReason(reason)
                exclusion_counts.append(
                    UsageExclusionCount(
                        code=reason_enum,
                        game_count=count,
                        description=USAGE_EXCLUSION_DESCRIPTIONS[reason_enum],
                    )
                )
        exclusion_counts.sort(key=lambda item: item.code.value)
        series_count, first_played, last_played, patches = self._store.fetch(_USAGE_ELIGIBLE_BOUNDARIES, parameters)[0]
        observation_count = int(self._store.fetch(_USAGE_OBSERVATION_COUNT, parameters)[0][0])
        sample = UsageSampleSummary(
            in_scope_game_count=in_scope,
            eligible_game_count=eligible,
            excluded_game_count=in_scope - eligible,
            coverage_numerator=eligible,
            coverage_denominator=in_scope,
            counted_roster_observations=observation_count,
            duplicate_records_ignored=duplicates,
            eligible_series_count=int(series_count),
            eligible_patches=list(patches or []),
            first_played_on=first_played,
            last_played_on=last_played,
            exclusion_reasons=exclusion_counts,
        )
        source_rows = self._store.fetch(_USAGE_SOURCE_REFERENCES, parameters)
        truncated = len(source_rows) > 40
        references = [
            UsageSourceReference(
                ref=ref,
                status="eligible" if reason is None else "excluded",
                exclusion_reason=None if reason is None else UsageExclusionReason(reason),
            )
            for ref, reason in source_rows[:40]
        ]
        return ChampionUsageRun(
            result=ChampionUsageResult(
                kind="lol.metadata.observed-champion-usage",
                series=["observed_game"],
                sort=sort,
                rows=rows,
                sample=sample,
            ),
            source_references=references,
            source_references_truncated=truncated,
        )

    # --- Scouting metrics ---------------------------------------------------------------------

    def _scouting_sample(
        self, *, team: str | None, patch: str | None, opponent: str | None = None
    ) -> tuple[UsageSampleSummary, list[UsageSourceReference], bool]:
        parameters = {"team": team, "patch": patch, "opponent": opponent}
        scope_rows = self._store.fetch(_USAGE_SCOPE_COUNTS, parameters)
        in_scope = 0
        eligible = 0
        duplicates = 0
        exclusion_counts: list[UsageExclusionCount] = []
        for reason, count, ignored in scope_rows:
            count = int(count)
            in_scope += count
            duplicates += int(ignored or 0)
            if reason is None:
                eligible += count
            else:
                reason_enum = UsageExclusionReason(reason)
                exclusion_counts.append(
                    UsageExclusionCount(
                        code=reason_enum,
                        game_count=count,
                        description=USAGE_EXCLUSION_DESCRIPTIONS[reason_enum],
                    )
                )
        exclusion_counts.sort(key=lambda item: item.code.value)
        series_count, first_played, last_played, patches = self._store.fetch(_USAGE_ELIGIBLE_BOUNDARIES, parameters)[0]
        observation_count = int(self._store.fetch(_USAGE_OBSERVATION_COUNT, parameters)[0][0])
        sample = UsageSampleSummary(
            in_scope_game_count=in_scope,
            eligible_game_count=eligible,
            excluded_game_count=in_scope - eligible,
            coverage_numerator=eligible,
            coverage_denominator=in_scope,
            counted_roster_observations=observation_count,
            duplicate_records_ignored=duplicates,
            eligible_series_count=int(series_count),
            eligible_patches=list(patches or []),
            first_played_on=first_played,
            last_played_on=last_played,
            exclusion_reasons=exclusion_counts,
        )
        source_rows = self._store.fetch(_USAGE_SOURCE_REFERENCES, parameters)
        truncated = len(source_rows) > 40
        references = [
            UsageSourceReference(
                ref=ref,
                status="eligible" if reason is None else "excluded",
                exclusion_reason=None if reason is None else UsageExclusionReason(reason),
            )
            for ref, reason in source_rows[:40]
        ]
        return sample, references, truncated

    def _scouting_games(self, patch: str | None) -> list[_ScoutingGame]:
        rows = self._store.fetch(_SCOUTING_GAMES, {"patch": patch})
        return [
            _ScoutingGame(
                game_id=game_id,
                series_id=series_id,
                patch=row_patch,
                played_on=played_on,
                blue_team_id=blue_team_id,
                red_team_id=red_team_id,
                winner_team_id=winner_team_id,
                source_ref=source_ref,
            )
            for game_id, series_id, row_patch, played_on, blue_team_id, red_team_id, winner_team_id, source_ref in rows
        ]

    def _scouting_entries(self, patch: str | None) -> list[_ScoutingEntry]:
        rows = self._store.fetch(_SCOUTING_ENTRIES, {"patch": patch})
        return [
            _ScoutingEntry(
                game_id=game_id,
                team_id=team_id,
                player_id=player_id,
                champion_id=champion_id,
                source_ref=source_ref,
            )
            for game_id, team_id, player_id, champion_id, source_ref in rows
        ]

    def _team_name(self, team_id: str) -> str:
        return self._team_names.get(team_id, team_id)

    def _champion_name(self, champion_id: str) -> str:
        return self._champion_names.get(champion_id, champion_id)

    def _player_name(self, player_id: str, team_id: str) -> str:
        if player_id.startswith("synthetic-player:"):
            slot = player_id.rsplit(":", 1)[-1]
            return f"{self._team_name(team_id)} Player {slot}"
        return player_id

    def _game_participants(self, game: _ScoutingGame) -> tuple[str, ...]:
        return self._participants.get(game.game_id, (game.blue_team_id, game.red_team_id))

    def _opponent(self, game: _ScoutingGame, team_id: str) -> str | None:
        participants = [team for team in self._game_participants(game) if team != team_id]
        if len(participants) == 1:
            return participants[0]
        if team_id == game.blue_team_id:
            return game.red_team_id or None
        if team_id == game.red_team_id:
            return game.blue_team_id or None
        return participants[0] if participants else None

    def _side(self, game: _ScoutingGame, team_id: str) -> Literal["blue", "red", "unknown"]:
        if not game.blue_team_id or not game.red_team_id or game.blue_team_id == game.red_team_id:
            return "unknown"
        if team_id == game.blue_team_id:
            return "blue"
        if team_id == game.red_team_id:
            return "red"
        return "unknown"

    def _won(self, game: _ScoutingGame, team_id: str) -> bool:
        return game.winner_team_id == team_id

    def _team_entries(self, entries: list[_ScoutingEntry], team_id: str | None) -> list[_ScoutingEntry]:
        return [entry for entry in entries if team_id is None or entry.team_id == team_id]

    def _team_games(self, games: list[_ScoutingGame], team_id: str | None) -> list[_ScoutingGame]:
        if team_id is None:
            return games
        return [game for game in games if team_id in self._game_participants(game)]

    @staticmethod
    def _rate(wins: int, games: int) -> float:
        return wins / games if games else 0.0

    @staticmethod
    def _sorted_count_rows(
        rows: list[Any],
        *,
        count: Any,
        label: Any,
        sort: SortOrder,
    ) -> list[Any]:
        if sort == "label_asc":
            return sorted(rows, key=label)
        reverse = sort == "count_desc"
        return sorted(rows, key=lambda row: (count(row), label(row)), reverse=reverse)

    def player_champion_pool(
        self,
        *,
        team: str | None,
        player: str | None,
        comparison_player: str | None,
        patch: str | None,
        sort: SortOrder,
    ) -> ScoutingRun:
        if player is None and comparison_player is not None:
            player, comparison_player = comparison_player, None
        selected = [item for item in (player, comparison_player) if item is not None]
        entries = self._team_entries(self._scouting_entries(patch), team)
        if selected:
            entries = [entry for entry in entries if entry.player_id in selected]
        player_games: dict[tuple[str, str], set[str]] = defaultdict(set)
        champion_games: dict[tuple[str, str, str], set[str]] = defaultdict(set)
        for entry in entries:
            key = (entry.team_id, entry.player_id)
            player_games[key].add(entry.game_id)
            champion_games[(entry.team_id, entry.player_id, entry.champion_id)].add(entry.game_id)
        rows = [
            PlayerChampionPoolRow(
                team_id=team_id,
                team_name=self._team_name(team_id),
                player_id=player_id,
                player_name=self._player_name(player_id, team_id),
                champion_id=champion_id,
                champion_name=self._champion_name(champion_id),
                observed_game_count=len(game_ids),
                player_game_count=len(player_games[(team_id, player_id)]),
                usage_frequency=len(game_ids) / len(player_games[(team_id, player_id)]),
            )
            for (team_id, player_id, champion_id), game_ids in champion_games.items()
        ]
        rows = self._sorted_count_rows(
            rows,
            count=lambda row: row.observed_game_count,
            label=lambda row: (
                row.team_name,
                row.player_name,
                row.champion_name,
                row.team_id,
                row.player_id,
                row.champion_id,
            ),
            sort=sort,
        )
        players = [
            PlayerPoolSummary(
                team_id=team_id,
                team_name=self._team_name(team_id),
                player_id=player_id,
                player_name=self._player_name(player_id, team_id),
                observed_game_count=len(game_ids),
                distinct_champion_count=len(
                    {
                        champion_id
                        for (entry_team, entry_player, champion_id), games in champion_games.items()
                        if entry_team == team_id and entry_player == player_id and games
                    }
                ),
            )
            for (team_id, player_id), game_ids in player_games.items()
        ]
        players.sort(key=lambda item: (item.team_name, item.player_name, item.team_id, item.player_id))
        shared_ids: list[str] = []
        shared_count = 0
        overlap_coefficient: float | None = None
        if player is not None and comparison_player is not None:
            primary_champions = {
                champion_id
                for (entry_team, entry_player, champion_id) in champion_games
                if entry_player == player and (team is None or entry_team == team)
            }
            comparison_champions = {
                champion_id
                for (entry_team, entry_player, champion_id) in champion_games
                if entry_player == comparison_player and (team is None or entry_team == team)
            }
            shared = sorted(primary_champions & comparison_champions)
            shared_ids = shared
            shared_count = len(shared)
            denominator = min(len(primary_champions), len(comparison_champions))
            overlap_coefficient = shared_count / denominator if denominator else None
        sample, references, truncated = self._scouting_sample(team=team, patch=patch)
        return ScoutingRun(
            result=PlayerChampionPoolResult(
                kind="lol.player.champion-pool",
                rows=rows,
                players=players,
                shared_champion_ids=shared_ids,
                shared_champion_count=shared_count,
                overlap_coefficient=overlap_coefficient,
                sample=sample,
            ),
            source_references=references,
            source_references_truncated=truncated,
        )

    def team_compositions(
        self,
        *,
        team: str | None,
        opponent: str | None,
        patch: str | None,
        sort: SortOrder,
    ) -> ScoutingRun:
        entries = self._scouting_entries(patch)
        games = {game.game_id: game for game in self._scouting_games(patch)}
        by_game_team: dict[tuple[str, str], set[str]] = defaultdict(set)
        for entry in entries:
            game = games.get(entry.game_id)
            if game is None:
                continue
            if team is not None and entry.team_id != team:
                continue
            if opponent is not None and opponent not in self._game_participants(game):
                continue
            if team is None and entry.team_id not in self._game_participants(game):
                continue
            by_game_team[(entry.game_id, entry.team_id)].add(entry.champion_id)
        compositions: dict[tuple[str, tuple[str, ...]], set[str]] = defaultdict(set)
        for (game_id, entry_team), champion_ids in by_game_team.items():
            if len(champion_ids) == 5:
                compositions[(entry_team, tuple(sorted(champion_ids)))].add(game_id)
        composition_rows: list[CompositionRow] = []
        for (entry_team, champion_id_tuple), game_ids in compositions.items():
            wins = sum(1 for game_id in game_ids if self._won(games[game_id], entry_team))
            composition_rows.append(
                CompositionRow(
                    composition_id="comp_"
                    + hashlib.sha256(f"{entry_team}|{','.join(champion_id_tuple)}".encode()).hexdigest()[:16],
                    team_id=entry_team,
                    team_name=self._team_name(entry_team),
                    champion_ids=list(champion_id_tuple),
                    champion_names=[self._champion_name(champion_id) for champion_id in champion_id_tuple],
                    observed_game_count=len(game_ids),
                    wins=wins,
                    losses=len(game_ids) - wins,
                    win_rate=self._rate(wins, len(game_ids)),
                )
            )
        composition_rows = self._sorted_count_rows(
            composition_rows,
            count=lambda row: row.observed_game_count,
            label=lambda row: (
                row.team_name,
                row.champion_names,
                row.team_id,
                row.composition_id,
            ),
            sort=sort,
        )
        pair_games: dict[tuple[str, str, str], set[str]] = defaultdict(set)
        for (game_id, entry_team), champion_ids in by_game_team.items():
            if len(champion_ids) != 5:
                continue
            for first, second in combinations(sorted(champion_ids), 2):
                pair_games[(entry_team, first, second)].add(game_id)
        pair_rows: list[CompositionPairRow] = []
        for (entry_team, first, second), game_ids in pair_games.items():
            wins = sum(1 for game_id in game_ids if self._won(games[game_id], entry_team))
            pair_rows.append(
                CompositionPairRow(
                    team_id=entry_team,
                    team_name=self._team_name(entry_team),
                    champion_a_id=first,
                    champion_a_name=self._champion_name(first),
                    champion_b_id=second,
                    champion_b_name=self._champion_name(second),
                    observed_game_count=len(game_ids),
                    wins=wins,
                    losses=len(game_ids) - wins,
                    win_rate=self._rate(wins, len(game_ids)),
                )
            )
        pair_rows = self._sorted_count_rows(
            pair_rows,
            count=lambda row: row.observed_game_count,
            label=lambda row: (
                row.team_name,
                row.champion_a_name,
                row.champion_b_name,
                row.team_id,
                row.champion_a_id,
                row.champion_b_id,
            ),
            sort=sort,
        )
        sample, references, truncated = self._scouting_sample(team=team, patch=patch, opponent=opponent)
        return ScoutingRun(
            result=TeamCompositionsResult(
                kind="lol.team.compositions",
                rows=composition_rows,
                pairs=pair_rows,
                sample=sample,
            ),
            source_references=references,
            source_references_truncated=truncated,
        )

    def opponent_performance(
        self,
        *,
        team: str | None,
        opponent: str | None,
        patch: str | None,
        sort: SortOrder,
    ) -> ScoutingRun:
        sample, references, truncated = self._scouting_sample(team=team, patch=patch, opponent=opponent)
        if team is None:
            return ScoutingRun(
                result=OpponentPerformanceResult(
                    kind="lol.opponent.performance",
                    rows=[],
                    patch_rows=[],
                    recent_games=[],
                    trend_rows=[],
                    sample=sample,
                ),
                source_references=references,
                source_references_truncated=truncated,
            )
        games = [
            game
            for game in self._team_games(self._scouting_games(patch), team)
            if opponent is None or opponent in self._game_participants(game)
        ]
        by_opponent: dict[str, list[_ScoutingGame]] = defaultdict(list)
        for game in games:
            opponent_id = self._opponent(game, team)
            if opponent_id is not None:
                by_opponent[opponent_id].append(game)
        rows: list[OpponentPerformanceRow] = []
        patch_rows: list[PatchPerformanceRow] = []
        recent_rows: list[RecentGameRow] = []
        for opponent_id, opponent_games in by_opponent.items():
            wins = sum(1 for game in opponent_games if self._won(game, team))
            rows.append(
                OpponentPerformanceRow(
                    opponent_id=opponent_id,
                    opponent_name=self._team_name(opponent_id),
                    game_count=len(opponent_games),
                    wins=wins,
                    losses=len(opponent_games) - wins,
                    win_rate=self._rate(wins, len(opponent_games)),
                )
            )
            by_patch: dict[str, list[_ScoutingGame]] = defaultdict(list)
            for game in opponent_games:
                by_patch[game.patch].append(game)
            for row_patch, patch_games in by_patch.items():
                patch_wins = sum(1 for game in patch_games if self._won(game, team))
                patch_rows.append(
                    PatchPerformanceRow(
                        opponent_id=opponent_id,
                        opponent_name=self._team_name(opponent_id),
                        patch=row_patch,
                        game_count=len(patch_games),
                        wins=patch_wins,
                        losses=len(patch_games) - patch_wins,
                        win_rate=self._rate(patch_wins, len(patch_games)),
                    )
                )
        rows = self._sorted_count_rows(
            rows,
            count=lambda row: row.game_count,
            label=lambda row: (row.opponent_name, row.opponent_id),
            sort=sort,
        )
        patch_rows.sort(key=lambda row: (row.opponent_name, row.patch, row.opponent_id))
        recent_games = sorted(games, key=lambda game: (game.played_on, game.game_id), reverse=True)[:20]
        for game in recent_games:
            opponent_id = self._opponent(game, team)
            if opponent_id is None:
                continue
            recent_rows.append(
                RecentGameRow(
                    game_id=game.game_id,
                    played_on=game.played_on,
                    patch=game.patch,
                    opponent_id=opponent_id,
                    opponent_name=self._team_name(opponent_id),
                    side=self._side(game, team),
                    result="win" if self._won(game, team) else "loss",
                )
            )
        trend_rows: list[TrendRow] = []
        cumulative_wins = 0
        cumulative_losses = 0
        for game in sorted(games, key=lambda item: (item.played_on, item.game_id)):
            opponent_id = self._opponent(game, team)
            if opponent_id is None:
                continue
            won = self._won(game, team)
            if won:
                cumulative_wins += 1
            else:
                cumulative_losses += 1
            trend_rows.append(
                TrendRow(
                    game_id=game.game_id,
                    played_on=game.played_on,
                    patch=game.patch,
                    opponent_id=opponent_id,
                    opponent_name=self._team_name(opponent_id),
                    result="win" if won else "loss",
                    cumulative_wins=cumulative_wins,
                    cumulative_losses=cumulative_losses,
                    cumulative_win_rate=self._rate(cumulative_wins, cumulative_wins + cumulative_losses),
                )
            )
        return ScoutingRun(
            result=OpponentPerformanceResult(
                kind="lol.opponent.performance",
                rows=rows,
                patch_rows=patch_rows,
                recent_games=recent_rows,
                trend_rows=trend_rows,
                sample=sample,
            ),
            source_references=references,
            source_references_truncated=truncated,
        )

    def side_performance(
        self,
        *,
        team: str | None,
        opponent: str | None,
        patch: str | None,
        sort: SortOrder,
    ) -> ScoutingRun:
        games = self._scouting_games(patch)
        selected_games: list[tuple[_ScoutingGame, str]] = []
        unassigned_games: set[str] = set()
        for game in games:
            participants = self._game_participants(game)
            teams = ((team,) if team in participants else ()) if team is not None else participants
            for entry_team in teams:
                if opponent is not None and opponent not in participants:
                    continue
                side = self._side(game, entry_team)
                if side == "unknown":
                    unassigned_games.add(game.game_id)
                selected_games.append((game, entry_team))
        grouped: dict[tuple[str, Literal["blue", "red", "unknown"]], list[_ScoutingGame]] = defaultdict(list)
        for game, entry_team in selected_games:
            grouped[(entry_team, self._side(game, entry_team))].append(game)
        rows: list[SidePerformanceRow] = []
        for (entry_team, side_key), side_games in grouped.items():
            wins = sum(1 for game in side_games if self._won(game, entry_team))
            rows.append(
                SidePerformanceRow(
                    team_id=entry_team,
                    team_name=self._team_name(entry_team),
                    side=side_key,
                    game_count=len(side_games),
                    wins=wins,
                    losses=len(side_games) - wins,
                    win_rate=self._rate(wins, len(side_games)),
                )
            )
        side_order = {"blue": 0, "red": 1, "unknown": 2}
        if sort == "label_asc":
            rows.sort(key=lambda row: (row.team_name, side_order[row.side], row.team_id))
        else:
            rows.sort(
                key=lambda row: (
                    row.game_count,
                    row.team_name,
                    side_order[row.side],
                    row.team_id,
                ),
                reverse=sort == "count_desc",
            )
        sample, references, truncated = self._scouting_sample(team=team, patch=patch, opponent=opponent)
        return ScoutingRun(
            result=SidePerformanceResult(
                kind="lol.side.performance",
                rows=rows,
                unassigned_game_count=len(unassigned_games),
                sample=sample,
            ),
            source_references=references,
            source_references_truncated=truncated,
        )

    def patch_intelligence(
        self,
        *,
        team: str | None,
        patch: str | None,
        comparison_patch: str | None,
        sort: SortOrder,
    ) -> ScoutingRun:
        current_entries = self._team_entries(self._scouting_entries(patch), team)
        comparison_entries = (
            [] if comparison_patch is None else self._team_entries(self._scouting_entries(comparison_patch), team)
        )
        current_games = self._team_games(self._scouting_games(patch), team)
        comparison_games = (
            [] if comparison_patch is None else self._team_games(self._scouting_games(comparison_patch), team)
        )

        def champion_counts(entries: list[_ScoutingEntry]) -> dict[tuple[str, str], int]:
            games_by_key: dict[tuple[str, str], set[str]] = defaultdict(set)
            for entry in entries:
                games_by_key[(entry.team_id, entry.champion_id)].add(entry.game_id)
            return {key: len(game_ids) for key, game_ids in games_by_key.items()}

        current_counts = champion_counts(current_entries)
        comparison_counts = champion_counts(comparison_entries)
        champion_rows: list[ChampionPatchChangeRow] = []
        for team_id, champion_id in sorted(set(current_counts) | set(comparison_counts)):
            current_count = current_counts.get((team_id, champion_id), 0)
            comparison_count = comparison_counts.get((team_id, champion_id), 0)
            champion_rows.append(
                ChampionPatchChangeRow(
                    team_id=team_id,
                    team_name=self._team_name(team_id),
                    champion_id=champion_id,
                    champion_name=self._champion_name(champion_id),
                    current_count=current_count,
                    comparison_count=comparison_count,
                    delta=current_count - comparison_count,
                    usage_change=((current_count - comparison_count) / comparison_count if comparison_count else None),
                )
            )
        champion_rows = self._sorted_count_rows(
            champion_rows,
            count=lambda row: abs(row.delta),
            label=lambda row: (row.team_name, row.champion_name, row.team_id, row.champion_id),
            sort=sort,
        )
        if sort == "label_asc":
            champion_rows.sort(key=lambda row: (row.team_name, row.champion_name, row.team_id, row.champion_id))

        def team_pools(entries: list[_ScoutingEntry], games: list[_ScoutingGame]) -> dict[str, tuple[set[str], int]]:
            champions_by_team: dict[str, set[str]] = defaultdict(set)
            for entry in entries:
                champions_by_team[entry.team_id].add(entry.champion_id)
            games_by_team: dict[str, set[str]] = defaultdict(set)
            for game in games:
                for participant in self._game_participants(game):
                    games_by_team[participant].add(game.game_id)
            return {
                team_id: (champions_by_team.get(team_id, set()), len(games_by_team.get(team_id, set())))
                for team_id in set(champions_by_team) | set(games_by_team)
            }

        current_pools = team_pools(current_entries, current_games)
        comparison_pools = team_pools(comparison_entries, comparison_games)
        pool_rows: list[TeamPoolPatchChangeRow] = []
        for team_id in sorted(set(current_pools) | set(comparison_pools)):
            current_champions, current_observed = current_pools.get(team_id, (set(), 0))
            comparison_champions, comparison_observed = comparison_pools.get(team_id, (set(), 0))
            added = sorted(current_champions - comparison_champions)
            removed = sorted(comparison_champions - current_champions)
            pool_rows.append(
                TeamPoolPatchChangeRow(
                    team_id=team_id,
                    team_name=self._team_name(team_id),
                    current_distinct_champions=len(current_champions),
                    comparison_distinct_champions=len(comparison_champions),
                    added_champion_ids=added,
                    added_champion_names=[self._champion_name(item) for item in added],
                    removed_champion_ids=removed,
                    removed_champion_names=[self._champion_name(item) for item in removed],
                    current_observed_games=current_observed,
                    comparison_observed_games=comparison_observed,
                )
            )
        pool_rows.sort(key=lambda row: (row.team_name, row.team_id))

        def compositions(entries: list[_ScoutingEntry]) -> dict[tuple[str, tuple[str, ...]], int]:
            by_game_team: dict[tuple[str, str], set[str]] = defaultdict(set)
            for entry in entries:
                by_game_team[(entry.game_id, entry.team_id)].add(entry.champion_id)
            counts: dict[tuple[str, tuple[str, ...]], int] = {}
            for (_game_id, entry_team), champion_ids in by_game_team.items():
                if len(champion_ids) == 5:
                    key = (entry_team, tuple(sorted(champion_ids)))
                    counts[key] = counts.get(key, 0) + 1
            return counts

        current_compositions = compositions(current_entries)
        comparison_compositions = compositions(comparison_entries)
        composition_rows: list[CompositionPatchChangeRow] = []
        for team_id, champion_ids in sorted(set(current_compositions) | set(comparison_compositions)):
            current_count = current_compositions.get((team_id, champion_ids), 0)
            comparison_count = comparison_compositions.get((team_id, champion_ids), 0)
            composition_rows.append(
                CompositionPatchChangeRow(
                    team_id=team_id,
                    team_name=self._team_name(team_id),
                    champion_ids=list(champion_ids),
                    champion_names=[self._champion_name(item) for item in champion_ids],
                    current_count=current_count,
                    comparison_count=comparison_count,
                    delta=current_count - comparison_count,
                )
            )
        composition_rows.sort(key=lambda row: (row.team_name, row.champion_names, row.team_id))

        def performances(games: list[_ScoutingGame]) -> dict[str, tuple[int, int, int]]:
            by_team: dict[str, list[_ScoutingGame]] = defaultdict(list)
            for game in games:
                for participant in self._game_participants(game):
                    by_team[participant].append(game)
            return {
                team_id: (
                    len(team_games),
                    sum(1 for game in team_games if self._won(game, team_id)),
                    sum(1 for game in team_games if not self._won(game, team_id)),
                )
                for team_id, team_games in by_team.items()
            }

        current_performance = performances(current_games)
        comparison_performance = performances(comparison_games)
        performance_rows: list[PerformancePatchChangeRow] = []
        for team_id in sorted(set(current_performance) | set(comparison_performance)):
            current_games_count, current_wins, current_losses = current_performance.get(team_id, (0, 0, 0))
            comparison_games_count, comparison_wins, comparison_losses = comparison_performance.get(team_id, (0, 0, 0))
            current_rate = self._rate(current_wins, current_games_count) if current_games_count else None
            comparison_rate = self._rate(comparison_wins, comparison_games_count) if comparison_games_count else None
            performance_rows.append(
                PerformancePatchChangeRow(
                    team_id=team_id,
                    team_name=self._team_name(team_id),
                    current_game_count=current_games_count,
                    current_wins=current_wins,
                    current_losses=current_losses,
                    current_win_rate=current_rate,
                    comparison_game_count=comparison_games_count,
                    comparison_wins=comparison_wins,
                    comparison_losses=comparison_losses,
                    comparison_win_rate=comparison_rate,
                    win_rate_delta=(
                        current_rate - comparison_rate
                        if current_rate is not None and comparison_rate is not None
                        else None
                    ),
                )
            )
        performance_rows.sort(key=lambda row: (row.team_name, row.team_id))
        sample, references, truncated = self._scouting_sample(team=team, patch=patch)
        return ScoutingRun(
            result=PatchIntelligenceResult(
                kind="lol.patch.intelligence",
                current_patch=patch,
                comparison_patch=comparison_patch,
                rows=champion_rows,
                team_pool_changes=pool_rows,
                composition_changes=composition_rows,
                performance_changes=performance_rows,
                sample=sample,
            ),
            source_references=references,
            source_references_truncated=truncated,
        )

    def champion_pool_overlap(
        self,
        *,
        team: str | None,
        comparison_team: str | None,
        player: str | None,
        comparison_player: str | None,
        patch: str | None,
        sort: SortOrder,
    ) -> ScoutingRun:
        player_mode = player is not None or comparison_player is not None
        entries = self._scouting_entries(patch)
        if player_mode:
            entries = self._team_entries(entries, team)
            if player is None:
                player, comparison_player = comparison_player, None
            selected = [item for item in (player, comparison_player) if item is not None]
            entries = [entry for entry in entries if entry.player_id in selected]
            primary_key = player
            comparison_key = comparison_player

            def player_label(player_id: str) -> str:
                player_team = next(
                    (entry.team_id for entry in entries if entry.player_id == player_id),
                    team or "",
                )
                return self._player_name(player_id, player_team)

            primary_label = player_label(player) if player else "No player selected"
            comparison_label = player_label(comparison_player) if comparison_player else "No comparison selected"
            mode: Literal["team", "player"] = "player"
        else:
            if team is None and comparison_team is not None:
                team, comparison_team = comparison_team, None
            primary_key = team
            comparison_key = comparison_team
            primary_label = self._team_name(team) if team else "No team selected"
            comparison_label = self._team_name(comparison_team) if comparison_team else "No comparison selected"
            mode = "team"

        by_owner: dict[str, set[str]] = defaultdict(set)
        for entry in entries:
            owner = entry.player_id if player_mode else entry.team_id
            by_owner[owner].add(entry.champion_id)
        primary_champions = by_owner.get(primary_key, set()) if primary_key is not None else set()
        comparison_champions = by_owner.get(comparison_key, set()) if comparison_key is not None else set()
        rows = [
            ChampionPoolOverlapRow(
                champion_id=champion_id,
                champion_name=self._champion_name(champion_id),
                primary_observed_game_count=sum(
                    1
                    for entry in entries
                    if entry.champion_id == champion_id
                    and (entry.player_id if player_mode else entry.team_id) == primary_key
                ),
                comparison_observed_game_count=sum(
                    1
                    for entry in entries
                    if entry.champion_id == champion_id
                    and (entry.player_id if player_mode else entry.team_id) == comparison_key
                ),
                in_primary=champion_id in primary_champions,
                in_comparison=champion_id in comparison_champions,
                shared=champion_id in primary_champions and champion_id in comparison_champions,
            )
            for champion_id in sorted(primary_champions | comparison_champions)
        ]
        rows = self._sorted_count_rows(
            rows,
            count=lambda row: max(row.primary_observed_game_count, row.comparison_observed_game_count),
            label=lambda row: (row.champion_name, row.champion_id),
            sort=sort,
        )
        shared_count = len(primary_champions & comparison_champions)
        denominator = min(len(primary_champions), len(comparison_champions))
        sample, references, truncated = self._scouting_sample(team=team, patch=patch)
        return ScoutingRun(
            result=ChampionPoolOverlapResult(
                kind="lol.champion-pool.overlap",
                mode=mode,
                primary_label=primary_label,
                comparison_label=comparison_label,
                rows=rows,
                primary_champion_count=len(primary_champions),
                comparison_champion_count=len(comparison_champions),
                shared_champion_count=shared_count,
                primary_exclusive_count=len(primary_champions - comparison_champions),
                comparison_exclusive_count=len(comparison_champions - primary_champions),
                overlap_coefficient=shared_count / denominator if denominator else None,
                sample=sample,
            ),
            source_references=references,
            source_references_truncated=truncated,
        )


@dataclass(frozen=True)
class _ScoutingGame:
    game_id: str
    series_id: str
    patch: str
    played_on: str
    blue_team_id: str
    red_team_id: str
    winner_team_id: str
    source_ref: str


@dataclass(frozen=True)
class _ScoutingEntry:
    game_id: str
    team_id: str
    player_id: str
    champion_id: str
    source_ref: str


_SCOUTING_GAMES = RegisteredQuery(
    "lol.scouting.eligible-games.v1",
    """
    SELECT game_id, series_id, patch, played_on, blue_team_id, red_team_id, winner_team_id, source_ref
    FROM usage_games
    WHERE eligible AND (CAST($patch AS VARCHAR) IS NULL OR patch = CAST($patch AS VARCHAR))
    ORDER BY played_on, game_id
    """,
)

_SCOUTING_ENTRIES = RegisteredQuery(
    "lol.scouting.eligible-entries.v1",
    """
    SELECT e.game_id, e.team_id, e.player_id, e.champion_id, e.source_ref
    FROM usage_entries e
    JOIN usage_games g ON g.game_id = e.game_id
    WHERE g.eligible AND (CAST($patch AS VARCHAR) IS NULL OR g.patch = CAST($patch AS VARCHAR))
    ORDER BY e.game_id, e.team_id, e.player_id, e.champion_id
    """,
)

_SCOUTING_PLAYER_OPTIONS = RegisteredQuery(
    "lol.scouting.player-options.v1",
    """
    SELECT DISTINCT e.player_id, e.team_id, t.name
    FROM usage_entries e
    JOIN usage_games g ON g.game_id = e.game_id
    JOIN usage_teams t ON t.team_id = e.team_id
    WHERE g.eligible
    ORDER BY t.name, e.player_id, e.team_id
    """,
)
