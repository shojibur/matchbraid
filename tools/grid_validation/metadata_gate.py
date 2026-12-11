"""Metadata-only LoL eligibility gate and champion-usage reconstruction.

This module reads only documented CSV metadata. It never opens compressed event feeds, never
infers bans or draft order, and never changes the independent draft-event validation gate.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from .metadata import _parse_bool, _positive_int, _safe_csv_rows, _text
from .paths import DataPaths, UtilityError

METADATA_FORMAT = "matchbraid-metadata-safe-diagnostic-v1"
METADATA_ALLOWED_CATEGORIES = frozenset(
    {
        "metadata_schema_unresolved",
        "metadata_encoding_unresolved",
        "metadata_parse_failed",
        "metadata_read_failed",
        "metadata_title_unresolved",
        "metadata_series_join_unresolved",
        "metadata_duplicate_series_reference",
        "metadata_duplicate_team_reference",
        "metadata_duplicate_champion_reference",
        "metadata_champion_reference_unresolved",
        "metadata_duplicate_game_reference",
        "metadata_game_identity_unresolved",
        "metadata_game_not_finished",
        "metadata_session_invalid",
        "metadata_session_consistency_unresolved",
        "metadata_session_identity_unresolved",
        "metadata_winner_unresolved",
        "metadata_team_identity_unresolved",
        "metadata_team_reference_unresolved",
        "metadata_roster_join_unresolved",
        "metadata_roster_session_mismatch",
        "metadata_roster_game_number_mismatch",
        "metadata_roster_team_not_in_game",
        "metadata_roster_player_identity_unresolved",
        "metadata_roster_champion_unresolved",
        "metadata_participation_status_unresolved",
        "metadata_roster_incomplete",
        "metadata_roster_champion_repeated",
        "metadata_roster_conflicting_duplicate",
        "metadata_duplicate_roster_rows_ignored",
        "metadata_eligibility_policy_unreviewed",
        "metadata_no_eligible_games",
    }
)
BLOCKING_CATEGORIES = frozenset(
    {
        "metadata_schema_unresolved",
        "metadata_encoding_unresolved",
        "metadata_parse_failed",
        "metadata_read_failed",
        "metadata_title_unresolved",
        "metadata_series_join_unresolved",
        "metadata_duplicate_series_reference",
        "metadata_duplicate_team_reference",
        "metadata_duplicate_champion_reference",
        "metadata_champion_reference_unresolved",
        "metadata_duplicate_game_reference",
        "metadata_game_identity_unresolved",
        "metadata_team_identity_unresolved",
        "metadata_team_reference_unresolved",
        "metadata_roster_join_unresolved",
        "metadata_roster_session_mismatch",
        "metadata_roster_game_number_mismatch",
        "metadata_roster_team_not_in_game",
        "metadata_roster_player_identity_unresolved",
        "metadata_roster_champion_unresolved",
        "metadata_participation_status_unresolved",
        "metadata_roster_conflicting_duplicate",
    }
)


@dataclass(frozen=True)
class MetadataEligibilityPolicy:
    policy_version: str = "lol-metadata-usage-v1"
    participating_statuses: frozenset[str] = frozenset({"active"})
    non_participating_statuses: frozenset[str] = frozenset({"inactive"})
    required_active_players_per_team: int = 5
    reviewed: bool = False


DEFAULT_METADATA_POLICY = MetadataEligibilityPolicy()


@dataclass(frozen=True)
class MetadataIssue:
    category: str
    severity: str
    reference: str | None = None


@dataclass(frozen=True)
class MetadataGame:
    series_id: str
    game_id: str
    game_number: int | None
    session_id: str | None
    session_valid: bool | None
    finished: bool | None
    winner_team_id: str | None
    team_ids: tuple[str, ...]
    team_names: dict[str, str]
    team_sides: dict[str, str]
    patch: str | None
    started_at: str | None


@dataclass(frozen=True)
class MetadataRosterRow:
    series_id: str
    game_id: str
    game_number: int | None
    session_id: str | None
    team_id: str
    player_id: str
    character_id: str
    status: str | None


@dataclass(frozen=True)
class UsageRecord:
    game_id: str
    team_id: str
    player_id: str
    champion_id: str


@dataclass
class MetadataGateResult:
    status: str
    schema_status: str
    issues: list[MetadataIssue] = field(default_factory=list)
    observations: list[MetadataIssue] = field(default_factory=list)
    teams: dict[str, str] = field(default_factory=dict)
    champions: dict[str, str] = field(default_factory=dict)
    eligible_games: list[MetadataGame] = field(default_factory=list)
    usage_records: list[UsageRecord] = field(default_factory=list)
    metadata_digests: dict[str, str] = field(default_factory=dict)
    row_counts: dict[str, int] = field(default_factory=dict)

    @property
    def diagnostic_categories(self) -> tuple[str, ...]:
        return tuple(sorted({issue.category for issue in (*self.issues, *self.observations)}))

    def to_report(self) -> dict[str, Any]:
        return {
            "format": "matchbraid-metadata-restricted-v1",
            "status": self.status,
            "schema_status": self.schema_status,
            "metadata_digests": self.metadata_digests,
            "row_counts": self.row_counts,
            "issues": [
                {"category": issue.category, "severity": issue.severity, "reference": issue.reference}
                for issue in self.issues
            ],
            "observations": [
                {"category": issue.category, "severity": issue.severity, "reference": issue.reference}
                for issue in self.observations
            ],
            "eligible_games": [
                {
                    "series_id": game.series_id,
                    "game_id": game.game_id,
                    "game_number": game.game_number,
                    "session_id": game.session_id,
                    "team_ids": list(game.team_ids),
                    "team_sides": dict(game.team_sides),
                    "winner_team_id": game.winner_team_id,
                    "patch": game.patch,
                    "started_at": game.started_at,
                }
                for game in self.eligible_games
            ],
            "usage_records": [
                {
                    "game_id": record.game_id,
                    "team_id": record.team_id,
                    "player_id": record.player_id,
                    "champion_id": record.champion_id,
                }
                for record in self.usage_records
            ],
        }


def _issue(category: str, reference: str | None = None, *, blocking: bool = True) -> MetadataIssue:
    return MetadataIssue(category, "error" if blocking else "warning", reference)


def _rows(
    path: Path,
    required: set[str],
    *,
    max_bytes: int,
    category: str,
    result: MetadataGateResult,
) -> list[dict[str, str]]:
    try:
        rows, digest = _safe_csv_rows(path, required, max_bytes)
    except UtilityError as exc:
        mapped = (
            category
            if exc.category == "metadata_schema_unresolved"
            else exc.category
            if exc.category in METADATA_ALLOWED_CATEGORIES
            else "metadata_read_failed"
        )
        result.issues.append(_issue(mapped))
        result.schema_status = "incompatible"
        return []
    result.metadata_digests[path.name] = digest
    return rows


def _lol_rows(rows: list[dict[str, str]], result: MetadataGateResult) -> list[dict[str, str]]:
    selected: list[dict[str, str]] = []
    for row in rows:
        title = _text(row.get("title"))
        if title == "val":
            continue
        if title != "lol":
            result.issues.append(_issue("metadata_title_unresolved"))
            continue
        selected.append(row)
    return selected


def load_and_validate_metadata(
    paths: DataPaths,
    *,
    max_metadata_bytes: int = 64 * 1024 * 1024,
    policy: MetadataEligibilityPolicy = DEFAULT_METADATA_POLICY,
) -> MetadataGateResult:
    result = MetadataGateResult(status="unresolved", schema_status="compatible")
    series_rows = _rows(
        paths.lol_dir / "series.csv",
        {"series_id"},
        max_bytes=max_metadata_bytes,
        category="metadata_schema_unresolved",
        result=result,
    )
    team_rows = _lol_rows(
        _rows(
            paths.metadata_dir / "teams.csv",
            {"title", "team_id", "name"},
            max_bytes=max_metadata_bytes,
            category="metadata_schema_unresolved",
            result=result,
        ),
        result,
    )
    character_rows = _lol_rows(
        _rows(
            paths.metadata_dir / "characters.csv",
            {"title", "character_id", "name"},
            max_bytes=max_metadata_bytes,
            category="metadata_schema_unresolved",
            result=result,
        ),
        result,
    )
    game_rows = _lol_rows(
        _rows(
            paths.metadata_dir / "games.csv",
            {
                "title",
                "series_id",
                "game_id",
                "game_number",
                "finished",
                "session",
                "session_valid",
                "winner_team_id",
                "team1_id",
                "team2_id",
            },
            max_bytes=max_metadata_bytes,
            category="metadata_schema_unresolved",
            result=result,
        ),
        result,
    )
    roster_rows = _lol_rows(
        _rows(
            paths.metadata_dir / "rosters.csv",
            {
                "title",
                "series_id",
                "game_id",
                "game_number",
                "team_id",
                "player_id",
                "character_id",
                "participation_status",
                "session",
            },
            max_bytes=max_metadata_bytes,
            category="metadata_schema_unresolved",
            result=result,
        ),
        result,
    )
    result.row_counts = {
        "series": len(series_rows),
        "teams": len(team_rows),
        "characters": len(character_rows),
        "games": len(game_rows),
        "rosters": len(roster_rows),
    }
    if result.schema_status != "compatible":
        result.status = "failed"
        return result

    series_ids: set[str] = set()
    for row in series_rows:
        series_id = _text(row.get("series_id"))
        if not series_id:
            result.issues.append(_issue("metadata_series_join_unresolved"))
        elif series_id in series_ids:
            result.issues.append(_issue("metadata_duplicate_series_reference", series_id))
        else:
            series_ids.add(series_id)

    for row in team_rows:
        team_id = _text(row.get("team_id"))
        name = _text(row.get("name"))
        if not team_id or not name:
            result.issues.append(_issue("metadata_team_identity_unresolved"))
        elif team_id in result.teams:
            result.issues.append(_issue("metadata_duplicate_team_reference", team_id))
        else:
            result.teams[team_id] = name

    for row in character_rows:
        champion_id = _text(row.get("character_id"))
        name = _text(row.get("name"))
        if not champion_id or not name:
            result.issues.append(_issue("metadata_champion_reference_unresolved"))
        elif champion_id in result.champions:
            result.issues.append(_issue("metadata_duplicate_champion_reference", champion_id))
        else:
            result.champions[champion_id] = name

    games: dict[str, MetadataGame] = {}
    for row in game_rows:
        series_id = _text(row.get("series_id"))
        game_id = _text(row.get("game_id"))
        if not series_id or not game_id:
            result.issues.append(_issue("metadata_game_identity_unresolved"))
            continue
        if game_id in games:
            result.issues.append(_issue("metadata_duplicate_game_reference", game_id))
            continue
        team_ids = tuple(
            dict.fromkeys(
                team_id
                for team_id in (_text(row.get("team1_id")), _text(row.get("team2_id"))) if team_id
            )
        )
        team_names = {
            team_id: name
            for team_id, name in (
                (_text(row.get("team1_id")), _text(row.get("team1_name"))),
                (_text(row.get("team2_id")), _text(row.get("team2_name"))),
            )
            if team_id and name
        }
        team_sides = {
            team_id: side
            for team_id, side in (
                (_text(row.get("team1_id")), _text(row.get("team1_side"))),
                (_text(row.get("team2_id")), _text(row.get("team2_side"))),
            )
            if team_id and side
        }
        games[game_id] = MetadataGame(
            series_id=series_id,
            game_id=game_id,
            game_number=_positive_int(row.get("game_number")),
            session_id=_text(row.get("session")),
            session_valid=_parse_bool(row.get("session_valid")),
            finished=_parse_bool(row.get("finished")),
            winner_team_id=_text(row.get("winner_team_id")),
            team_ids=team_ids,
            team_names=team_names,
            team_sides=team_sides,
            patch=_text(row.get("patch")),
            started_at=_text(row.get("started_at")),
        )

    session_validity: dict[tuple[str, str], set[bool | None]] = {}
    for game in games.values():
        if game.session_id:
            session_validity.setdefault((game.series_id, game.session_id), set()).add(game.session_valid)
    inconsistent_sessions = {
        key for key, values in session_validity.items() if len(values) > 1
    }
    inconsistent_game_ids = {
        game.game_id
        for game in games.values()
        if game.session_id and (game.series_id, game.session_id) in inconsistent_sessions
    }
    for game_id in sorted(inconsistent_game_ids):
        result.issues.append(_issue("metadata_session_consistency_unresolved", game_id))

    rosters: list[MetadataRosterRow] = []
    for row in roster_rows:
        series_id = _text(row.get("series_id"))
        game_id = _text(row.get("game_id"))
        team_id = _text(row.get("team_id"))
        player_id = _text(row.get("player_id"))
        champion_id = _text(row.get("character_id"))
        if not series_id or not game_id or not team_id or not player_id:
            result.issues.append(_issue("metadata_roster_join_unresolved", game_id))
            continue
        rosters.append(
            MetadataRosterRow(
                series_id=series_id,
                game_id=game_id,
                game_number=_positive_int(row.get("game_number")),
                session_id=_text(row.get("session")),
                team_id=team_id,
                player_id=player_id,
                character_id=champion_id,
                status=_text(row.get("participation_status")),
            )
        )

    rosters_by_game: dict[str, list[MetadataRosterRow]] = {}
    for roster in rosters:
        game = games.get(roster.game_id)
        if game is None or game.series_id != roster.series_id:
            result.issues.append(_issue("metadata_roster_join_unresolved", roster.game_id))
            continue
        rosters_by_game.setdefault(roster.game_id, []).append(roster)

    eligible_games: list[MetadataGame] = []
    usage_records: list[UsageRecord] = []
    for game_id, game in sorted(games.items()):
        blocking: list[MetadataIssue] = []
        if game.series_id not in series_ids:
            blocking.append(_issue("metadata_series_join_unresolved", game_id))
        if game.game_number is None:
            blocking.append(_issue("metadata_game_identity_unresolved", game_id))
        if game.session_id is None or game.session_id == "":
            blocking.append(_issue("metadata_session_identity_unresolved", game_id))
        if game.finished is None:
            blocking.append(_issue("metadata_game_identity_unresolved", game_id))
        elif game.finished is not True:
            blocking.append(_issue("metadata_game_not_finished", game_id))
        if game.session_valid is None:
            blocking.append(_issue("metadata_session_identity_unresolved", game_id))
        elif game.session_valid is not True:
            blocking.append(_issue("metadata_session_invalid", game_id))
        if game_id in inconsistent_game_ids:
            blocking.append(_issue("metadata_session_consistency_unresolved", game_id))
        if len(game.team_ids) != 2:
            blocking.append(_issue("metadata_team_identity_unresolved", game_id))
        if any(team_id not in result.teams for team_id in game.team_ids):
            blocking.append(_issue("metadata_team_reference_unresolved", game_id))
        if game.winner_team_id not in game.team_ids:
            blocking.append(_issue("metadata_winner_unresolved", game_id))

        game_rosters = rosters_by_game.get(game_id, [])
        if not game_rosters:
            blocking.append(_issue("metadata_roster_incomplete", game_id))
        seen_roster_rows: set[tuple[object, ...]] = set()
        active_by_team: dict[str, set[str]] = {team_id: set() for team_id in game.team_ids}
        active_champions: dict[str, set[str]] = {team_id: set() for team_id in game.team_ids}
        active_assignments: dict[tuple[str, str], str] = {}
        active_player_teams: dict[str, set[str]] = {}
        for roster in game_rosters:
            row_key = (
                roster.series_id,
                roster.game_id,
                roster.session_id,
                roster.team_id,
                roster.player_id,
                roster.character_id,
                roster.status,
            )
            if row_key in seen_roster_rows:
                result.observations.append(_issue("metadata_duplicate_roster_rows_ignored", game_id, blocking=False))
                continue
            seen_roster_rows.add(row_key)
            known_statuses = policy.participating_statuses | policy.non_participating_statuses
            if roster.status not in known_statuses:
                blocking.append(_issue("metadata_participation_status_unresolved", game_id))
                continue
            if roster.status not in policy.participating_statuses:
                continue
            if roster.session_id != game.session_id:
                blocking.append(_issue("metadata_roster_session_mismatch", game_id))
                continue
            if roster.game_number != game.game_number:
                blocking.append(_issue("metadata_roster_game_number_mismatch", game_id))
                continue
            if roster.team_id not in game.team_ids:
                blocking.append(_issue("metadata_roster_team_not_in_game", game_id))
                continue
            if not roster.character_id or roster.character_id not in result.champions:
                blocking.append(_issue("metadata_roster_champion_unresolved", game_id))
                continue
            if roster.player_id in active_by_team[roster.team_id]:
                blocking.append(_issue("metadata_roster_conflicting_duplicate", game_id))
                continue
            active_by_team[roster.team_id].add(roster.player_id)
            active_champions[roster.team_id].add(roster.character_id)
            active_assignments[(roster.team_id, roster.player_id)] = roster.character_id
            active_player_teams.setdefault(roster.player_id, set()).add(roster.team_id)

        for team_id in game.team_ids:
            if len(active_by_team.get(team_id, set())) != policy.required_active_players_per_team:
                blocking.append(_issue("metadata_roster_incomplete", game_id))
        for player_id, teams in active_player_teams.items():
            if len(teams) > 1:
                blocking.append(_issue("metadata_roster_conflicting_duplicate", game_id))
        for team_id, champions in active_champions.items():
            if len(champions) != len(active_by_team.get(team_id, set())):
                blocking.append(_issue("metadata_roster_champion_repeated", game_id))

        if blocking:
            result.issues.extend(blocking)
            continue
        eligible_games.append(game)
        for (team_id, player_id), champion_id in sorted(active_assignments.items()):
            usage_records.append(
                UsageRecord(
                    game_id=game_id,
                    team_id=team_id,
                    player_id=player_id,
                    champion_id=champion_id,
                )
            )

    if not eligible_games:
        result.observations.append(_issue("metadata_no_eligible_games", blocking=False))
    if not policy.reviewed:
        result.observations.append(_issue("metadata_eligibility_policy_unreviewed", blocking=False))
    result.eligible_games = eligible_games
    result.usage_records = usage_records
    has_blocking = any(issue.severity == "error" for issue in result.issues)
    result.status = "failed" if has_blocking and not eligible_games else "needs_review"
    if not result.issues and not result.observations and eligible_games and policy.reviewed:
        result.status = "passed"
    return result


def safe_metadata_summary(
    result: MetadataGateResult,
    *,
    storage_status: str = "within_limits",
    processing_status: str = "completed",
    restricted_report_written: bool = False,
) -> dict[str, Any]:
    categories = [
        category for category in result.diagnostic_categories if category in METADATA_ALLOWED_CATEGORIES
    ]
    return {
        "format": METADATA_FORMAT,
        "schema_compatibility": result.schema_status,
        "validation_status": result.status,
        "storage_status": storage_status,
        "processing_status": processing_status,
        "restricted_report_written": restricted_report_written,
        "diagnostic_categories": categories,
    }


def print_safe_metadata_summary(summary: dict[str, Any]) -> None:
    print(json.dumps(summary, sort_keys=True, separators=(",", ":")))