from __future__ import annotations

from typing import Any

import pytest

from matchbraid.analytics.grid_metadata import GridMetadataRecordError, load_grid_metadata_records
from matchbraid.analytics.lol_usage import LolChampionUsageAnalytics


def _payload() -> dict[str, Any]:
    teams = [
        {"team_id": "grid-team-a", "name": "Team A"},
        {"team_id": "grid-team-b", "name": "Team B"},
    ]
    champions = [{"champion_id": f"grid-ch-{index}", "name": f"Champion {index}"} for index in range(1, 11)]
    games = [
        {
            "game_id": "grid-game-1",
            "series_id": "grid-series-1",
            "game_number": 1,
            "patch": "grid-patch-1",
            "played_on": "2026-03-01",
            "session_id": "1",
            "session_valid": True,
            "finished": True,
            "team_ids": ["grid-team-a", "grid-team-b"],
            "blue_team_id": "grid-team-a",
            "red_team_id": "grid-team-b",
            "winner_team_id": "grid-team-a",
            "source_ref": "grid-game:0123456789abcdef",
        }
    ]
    entries = []
    for team_id, start in (("grid-team-a", 1), ("grid-team-b", 6)):
        for slot in range(5):
            champion_number = start + slot
            entries.append(
                {
                    "game_id": "grid-game-1",
                    "team_id": team_id,
                    "player_id": f"grid-player-{team_id}-{slot + 1}",
                    "champion_id": f"grid-ch-{champion_number}",
                    "source_ref": f"grid-roster:{slot:032x}",
                }
            )
    return {
        "dataset_id": "grid-lol-champion-usage",
        "dataset_version": "grid-metadata-usage-test-v1",
        "synthetic": False,
        "teams": teams,
        "champions": champions,
        "games": games,
        "roster_entries": entries,
    }


def test_metadata_loader_constructs_the_shared_dataset() -> None:
    dataset = load_grid_metadata_records(_payload())
    assert dataset.synthetic is False
    assert dataset.actions == ()
    assert len(dataset.roster_entries) == 10
    assert dataset.games[0].participant_team_ids == ("grid-team-a", "grid-team-b")
    analytics = LolChampionUsageAnalytics(dataset)
    run = analytics.observed_usage(team=None, patch=None, sort="count_desc")
    assert run.result.sample.eligible_game_count == 1
    assert len(run.result.rows) == 10
    assert all(reference.ref.startswith("grid-game:") for reference in run.source_references)


def test_metadata_loader_rejects_unknown_fields_and_bad_references() -> None:
    payload = _payload()
    payload["unexpected"] = "not allowed"
    with pytest.raises(GridMetadataRecordError):
        load_grid_metadata_records(payload)

    payload = _payload()
    payload["roster_entries"][0]["champion_id"] = "grid-ch-unknown"
    with pytest.raises(GridMetadataRecordError, match="roster_entry_champion_unresolved"):
        load_grid_metadata_records(payload)


def test_metadata_loader_rejects_synthetic_payloads_for_real_mode() -> None:
    payload = _payload()
    payload["synthetic"] = True
    with pytest.raises(GridMetadataRecordError):
        load_grid_metadata_records(payload)
