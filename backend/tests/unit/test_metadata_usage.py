from __future__ import annotations

import pytest

from matchbraid.analytics.lol_draft import (
    Champion,
    DraftDataset,
    Game,
    RosterEntry,
    Team,
    UsageExclusionReason,
)
from matchbraid.analytics.lol_usage import (
    LolChampionUsageAnalytics,
    UsageDatasetIntegrityError,
    assess_usage_dataset,
)

TEAMS = (
    Team("synthetic-team-a", "Synthetic Team A"),
    Team("synthetic-team-b", "Synthetic Team B"),
    Team("synthetic-team-c", "Synthetic Team C"),
)
CHAMPIONS = tuple(
    Champion(f"synthetic-champion-{index:02d}", f"Synthetic Champion {index:02d}") for index in range(1, 25)
)


def _game(
    game_id: str,
    *,
    series_id: str = "synthetic-series-1",
    patch: str = "synthetic-patch-1",
    teams: tuple[str, str] = ("synthetic-team-a", "synthetic-team-b"),
    session_valid: bool = True,
    finished: bool = True,
    winner: str | None = None,
    exclusion_reasons: tuple[str, ...] = (),
) -> Game:
    return Game(
        game_id=game_id,
        series_id=series_id,
        game_number=1,
        patch=patch,
        played_on="2026-01-01",
        session_valid=session_valid,
        finished=finished,
        blue_team_id=teams[0],
        red_team_id=teams[1],
        source_ref=f"synthetic://usage/games/{game_id}",
        session_id=f"{game_id}:session",
        winner_team_id=winner or teams[0],
        participant_team_ids=teams,
        usage_exclusion_reasons=exclusion_reasons,
    )


def _entries(
    game_id: str,
    team_id: str,
    champion_numbers: tuple[int, ...],
    *,
    player_prefix: str | None = None,
) -> tuple[RosterEntry, ...]:
    prefix = player_prefix or f"{game_id}:{team_id}"
    return tuple(
        RosterEntry(
            game_id=game_id,
            team_id=team_id,
            player_id=f"{prefix}:player-{slot}",
            champion_id=f"synthetic-champion-{number:02d}",
            source_ref=f"synthetic://usage/roster/{game_id}/{team_id}/{slot}",
        )
        for slot, number in enumerate(champion_numbers, start=1)
    )


def _dataset(games: tuple[Game, ...], entries: tuple[RosterEntry, ...]) -> DraftDataset:
    return DraftDataset(
        dataset_id="synthetic-lol-draft",
        dataset_version="synthetic-lol-draft-v1",
        synthetic=True,
        teams=TEAMS,
        champions=CHAMPIONS,
        games=games,
        actions=(),
        roster_entries=entries,
    )


def test_usage_counts_distinct_games_per_team_and_champion() -> None:
    game_one = _game("synthetic-game-1")
    game_two = _game(
        "synthetic-game-2",
        series_id="synthetic-series-2",
        teams=("synthetic-team-a", "synthetic-team-c"),
    )
    entries = (
        *_entries(game_one.game_id, "synthetic-team-a", (1, 2, 3, 4, 5)),
        *_entries(game_one.game_id, "synthetic-team-b", (6, 7, 8, 9, 10)),
        *_entries(game_two.game_id, "synthetic-team-a", (1, 11, 12, 13, 14)),
        *_entries(game_two.game_id, "synthetic-team-c", (15, 16, 17, 18, 19)),
    )
    analytics = LolChampionUsageAnalytics(_dataset((game_one, game_two), entries))
    run = analytics.observed_usage(team=None, patch=None, sort="count_desc")
    rows = {(row.team_id, row.champion_id): row.observed_game_count for row in run.result.rows}
    assert rows[("synthetic-team-a", "synthetic-champion-01")] == 2
    assert rows[("synthetic-team-a", "synthetic-champion-02")] == 1
    assert rows[("synthetic-team-c", "synthetic-champion-15")] == 1
    assert run.result.sample.eligible_game_count == 2
    assert run.result.sample.counted_roster_observations == 20
    assert run.result.sample.eligible_series_count == 2
    assert run.result.sample.first_played_on == "2026-01-01"
    assert run.result.sample.eligible_patches == ["synthetic-patch-1"]


