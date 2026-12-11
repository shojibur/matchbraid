"""Gated metadata-only normalized export for the champion-usage metric.

The exporter never opens event feeds and never emits records unless the metadata-specific gate
has passed with an explicitly reviewed eligibility policy.
"""

from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass
from typing import Any

from .metadata_gate import MetadataGateResult

_DATE_PREFIX = re.compile(r"^\d{4}-\d{2}-\d{2}(?:$|[T ])")


@dataclass(frozen=True)
class NormalizedUsageExport:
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


def build_normalized_usage(
    result: MetadataGateResult,
    *,
    dataset_id: str = "grid-lol-champion-usage",
) -> NormalizedUsageExport:
    issues: list[str] = []
    if result.status != "passed" or result.schema_status != "compatible":
        issues.append("metadata_usage_gate_not_passed")
    if issues:
        return NormalizedUsageExport("blocked", tuple(sorted(set(issues))), None)

    teams: dict[str, str] = {}
    games: list[dict[str, Any]] = []
    for game in result.eligible_games:
        played_on = _played_on(game.started_at)
        if (
            game.game_number is None
            or played_on is None
            or game.patch is None
            or game.winner_team_id is None
            or len(game.team_ids) != 2
        ):
            issues.append("normalized_game_metadata_incomplete")
            continue
        sides: dict[str, str] = {}
        for team_id in game.team_ids:
            name = result.teams.get(team_id)
            if name is None:
                issues.append("normalized_team_metadata_incomplete")
            else:
                teams[team_id] = name
            side = game.team_sides.get(team_id, "").strip().lower()
            if side not in {"blue", "red"} or side in sides:
                issues.append("normalized_game_side_unresolved")
            else:
                sides[side] = team_id
        if set(sides) != {"blue", "red"}:
            continue
        games.append(
            {
                "game_id": game.game_id,
                "series_id": game.series_id,
                "game_number": game.game_number,
                "patch": game.patch,
                "played_on": played_on,
                "session_id": game.session_id,
                "session_valid": game.session_valid,
                "finished": game.finished,
                "team_ids": list(game.team_ids),
                "blue_team_id": sides["blue"],
                "red_team_id": sides["red"],
                "winner_team_id": game.winner_team_id,
                "source_ref": _opaque("grid-game", game.series_id, game.game_id, game.session_id),
            }
        )

    champions: dict[str, str] = {}
    entries: list[dict[str, Any]] = []
    for record in result.usage_records:
        name = result.champions.get(record.champion_id)
        if name is None:
            issues.append("normalized_champion_metadata_incomplete")
            continue
        champions[record.champion_id] = name
        entries.append(
            {
                "game_id": record.game_id,
                "team_id": record.team_id,
                "player_id": record.player_id,
                "champion_id": record.champion_id,
                "source_ref": _opaque(
                    "grid-roster",
                    record.game_id,
                    record.team_id,
                    record.player_id,
                    record.champion_id,
                ),
            }
        )

    if issues:
        return NormalizedUsageExport("blocked", tuple(sorted(set(issues))), None)
    if not games or not entries:
        return NormalizedUsageExport("blocked", ("normalized_usage_empty",), None)

    digest_source = sorted(result.metadata_digests.items())
    version_digest = hashlib.sha256(
        json.dumps(digest_source, sort_keys=True, separators=(",", ":")).encode("utf-8")
    ).hexdigest()[:16]
    records = {
        "dataset_id": dataset_id,
        "dataset_version": f"grid-metadata-usage-{version_digest}",
        "synthetic": False,
        "teams": [{"team_id": team_id, "name": teams[team_id]} for team_id in sorted(teams)],
        "champions": [
            {"champion_id": champion_id, "name": champions[champion_id]}
            for champion_id in sorted(champions)
        ],
        "games": sorted(games, key=lambda game: (game["game_number"], game["game_id"])),
        "roster_entries": sorted(
            entries,
            key=lambda entry: (entry["game_id"], entry["team_id"], entry["champion_id"]),
        ),
    }
    return NormalizedUsageExport("ready", (), records)