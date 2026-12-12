"""Metadata-only LoL eligibility gate and champion-usage reconstruction.

This module reads only documented CSV metadata. It never opens compressed event feeds, never
infers bans or draft order, and never changes the independent draft-event validation gate.
Dataset-level ambiguity blocks execution; reliably isolated game failures exclude only the
affected games; informational duplicate collapse is recorded without inflating counts.
"""

from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any

from .metadata import _parse_bool, _positive_int, _safe_csv_rows, _text
from .paths import DataPaths, UtilityError

METADATA_FORMAT = "matchbraid-metadata-safe-diagnostic-v1"
METADATA_GATE_VERSION = "metadata-usage-gate-v2"
ATTESTATION_FORMAT = "matchbraid-metadata-policy-attestation-v1"
_DATE_PREFIX = re.compile(r"^\d{4}-\d{2}-\d{2}(?:$|[T ])")
ATTESTATION_STATEMENT = (
    "I reviewed the restricted metadata validation report and approve the active/inactive "
    "participation and five-player roster-completeness policy for this exact source snapshot."
)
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
        "metadata_incomplete",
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
        "metadata_policy_attestation_required",
        "metadata_policy_attestation_invalid",
        "metadata_policy_attestation_verified",
        "metadata_no_eligible_games",
    }
)
OBSERVATION_CATEGORIES = frozenset(
    {
        "metadata_duplicate_roster_rows_ignored",
        "metadata_policy_attestation_required",
        "metadata_policy_attestation_verified",
        "metadata_no_eligible_games",
    }
)


@dataclass(frozen=True)
class MetadataEligibilityPolicy:
    policy_version: str = "lol-metadata-usage-v1"
    participating_statuses: frozenset[str] = frozenset({"active"})
    non_participating_statuses: frozenset[str] = frozenset({"inactive"})
    required_active_players_per_team: int = 5


DEFAULT_METADATA_POLICY = MetadataEligibilityPolicy()


@dataclass(frozen=True)
class MetadataPolicyAttestation:
    format: str
    policy_version: str
    metadata_digests: dict[str, str]
    reviewed_by: str
    reviewed_at: str
    statement: str


class MetadataAttestationError(ValueError):
    pass


@dataclass(frozen=True)
class MetadataIssue:
    category: str
    severity: str
    reference: str | None = None
    scope: str = "dataset"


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
    game_number: int | None


@dataclass
class MetadataGateResult:
    status: str
    schema_status: str
    issues: list[MetadataIssue] = field(default_factory=list)
    observations: list[MetadataIssue] = field(default_factory=list)
    teams: dict[str, str] = field(default_factory=dict)
    champions: dict[str, str] = field(default_factory=dict)
    scoped_games: list[MetadataGame] = field(default_factory=list)
    scoped_usage_records: list[UsageRecord] = field(default_factory=list)
    game_exclusions: dict[str, tuple[str, ...]] = field(default_factory=dict)
    eligible_games: list[MetadataGame] = field(default_factory=list)
    usage_records: list[UsageRecord] = field(default_factory=list)
    metadata_digests: dict[str, str] = field(default_factory=dict)
    row_counts: dict[str, int] = field(default_factory=dict)
    policy_version: str = DEFAULT_METADATA_POLICY.policy_version
    policy_reviewed: bool = False
    attestation_verified: bool = False
    attestation_digest: str | None = None
    coverage_status: str = "complete"

    @property
    def diagnostic_categories(self) -> tuple[str, ...]:
        return tuple(sorted({issue.category for issue in (*self.issues, *self.observations)}))

    @property
    def dataset_issues(self) -> tuple[MetadataIssue, ...]:
        return tuple(issue for issue in self.issues if issue.scope == "dataset")

    @property
    def excluded_games(self) -> list[MetadataGame]:
        return [game for game in self.scoped_games if game.game_id in self.game_exclusions]

    def to_report(self) -> dict[str, Any]:
        return {
            "format": "matchbraid-metadata-restricted-v1",
            "status": self.status,
            "schema_status": self.schema_status,
            "coverage_status": self.coverage_status,
            "gate_version": METADATA_GATE_VERSION,
            "policy_version": self.policy_version,
            "policy_reviewed": self.policy_reviewed,
            "attestation_verified": self.attestation_verified,
            "attestation_digest": self.attestation_digest,
            "metadata_digests": self.metadata_digests,
            "row_counts": self.row_counts,
            "issues": [
                {
                    "category": issue.category,
                    "severity": issue.severity,
                    "scope": issue.scope,
                    "reference": issue.reference,
                }
                for issue in self.issues
            ],
            "observations": [
                {
                    "category": issue.category,
                    "severity": issue.severity,
                    "scope": issue.scope,
                    "reference": issue.reference,
                }
                for issue in self.observations
            ],
            "scoped_games": [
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
                    "exclusion_reasons": list(self.game_exclusions.get(game.game_id, ())),
                }
                for game in self.scoped_games
            ],
            "eligible_game_ids": [game.game_id for game in self.eligible_games],
            "usage_records": [
                {
                    "game_id": record.game_id,
                    "game_number": record.game_number,
                    "team_id": record.team_id,
                    "player_id": record.player_id,
                    "champion_id": record.champion_id,
                }
                for record in self.scoped_usage_records
            ],
        }


