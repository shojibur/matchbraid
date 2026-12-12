"""Metadata-only champion usage analytics on the existing DuckDB boundary.

The metric counts distinct eligible completed games with a validated roster assignment for each
team and champion. It does not read event feeds, infer draft picks/bans, or calculate proficiency.
"""

from __future__ import annotations

from dataclasses import dataclass

from matchbraid.analytics.lol_draft import (
    ChampionUsageResult,
    ChampionUsageRun,
    DraftDataset,
    FilterOption,
    Game,
    RosterEntry,
    SortOrder,
    TeamChampionUsageRow,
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
_USAGE_COUNTS = RegisteredQuery(
    "lol.metadata.usage-counts.v1",
    f"""
    SELECT e.team_id, t.name, e.champion_id, c.name, count(DISTINCT e.game_id) AS observed_games
    FROM usage_entries e
    JOIN usage_games g ON g.game_id = e.game_id
    JOIN usage_teams t ON t.team_id = e.team_id
    JOIN usage_champions c ON c.champion_id = e.champion_id
    WHERE g.eligible AND {_USAGE_SCOPE}
      AND (CAST($team AS VARCHAR) IS NULL OR e.team_id = CAST($team AS VARCHAR))
    GROUP BY e.team_id, t.name, e.champion_id, c.name
    """,  # noqa: S608 - fixed text; only bound parameters vary
)
_USAGE_SCOPE_COUNTS = RegisteredQuery(
    "lol.metadata.scope-counts.v1",
    f"""
    SELECT g.exclusion_reason, count(*) AS games, sum(g.duplicates_ignored) AS ignored
    FROM usage_games g
    WHERE {_USAGE_SCOPE} AND {_USAGE_TEAM_SCOPE}
    GROUP BY g.exclusion_reason
    """,  # noqa: S608
)
_USAGE_ELIGIBLE_BOUNDARIES = RegisteredQuery(
    "lol.metadata.eligible-boundaries.v1",
    f"""
    SELECT count(DISTINCT g.series_id), min(g.played_on), max(g.played_on),
           list(DISTINCT g.patch ORDER BY g.patch)
    FROM usage_games g
    WHERE g.exclusion_reason IS NULL AND {_USAGE_SCOPE} AND {_USAGE_TEAM_SCOPE}
    """,  # noqa: S608
)
_USAGE_OBSERVATION_COUNT = RegisteredQuery(
    "lol.metadata.observation-count.v1",
    f"""
    SELECT count(DISTINCT e.game_id || '|' || e.team_id || '|' || e.champion_id)
    FROM usage_entries e
    JOIN usage_games g ON g.game_id = e.game_id
    WHERE g.eligible AND {_USAGE_SCOPE}
      AND (CAST($team AS VARCHAR) IS NULL OR e.team_id = CAST($team AS VARCHAR))
    """,  # noqa: S608
)
_USAGE_SOURCE_REFERENCES = RegisteredQuery(
    "lol.metadata.source-references.v1",
    f"""
    SELECT g.source_ref, g.exclusion_reason
    FROM usage_games g
    WHERE {_USAGE_SCOPE} AND {_USAGE_TEAM_SCOPE}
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
        return {"team": teams, "patch": patches}

    def observed_usage(
        self,
        *,
        team: str | None,
        patch: str | None,
        sort: SortOrder,
    ) -> ChampionUsageRun:
        parameters = {"team": team, "patch": patch}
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
