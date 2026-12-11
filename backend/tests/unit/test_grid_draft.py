from __future__ import annotations

from typing import Any

import pytest

from matchbraid.analytics.grid_draft import GridDraftRecordError, load_grid_draft_records
from matchbraid.analytics.lol_draft import DatasetIntegrityError, LolDraftAnalytics


def _records() -> dict[str, Any]:
    teams = [{"team_id": "grid-team-a", "name": "Team A"}, {"team_id": "grid-team-b", "name": "Team B"}]
    champions = [{"champion_id": f"grid-ch-{index}", "name": f"Champion {index}"} for index in range(1, 21)]
    games = [
        {
            "game_id": "grid-game-1",
            "series_id": "grid-series-1",
            "game_number": 1,
            "patch": "grid-patch-1",
            "played_on": "2026-03-01",
            "session_valid": True,
            "finished": True,
            "blue_team_id": "grid-team-a",
            "red_team_id": "grid-team-b",
            "source_ref": "grid-game:0123456789abcdef",
        }
    ]
    actions = []
    sequence = 1
    for action_type, pick_offset in (("ban", 0), ("pick", 5)):
        for team_id, champion_start in (("grid-team-a", 1), ("grid-team-b", 11)):
            for offset in range(5):
                champion_number = champion_start + pick_offset + offset
                actions.append(
                    {
                        "action_id": f"grid-action:{sequence:02d}",
                        "game_id": "grid-game-1",
                        "sequence": sequence,
                        "team_id": team_id,
                        "action_type": action_type,
                        "champion_id": f"grid-ch-{champion_number}",
                        "source_ref": f"grid-source:{sequence:032x}",
                    }
                )
                sequence += 1
    return {
        "dataset_id": "grid-lol-draft",
        "dataset_version": "grid-draft-test-v1",
        "synthetic": False,
        "teams": teams,
        "champions": champions,
        "games": games,
        "actions": actions,
    }


def test_grid_records_load_into_the_existing_metric_engine() -> None:
    dataset = load_grid_draft_records(_records())
    assert dataset.synthetic is False
    analytics = LolDraftAnalytics(dataset)
    run = analytics.observed_counts(team=None, patch=None, series=("pick", "ban"), sort="count_desc")
    assert run.result.sample.eligible_game_count == 1
    assert run.result.sample.counted_pick_actions == 10
    assert run.result.sample.counted_ban_actions == 10
    assert len(run.result.rows) == 20
    assert all(reference.ref.startswith(("grid-game:", "grid-source:")) for reference in run.source_references)


def test_grid_records_reject_unknown_fields_and_invalid_action_types() -> None:
    payload = _records()
    payload["unexpected"] = "not allowed"
    with pytest.raises(GridDraftRecordError):
        load_grid_draft_records(payload)

    payload = _records()
    payload["actions"][0]["action_type"] = "assist"
    with pytest.raises(GridDraftRecordError):
        load_grid_draft_records(payload)


def test_grid_records_still_enforce_normalized_dataset_integrity() -> None:
    payload = _records()
    payload["games"][0]["red_team_id"] = "grid-team-a"
    with pytest.raises(DatasetIntegrityError, match="identical_game_participants"):
        load_grid_draft_records(payload)

    payload = _records()
    payload["teams"].append(payload["teams"][0])
    with pytest.raises(DatasetIntegrityError, match="duplicate_team_identifier"):
        load_grid_draft_records(payload)