def _issue(
    category: str,
    reference: str | None = None,
    *,
    scope: str = "dataset",
    severity: str | None = None,
) -> MetadataIssue:
    if severity is None:
        severity = "warning" if scope == "observation" else "error"
    return MetadataIssue(category, severity, reference, scope)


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


def _attestation_digest(attestation: MetadataPolicyAttestation) -> str:
    content = {
        "format": attestation.format,
        "policy_version": attestation.policy_version,
        "metadata_digests": attestation.metadata_digests,
        "reviewed_by": attestation.reviewed_by,
        "reviewed_at": attestation.reviewed_at,
        "statement": attestation.statement,
    }
    return "sha256:" + hashlib.sha256(
        json.dumps(content, sort_keys=True, separators=(",", ":")).encode("utf-8")
    ).hexdigest()


def make_attestation(
    result: MetadataGateResult,
    *,
    policy: MetadataEligibilityPolicy = DEFAULT_METADATA_POLICY,
    reviewed_by: str,
    reviewed_at: str,
) -> MetadataPolicyAttestation:
    """Create an attestation artifact after the owner has reviewed the restricted report."""
    return MetadataPolicyAttestation(
        format=ATTESTATION_FORMAT,
        policy_version=policy.policy_version,
        metadata_digests=dict(result.metadata_digests),
        reviewed_by=reviewed_by,
        reviewed_at=reviewed_at,
        statement=ATTESTATION_STATEMENT,
    )


def validate_attestation(
    attestation: MetadataPolicyAttestation,
    *,
    policy: MetadataEligibilityPolicy,
    metadata_digests: dict[str, str],
) -> bool:
    if attestation.format != ATTESTATION_FORMAT:
        return False
    if attestation.policy_version != policy.policy_version:
        return False
    if attestation.metadata_digests != metadata_digests:
        return False
    if not attestation.reviewed_by.strip() or not attestation.reviewed_at.strip():
        return False
    if attestation.statement != ATTESTATION_STATEMENT:
        return False
    try:
        datetime.fromisoformat(attestation.reviewed_at.replace("Z", "+00:00"))
    except ValueError:
        return False
    return True


