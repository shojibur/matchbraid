"""Independently authored source-contract fixtures; no GRID records are used."""

from __future__ import annotations

import csv
import json
from pathlib import Path
from typing import Any

from tools.grid_validation.metadata import GameMetadata, SeriesCandidate


SERIES_ID = "synthetic-series-1"
GAME_ID = "synthetic-game-1"
TEAM_A = "synthetic-team-a"
TEAM_B = "synthetic-team-b"
CHAMPION_A = "synthetic-champion-a"
CHAMPION_B = "synthetic-champion-b"
CHARACTERS = {CHAMPION_A: "Synthetic Alpha", CHAMPION_B: "Synthetic Beta"}


def participant(entity_type: str, entity_id: str) -> dict[str, str]:
    return {"type": entity_type, "id": entity_id}


def event(event_id: str, actor_type: str, actor_id: str, action: str, target_type: str, target_id: str, **extra: Any) -> dict[str, Any]:
    full_state = extra.pop("includesFullState", True)
    value = {
        "id": event_id,
        "type": f"{actor_type}-{action}-{target_type}",
        "actor": participant(actor_type, actor_id),
        "action": action,
        "target": participant(target_type, target_id),
        "includesFullState": full_state,
    }
    if full_state:
        value["seriesState"] = extra.pop("seriesState", {})
    value.update(extra)
    return value


def envelope(sequence: int, item: dict[str, Any], *, envelope_id: str | None = None, series_id: str = SERIES_ID) -> dict[str, Any]:
    return {
        "id": envelope_id or f"synthetic-envelope-{sequence}",
        "correlationId": f"synthetic-correlation-{sequence}",
        "occurredAt": "2026-01-01T00:00:00Z",
        "seriesId": series_id,
        "sequenceNumber": sequence,
        "events": [item],
    }


def valid_events() -> list[dict[str, Any]]:
    return [
        event("synthetic-session-start", "grid", "grid", "started", "feed", "feed"),
        event("synthetic-game-start", "series", SERIES_ID, "started", "game", GAME_ID),
        event("synthetic-pick", "team", TEAM_A, "picked", "character", CHAMPION_A),
        event("synthetic-ban", "team", TEAM_B, "banned", "character", CHAMPION_B),
        event("synthetic-game-end", "series", SERIES_ID, "ended", "game", GAME_ID),
        event("synthetic-session-end", "grid", "grid", "ended", "feed", "feed"),
    ]


def candidate(*, session_valid: bool = True, session_id: str = "synthetic-session") -> SeriesCandidate:
    game = GameMetadata(
        game_id=GAME_ID,
        session_id=session_id,
        session_valid=session_valid,
        finished=True,
        team_ids=frozenset({TEAM_A, TEAM_B}),
        patch="synthetic-patch",
        team_sides={TEAM_A: "blue", TEAM_B: "red"},
        game_number=1,
        started_at="2026-01-01T00:00:00Z",
        team_names={TEAM_A: "Synthetic Team A", TEAM_B: "Synthetic Team B"},
    )
    status = "valid_single_session" if session_valid else "invalid_session"
    return SeriesCandidate(SERIES_ID, f"events_{SERIES_ID}_grid.jsonl.zst", [game], [], status)


def write_jsonl(path: Path, events: list[dict[str, Any]], *, series_id: str = SERIES_ID) -> Path:
    with path.open("w", encoding="utf-8", newline="\n") as destination:
        for sequence, item in enumerate(events, start=1):
            row = envelope(sequence, item, series_id=series_id)
            destination.write(json.dumps(row, sort_keys=True, separators=(",", ":")) + "\n")
    return path


def write_metadata_fixture(root: Path) -> None:
    (root / "lol").mkdir(parents=True)
    (root / "meta").mkdir()
    series_path = root / "lol" / "series.csv"
    with series_path.open("w", encoding="utf-8", newline="") as destination:
        writer = csv.DictWriter(destination, fieldnames=("series_id", "file"))
        writer.writeheader()
        for series_id in ("synthetic-valid-a", "synthetic-valid-b", "synthetic-invalid", "synthetic-multi"):
            writer.writerow({"series_id": series_id, "file": f"events_{series_id}_grid.jsonl.zst"})
            (root / "lol" / f"events_{series_id}_grid.jsonl.zst").write_bytes(b"synthetic-placeholder-not-a-feed")
    games_path = root / "meta" / "games.csv"
    fields = ("title", "series_id", "game_id", "game_number", "finished", "session", "session_valid", "team1_id", "team2_id", "team1_side", "team2_side", "patch")
    with games_path.open("w", encoding="utf-8", newline="") as destination:
        writer = csv.DictWriter(destination, fieldnames=fields)
        writer.writeheader()
        for series_id, session, valid in (
            ("synthetic-valid-a", "session-a", "true"),
            ("synthetic-valid-b", "session-b", "true"),
            ("synthetic-invalid", "session-invalid", "false"),
            ("synthetic-multi", "session-multi-a", "true"),
            ("synthetic-multi", "session-multi-b", "true"),
        ):
            writer.writerow(
                {
                    "title": "lol",
                    "series_id": series_id,
                    "game_id": f"{series_id}-game-{session}",
                    "game_number": "1",
                    "finished": "true",
                    "session": session,
                    "session_valid": valid,
                    "team1_id": "synthetic-team-a",
                    "team2_id": "synthetic-team-b",
                    "team1_side": "synthetic-side-a",
                    "team2_side": "synthetic-side-b",
                    "patch": "synthetic-patch",
                }
            )
    characters_path = root / "meta" / "characters.csv"
    with characters_path.open("w", encoding="utf-8", newline="") as destination:
        writer = csv.DictWriter(destination, fieldnames=("title", "character_id", "name"))
        writer.writeheader()
        writer.writerow({"title": "lol", "character_id": CHAMPION_A, "name": "Synthetic Alpha"})
        writer.writerow({"title": "lol", "character_id": CHAMPION_B, "name": "Synthetic Beta"})