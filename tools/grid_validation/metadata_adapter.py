"""Gated metadata-only normalized export for the champion-usage metric.

The exporter never opens event feeds and never emits records unless the metadata-specific gate
has passed with a reviewed owner attestation. Excluded games and their categorized reasons are
kept in the normalized contract so coverage and Evidence DNA remain accurate.
"""

from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass
from typing import Any

from .metadata_gate import METADATA_GATE_VERSION, MetadataGateResult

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
        if result.dataset_issues:
            issues.append("metadata_usage_gate_not_passed")
        elif not result.policy_reviewed:
            issues.append("metadata_policy_attestation_required")
        else:
            issues.append("metadata_usage_gate_not_passed")
    if issues:
        return NormalizedUsageExport("blocked", tuple(sorted(set(issues))), None)

    teams = dict(result.teams)
    champions = dict(result.champions)
    games: list[dict[str, Any]] = []
    for game in result.scoped_games:
        sides = {team_id: side.strip().lower() for team_id, side in game.team_sides.items()}
        blue = next((team_id for team_id, side in sides.items() if side == "blue"), "")
        red = next((team_id for team_id, side in sides.items() if side == "red"), "")
        games.append(
            {
                "game_id": game.game_id,
                "series_id": game.series_id,
                "game_number": game.game_number,
                "patch": game.patch or "",
                "played_on": _played_on(game.started_at) or "",
                "session_id": game.session_id or "",
                "session_valid": game.session_valid,
                "finished": game.finished,
                "team_ids": list(game.team_ids),
                "blue_team_id": blue,
                "red_team_id": red,
                "winner_team_id": game.winner_team_id or "",
                "source_ref": _opaque("grid-game", game.series_id, game.game_id, game.session_id),
                "exclusion_reasons": list(result.game_exclusions.get(game.game_id, ())),
            }
        )

    entries: list[dict[str, Any]] = []
    for record in result.scoped_usage_records:
        entries.append(
            {
                "game_id": record.game_id,
                "game_number": record.game_number,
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

    if not games:
        return NormalizedUsageExport("blocked", ("normalized_usage_empty",), None)

    digest_source = sorted(result.metadata_digests.items())
    version_digest = hashlib.sha256(
        json.dumps(
            {
                "sources": digest_source,
                "gate_version": METADATA_GATE_VERSION,
                "policy_version": result.policy_version,
                "attestation": result.attestation_digest,
            },
            sort_keys=True,
            separators=(",", ":"),
        ).encode("utf-8")
    ).hexdigest()[:16]
    records = {
        "dataset_id": dataset_id,
        "dataset_version": f"grid-metadata-usage-{version_digest}",
        "synthetic": False,
        "teams": [
            {"team_id": team_id, "name": teams[team_id]} for team_id in sorted(teams)
        ],
        "champions": [
            {"champion_id": champion_id, "name": champions[champion_id]}
            for champion_id in sorted(champions)
        ],
        "games": sorted(
            games,
            key=lambda game: (
                game["game_number"] is None,
                game["game_number"] if game["game_number"] is not None else 0,
                game["game_id"],
            ),
        ),
        "roster_entries": sorted(
            entries,
            key=lambda entry: (
                entry["game_id"],
                entry["team_id"],
                entry["player_id"],
                entry["champion_id"],
            ),
        ),
    }
    return NormalizedUsageExport("ready", (), records)