def load_attestation(
    path: Path,
    *,
    project_root: Path,
    data_root: Path,
    policy: MetadataEligibilityPolicy,
    metadata_digests: dict[str, str],
) -> MetadataPolicyAttestation:
    candidate = path.expanduser()
    if candidate.is_symlink():
        raise MetadataAttestationError("attestation_unavailable")
    resolved = candidate.resolve()
    if not resolved.is_file():
        raise MetadataAttestationError("attestation_unavailable")
    if resolved.stat().st_size > 64 * 1024:
        raise MetadataAttestationError("attestation_too_large")
    if any(part.lower() in {".junie", ".air"} for part in resolved.parts):
        raise MetadataAttestationError("attestation_location_forbidden")
    for root in (project_root.resolve(), data_root.resolve()):
        if resolved == root or resolved.is_relative_to(root):
            raise MetadataAttestationError("attestation_location_forbidden")
    try:
        payload = json.loads(resolved.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise MetadataAttestationError("attestation_invalid") from exc
    expected = {
        "format",
        "policy_version",
        "metadata_digests",
        "reviewed_by",
        "reviewed_at",
        "statement",
    }
    if not isinstance(payload, dict) or set(payload) != expected:
        raise MetadataAttestationError("attestation_invalid")
    attestation = MetadataPolicyAttestation(
        format=str(payload["format"]),
        policy_version=str(payload["policy_version"]),
        metadata_digests={
            str(key): str(value) for key, value in dict(payload["metadata_digests"]).items()
        },
        reviewed_by=str(payload["reviewed_by"]),
        reviewed_at=str(payload["reviewed_at"]),
        statement=str(payload["statement"]),
    )
    if not validate_attestation(
        attestation, policy=policy, metadata_digests=metadata_digests
    ):
        raise MetadataAttestationError("attestation_invalid")
    return attestation


def apply_attestation(
    result: MetadataGateResult,
    *,
    policy: MetadataEligibilityPolicy = DEFAULT_METADATA_POLICY,
    attestation: MetadataPolicyAttestation | None,
) -> MetadataGateResult:
    result.policy_version = policy.policy_version
    result.observations = [
        issue
        for issue in result.observations
        if issue.category
        not in {
            "metadata_policy_attestation_required",
            "metadata_policy_attestation_verified",
            "metadata_policy_attestation_invalid",
        }
    ]
    if attestation is None:
        result.policy_reviewed = False
        result.attestation_verified = False
        result.observations.append(_issue("metadata_policy_attestation_required", scope="observation"))
        return result
    if not validate_attestation(
        attestation, policy=policy, metadata_digests=result.metadata_digests
    ):
        result.policy_reviewed = False
        result.attestation_verified = False
        result.issues.append(_issue("metadata_policy_attestation_invalid"))
        result.status = "failed"
        return result
    result.policy_reviewed = True
    result.attestation_verified = True
    result.attestation_digest = _attestation_digest(attestation)
    if result.status == "needs_review" and not result.dataset_issues and result.eligible_games:
        result.status = "passed"
    return result


def load_and_validate_metadata(
    paths: DataPaths,
    *,
    max_metadata_bytes: int = 64 * 1024 * 1024,
    policy: MetadataEligibilityPolicy = DEFAULT_METADATA_POLICY,
    attestation: MetadataPolicyAttestation | None = None,
) -> MetadataGateResult:
    result = MetadataGateResult(
        status="unresolved",
        schema_status="compatible",
        policy_version=policy.policy_version,
    )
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
    result.scoped_games = sorted(games.values(), key=lambda game: game.game_id)

    game_issues: dict[str, list[MetadataIssue]] = {game_id: [] for game_id in games}

    def exclude(game_id: str, category: str) -> None:
        game_issues.setdefault(game_id, []).append(_issue(category, game_id, scope="game"))

    session_validity: dict[tuple[str, str], set[bool | None]] = {}
    for game in games.values():
        if game.session_id:
            session_validity.setdefault((game.series_id, game.session_id), set()).add(game.session_valid)
    inconsistent_sessions = {
        key for key, values in session_validity.items() if len(values) > 1
    }
    for game in games.values():
        if game.session_id and (game.series_id, game.session_id) in inconsistent_sessions:
            exclude(game.game_id, "metadata_session_consistency_unresolved")

    rosters: list[MetadataRosterRow] = []
    for row in roster_rows:
        series_id = _text(row.get("series_id"))
        game_id = _text(row.get("game_id"))
        team_id = _text(row.get("team_id"))
        player_id = _text(row.get("player_id"))
        champion_id = _text(row.get("character_id"))
        if not game_id:
            result.issues.append(_issue("metadata_roster_join_unresolved"))
            continue
        if game_id not in games:
            result.issues.append(_issue("metadata_roster_join_unresolved", game_id))
            continue
        if not series_id or not team_id:
            exclude(game_id, "metadata_roster_join_unresolved")
            continue
        if series_id != games[game_id].series_id:
            exclude(game_id, "metadata_roster_join_unresolved")
            continue
        if not player_id:
            exclude(game_id, "metadata_roster_player_identity_unresolved")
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
        rosters_by_game.setdefault(roster.game_id, []).append(roster)

    all_assignments: dict[str, dict[tuple[str, str], tuple[str, int | None]]] = {}
    for game_id, game in sorted(games.items()):
        if game.series_id not in series_ids:
            exclude(game_id, "metadata_series_join_unresolved")
        if game.game_number is None:
            exclude(game_id, "metadata_game_identity_unresolved")
        if game.session_id is None or game.session_id == "":
            exclude(game_id, "metadata_session_identity_unresolved")
        if game.finished is None:
            exclude(game_id, "metadata_game_identity_unresolved")
        elif game.finished is not True:
            exclude(game_id, "metadata_game_not_finished")
        if game.session_valid is None:
            exclude(game_id, "metadata_session_identity_unresolved")
        elif game.session_valid is not True:
            exclude(game_id, "metadata_session_invalid")
        if len(game.team_ids) != 2:
            exclude(game_id, "metadata_team_identity_unresolved")
        if any(team_id not in result.teams for team_id in game.team_ids):
            exclude(game_id, "metadata_team_reference_unresolved")
        if game.winner_team_id not in game.team_ids:
            exclude(game_id, "metadata_winner_unresolved")
        if (
            not game.patch
            or not game.started_at
            or not _DATE_PREFIX.match(game.started_at)
        ):
            exclude(game_id, "metadata_incomplete")

        game_rosters = rosters_by_game.get(game_id, [])
        if not game_rosters:
            exclude(game_id, "metadata_roster_incomplete")
        seen_roster_rows: set[tuple[object, ...]] = set()
        active_by_team: dict[str, set[str]] = {team_id: set() for team_id in game.team_ids}
        active_champions: dict[str, set[str]] = {team_id: set() for team_id in game.team_ids}
        active_assignments: dict[tuple[str, str], tuple[str, int | None]] = {}
        active_player_teams: dict[str, set[str]] = {}
        for roster in game_rosters:
            row_key = (
                roster.series_id,
                roster.game_id,
                roster.game_number,
                roster.session_id,
                roster.team_id,
                roster.player_id,
                roster.character_id,
                roster.status,
            )
            if row_key in seen_roster_rows:
                result.observations.append(
                    _issue("metadata_duplicate_roster_rows_ignored", game_id, scope="observation")
                )
                continue
            seen_roster_rows.add(row_key)
            known_statuses = policy.participating_statuses | policy.non_participating_statuses
            if roster.status not in known_statuses:
                exclude(game_id, "metadata_participation_status_unresolved")
                continue
            if roster.status not in policy.participating_statuses:
                continue
            if roster.session_id != game.session_id:
                exclude(game_id, "metadata_roster_session_mismatch")
                continue
            if roster.game_number != game.game_number:
                exclude(game_id, "metadata_roster_game_number_mismatch")
                continue
            if roster.team_id not in game.team_ids:
                exclude(game_id, "metadata_roster_team_not_in_game")
                continue
            if not roster.character_id or roster.character_id not in result.champions:
                exclude(game_id, "metadata_roster_champion_unresolved")
                continue
            assignment_key = (roster.team_id, roster.player_id)
            if assignment_key in active_assignments:
                exclude(game_id, "metadata_roster_conflicting_duplicate")
                continue
            active_assignments[assignment_key] = (roster.character_id, roster.game_number)
            active_by_team[roster.team_id].add(roster.player_id)
            active_champions[roster.team_id].add(roster.character_id)
            active_player_teams.setdefault(roster.player_id, set()).add(roster.team_id)

        for team_id in game.team_ids:
            if len(active_by_team.get(team_id, set())) != policy.required_active_players_per_team:
                exclude(game_id, "metadata_roster_incomplete")
        for player_id, teams in active_player_teams.items():
            if len(teams) > 1:
                exclude(game_id, "metadata_roster_conflicting_duplicate")
        for team_id, champions in active_champions.items():
            if len(champions) != len(active_by_team.get(team_id, set())):
                exclude(game_id, "metadata_roster_champion_repeated")
        all_assignments[game_id] = active_assignments

    for game_id in sorted(games):
        if game_issues.get(game_id):
            reasons = tuple(sorted({issue.category for issue in game_issues[game_id]}))
            result.game_exclusions[game_id] = reasons
            result.issues.extend(game_issues[game_id])
    result.eligible_games = [
        game for game in result.scoped_games if game.game_id not in result.game_exclusions
    ]
    result.coverage_status = "partial" if result.game_exclusions else "complete"

    for game in result.scoped_games:
        assignments = all_assignments.get(game.game_id, {})
        for (team_id, player_id), (champion_id, game_number) in sorted(assignments.items()):
            if team_id not in result.teams or champion_id not in result.champions:
                continue
            record = UsageRecord(
                game_id=game.game_id,
                team_id=team_id,
                player_id=player_id,
                champion_id=champion_id,
                game_number=game_number,
            )
            result.scoped_usage_records.append(record)
            if game.game_id not in result.game_exclusions:
                result.usage_records.append(record)

    if not result.eligible_games:
        result.observations.append(_issue("metadata_no_eligible_games", scope="observation"))
    if result.dataset_issues:
        result.status = "failed"
    elif not result.eligible_games:
        result.status = "failed"
    else:
        result.status = "needs_review"
    return apply_attestation(result, policy=policy, attestation=attestation)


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
        "coverage_status": result.coverage_status,
        "gate_version": METADATA_GATE_VERSION,
        "policy_version": result.policy_version,
        "policy_reviewed": result.policy_reviewed,
        "attestation_verified": result.attestation_verified,
        "storage_status": storage_status,
        "processing_status": processing_status,
        "restricted_report_written": restricted_report_written,
        "diagnostic_categories": categories,
    }


def print_safe_metadata_summary(summary: dict[str, Any]) -> None:
    print(json.dumps(summary, sort_keys=True, separators=(",", ":")))