def test_usage_team_and_patch_filters_are_deterministic() -> None:
    game_one = _game("synthetic-game-1", patch="synthetic-patch-1")
    game_two = _game(
        "synthetic-game-2",
        patch="synthetic-patch-2",
        teams=("synthetic-team-b", "synthetic-team-c"),
    )
    entries = (
        *_entries(game_one.game_id, "synthetic-team-a", (1, 2, 3, 4, 5)),
        *_entries(game_one.game_id, "synthetic-team-b", (6, 7, 8, 9, 10)),
        *_entries(game_two.game_id, "synthetic-team-b", (6, 11, 12, 13, 14)),
        *_entries(game_two.game_id, "synthetic-team-c", (15, 16, 17, 18, 19)),
    )
    analytics = LolChampionUsageAnalytics(_dataset((game_one, game_two), entries))
    run = analytics.observed_usage(team="synthetic-team-b", patch=None, sort="label_asc")
    assert {row.team_id for row in run.result.rows} == {"synthetic-team-b"}
    assert run.result.sample.in_scope_game_count == 2
    assert run.result.sample.eligible_game_count == 2
    patch_run = analytics.observed_usage(team=None, patch="synthetic-patch-2", sort="count_asc")
    assert {row.team_id for row in patch_run.result.rows} == {"synthetic-team-b", "synthetic-team-c"}
    assert all(row.observed_game_count == 1 for row in patch_run.result.rows)


def test_explicit_exclusions_preserve_scope_and_reason() -> None:
    eligible_game = _game("synthetic-game-1")
    excluded_game = _game(
        "synthetic-game-2",
        session_valid=False,
        exclusion_reasons=("metadata_session_invalid",),
    )
    entries = (
        *_entries(eligible_game.game_id, "synthetic-team-a", (1, 2, 3, 4, 5)),
        *_entries(eligible_game.game_id, "synthetic-team-b", (6, 7, 8, 9, 10)),
        *_entries(excluded_game.game_id, "synthetic-team-a", (11, 12, 13, 14, 15)),
        *_entries(excluded_game.game_id, "synthetic-team-b", (16, 17, 18, 19, 20)),
    )
    analytics = LolChampionUsageAnalytics(_dataset((eligible_game, excluded_game), entries))
    run = analytics.observed_usage(team=None, patch=None, sort="count_desc")
    assert run.result.sample.in_scope_game_count == 2
    assert run.result.sample.eligible_game_count == 1
    assert run.result.sample.excluded_game_count == 1
    assert run.result.sample.coverage_denominator == 2
    assert run.result.sample.exclusion_reasons[0].code == UsageExclusionReason.METADATA_SESSION_INVALID
    assert {row.champion_id for row in run.result.rows} == {f"synthetic-champion-{index:02d}" for index in range(1, 11)}
    assert len(run.source_references) == 2
    assert {reference.status for reference in run.source_references} == {"eligible", "excluded"}


def test_roster_deduplication_key_includes_game_number() -> None:
    game = _game("synthetic-game-1")
    entries = [
        *_entries(game.game_id, "synthetic-team-a", (1, 2, 3, 4, 5)),
        *_entries(game.game_id, "synthetic-team-b", (6, 7, 8, 9, 10)),
    ]
    first = entries[0]
    entries.append(
        RosterEntry(
            game_id=first.game_id,
            team_id=first.team_id,
            player_id=first.player_id,
            champion_id=first.champion_id,
            source_ref="synthetic://usage/roster/different-game-number",
            game_number=2,
        )
    )
    assessments = assess_usage_dataset(_dataset((game,), tuple(entries)))
    assert assessments[0].duplicate_records_ignored == 0
    assert assessments[0].exclusion_reason == UsageExclusionReason.ROSTER_INTEGRITY


def test_usage_exclusions_are_independent_of_draft_rules() -> None:
    valid = _game("synthetic-game-1")
    invalid_session = _game("synthetic-game-2", session_valid=False)
    unfinished = _game("synthetic-game-3", finished=False)
    bad_winner = _game("synthetic-game-4", winner="synthetic-team-c")
    incomplete = _game("synthetic-game-5")
    entries = [
        *_entries(valid.game_id, "synthetic-team-a", (1, 2, 3, 4, 5)),
        *_entries(valid.game_id, "synthetic-team-b", (6, 7, 8, 9, 10)),
        *_entries(invalid_session.game_id, "synthetic-team-a", (1, 2, 3, 4, 5)),
        *_entries(invalid_session.game_id, "synthetic-team-b", (6, 7, 8, 9, 10)),
        *_entries(unfinished.game_id, "synthetic-team-a", (1, 2, 3, 4, 5)),
        *_entries(unfinished.game_id, "synthetic-team-b", (6, 7, 8, 9, 10)),
        *_entries(bad_winner.game_id, "synthetic-team-a", (1, 2, 3, 4, 5)),
        *_entries(bad_winner.game_id, "synthetic-team-b", (6, 7, 8, 9, 10)),
        *_entries(incomplete.game_id, "synthetic-team-a", (1, 2, 3, 4, 5)),
        *_entries(incomplete.game_id, "synthetic-team-b", (6, 7, 8, 9)),
    ]
    analytics = LolChampionUsageAnalytics(
        _dataset((valid, invalid_session, unfinished, bad_winner, incomplete), tuple(entries))
    )
    run = analytics.observed_usage(team=None, patch=None, sort="count_desc")
    assert run.result.sample.eligible_game_count == 1
    assert run.result.sample.excluded_game_count == 4
    reasons = {item.code for item in run.result.sample.exclusion_reasons}
    assert reasons == {
        UsageExclusionReason.SESSION_INVALID,
        UsageExclusionReason.GAME_NOT_FINISHED,
        UsageExclusionReason.WINNER_UNRESOLVED,
        UsageExclusionReason.ROSTER_INCOMPLETE,
    }
    assert all(row.observed_game_count == 1 for row in run.result.rows)
    assert len(run.source_references) == 5
    assert {reference.status for reference in run.source_references} == {"eligible", "excluded"}


