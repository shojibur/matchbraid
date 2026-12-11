"""Minimal owner-local GRID draft export behind the existing validation gate.

The exporter consumes only validated feed results. It never reads raw files and never enables GRID
mode: if the existing validation/reconciliation gate is not passed, no records are produced.
"""

from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass
from typing import Any

from .feed import FeedValidation
from .metadata import MetadataInventory, SeriesCandidate

_DATE_PREFIX = re.compile(r"^\d{4}-\d{2}-\d{2}(?:$|[T ])")


@dataclass(frozen=True)
class NormalizedDraftExport:
    status: str
    issues: tuple[str, ...]
    records: dict[str, Any] | None


def _opaque(prefix: str, *parts: object) -> str:
    content = json.dumps(parts, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return f"{prefix}:{hashlib.sha256(content.encode('utf-8')).hexdigest()[:32]}"


def _played_on(value: str | None) -> str | None:
    if value is None or not _DATE_PREFIX.match(value):
        return None
    return value[:10]


def _side_teams(game_team_sides: dict[str, str], team_ids: frozenset[str]) -> tuple[str, str] | None:
    sides: dict[str, str] = {}
    for team_id, side in game_team_sides.items():
        if team_id not in team_ids:
            return None
        normalized = side.strip().lower()
        if normalized not in {"blue", "red"} or normalized in sides:
            return None
        sides[normalized] = team_id
    if set(sides) != {"blue", "red"} or sides["blue"] == sides["red"]:
        return None
    return sides["blue"], sides["red"]


def build_normalized_draft(
    candidate: SeriesCandidate,
    inventory: MetadataInventory,
    feed_result: FeedValidation,
    *,
    dataset_id: str = "grid-lol-draft",
) -> NormalizedDraftExport:
    issues: list[str] = []
    if feed_result.series_id != candidate.series_id:
        issues.append("feed_candidate_mismatch")
    if feed_result.status != "passed" or feed_result.reconciliation_status != "passed":
        issues.append("existing_validation_gate_not_passed")
    if feed_result.session_identity_status != "verified":
        issues.append("feed_to_metadata_session_identity_unverified")
    if not feed_result.draft_rules_reference:
        issues.append("draft_rules_reference_required")
    if candidate.source_status != "valid_single_session":
        issues.append("candidate_not_valid_single_session")
    if issues:
        return NormalizedDraftExport("blocked", tuple(sorted(set(issues))), None)

    teams: dict[str, str] = {}
    games: list[dict[str, Any]] = []
    for game in candidate.games:
        side_teams = _side_teams(game.team_sides, game.team_ids)
        played_on = _played_on(game.started_at)
        if (
            side_teams is None
            or game.game_number is None
            or played_on is None
            or game.patch is None
            or game.session_valid is None
            or game.finished is None
        ):
            issues.append("normalized_game_metadata_incomplete")
            continue
        blue_team_id, red_team_id = side_teams
        for team_id in game.team_ids:
            name = game.team_names.get(team_id)
            if name is None:
                issues.append("normalized_team_metadata_incomplete")
            else:
                existing = teams.get(team_id)
                if existing is not None and existing != name:
                    issues.append("normalized_team_name_conflict")
                else:
                    teams[team_id] = name
        games.append(
            {
                "game_id": game.game_id,
                "series_id": candidate.series_id,
                "game_number": game.game_number,
                "patch": game.patch,
                "played_on": played_on,
                "session_valid": game.session_valid,
                "finished": game.finished,
                "blue_team_id": blue_team_id,
                "red_team_id": red_team_id,
                "source_ref": _opaque("grid-game", candidate.series_id, game.game_id),
            }
        )

    champions: dict[str, str] = {}
    actions: list[dict[str, Any]] = []
    for group in feed_result.evidence:
        for reference in group["references"]:
            champion_id = group["champion_id"]
            champion_name = inventory.character_names.get(champion_id)
            if champion_name is None:
                issues.append("normalized_champion_metadata_incomplete")
                continue
            champions[champion_id] = champion_name
            action_id = _opaque(
                "grid-action",
                candidate.series_id,
                group["game_id"],
                reference["event_id"],
                reference["envelope_id"],
                reference["sequence_number"],
            )
            actions.append(
                {
                    "action_id": action_id,
                    "game_id": group["game_id"],
                    "sequence": reference["sequence_number"],
                    "team_id": group["team_id"],
                    "action_type": group["action"],
                    "champion_id": champion_id,
                    "source_ref": _opaque(
                        "grid-source",
                        candidate.series_id,
                        group["game_id"],
                        reference["event_id"],
                        reference["feed_sha256"],
                    ),
                }
            )

    if issues:
        return NormalizedDraftExport("blocked", tuple(sorted(set(issues))), None)
    if not games or not actions:
        return NormalizedDraftExport("blocked", ("normalized_draft_empty",), None)

    source_hashes = sorted(
        {reference["feed_sha256"] for group in feed_result.evidence for reference in group["references"]}
        | set(inventory.metadata_digests.values())
    )
    version_digest = hashlib.sha256("|".join(source_hashes).encode("utf-8")).hexdigest()[:16]
    records = {
        "dataset_id": dataset_id,
        "dataset_version": f"grid-draft-{version_digest}",
        "synthetic": False,
        "teams": [
            {"team_id": team_id, "name": teams[team_id]} for team_id in sorted(teams)
        ],
        "champions": [
            {"champion_id": champion_id, "name": champions[champion_id]}
            for champion_id in sorted(champions)
        ],
        "games": sorted(games, key=lambda game: (game["game_number"], game["game_id"])),
        "actions": sorted(actions, key=lambda action: (action["game_id"], action["sequence"], action["action_id"])),
    }
    return NormalizedDraftExport("ready", (), records)