def test_duplicate_roster_rows_do_not_inflate_counts() -> None:
    game = _game("synthetic-game-1")
    entries = [
        *_entries(game.game_id, "synthetic-team-a", (1, 2, 3, 4, 5)),
        *_entries(game.game_id, "synthetic-team-b", (6, 7, 8, 9, 10)),
    ]
    entries.append(entries[0])
    analytics = LolChampionUsageAnalytics(_dataset((game,), tuple(entries)))
    run = analytics.observed_usage(team=None, patch=None, sort="count_desc")
    assert run.result.sample.duplicate_records_ignored == 1
    assert run.result.sample.eligible_game_count == 1
    rows = {(row.team_id, row.champion_id): row.observed_game_count for row in run.result.rows}
    assert rows[("synthetic-team-a", "synthetic-champion-01")] == 1


def test_roster_integrity_conflicts_exclude_the_game() -> None:
    game = _game("synthetic-game-1")
    entries = [
        *_entries(game.game_id, "synthetic-team-a", (1, 2, 3, 4, 5)),
        *_entries(game.game_id, "synthetic-team-b", (6, 7, 8, 9, 10)),
    ]
    entries.append(
        RosterEntry(
            game_id=game.game_id,
            team_id="synthetic-team-a",
            player_id=entries[0].player_id,
            champion_id="synthetic-champion-11",
            source_ref="synthetic://usage/roster/conflict",
        )
    )
    assessments = assess_usage_dataset(_dataset((game,), tuple(entries)))
    assert assessments[0].exclusion_reason == UsageExclusionReason.ROSTER_INTEGRITY
    analytics = LolChampionUsageAnalytics(_dataset((game,), tuple(entries)))
    run = analytics.observed_usage(team=None, patch=None, sort="count_desc")
    assert run.result.rows == []
    assert run.result.sample.eligible_game_count == 0
    assert run.result.sample.exclusion_reasons[0].code == UsageExclusionReason.ROSTER_INTEGRITY


def test_usage_dataset_integrity_rejects_unresolved_references() -> None:
    game = _game("synthetic-game-1")
    entries = (
        *_entries(game.game_id, "synthetic-team-a", (1, 2, 3, 4, 5)),
        *_entries(game.game_id, "synthetic-team-b", (6, 7, 8, 9, 10)),
        RosterEntry(
            game_id=game.game_id,
            team_id="synthetic-team-a",
            player_id="synthetic-player-extra",
            champion_id="synthetic-unknown-champion",
            source_ref="synthetic://usage/roster/unknown",
        ),
    )
    with pytest.raises(UsageDatasetIntegrityError, match="roster_entry_champion_unresolved"):
        LolChampionUsageAnalytics(_dataset((game,), entries))


def test_empty_usage_sample_is_explicitly_empty() -> None:
    game = _game("synthetic-game-1", session_valid=False)
    entries = (
        *_entries(game.game_id, "synthetic-team-a", (1, 2, 3, 4, 5)),
        *_entries(game.game_id, "synthetic-team-b", (6, 7, 8, 9, 10)),
    )
    analytics = LolChampionUsageAnalytics(_dataset((game,), entries))
    run = analytics.observed_usage(team=None, patch=None, sort="count_desc")
    assert run.result.rows == []
    assert run.result.sample.eligible_game_count == 0
    assert run.result.sample.coverage_denominator == 1
    assert run.result.sample.exclusion_reasons[0].code == UsageExclusionReason.SESSION_INVALID
