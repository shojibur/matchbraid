"""Observed pick/ban counts on the independently authored synthetic dataset.

Expected values below were derived by hand from the fixture tables in
`matchbraid/analytics/synthetic_lol_draft.py`, not copied from program output.
"""

from __future__ import annotations

import dataclasses

import pytest

from matchbraid.analytics import synthetic_lol_draft as synthetic
from matchbraid.analytics.lol_draft import (
    ChampionCount,
    DatasetIntegrityError,
    DraftAction,
    ExclusionReason,
    Game,
    LolDraftAnalytics,
    assess_dataset,
    assess_game,
)
from matchbraid.registries import SYNTHETIC_LOL_DATASET

ch = synthetic.champion_id


@pytest.fixture(scope="module")
def analytics() -> LolDraftAnalytics:
    return LolDraftAnalytics(synthetic.load())


def counts(rows: list[ChampionCount]) -> dict[str, tuple[int, int]]:
    return {row.champion_name.removesuffix(" (synthetic)"): (row.pick_count, row.ban_count) for row in rows}


def test_fixture_identity_matches_the_registry_descriptor() -> None:
    dataset = synthetic.load()
    assert dataset.synthetic is True
    assert (dataset.dataset_id, dataset.dataset_version) == (
        SYNTHETIC_LOL_DATASET.dataset_id,
        SYNTHETIC_LOL_DATASET.dataset_version,
    )
    assert all(team.name.endswith("(synthetic)") for team in dataset.teams)
    assert all(champion.name.endswith("(synthetic)") for champion in dataset.champions)
    assert all(game.source_ref.startswith("synthetic://") for game in dataset.games)
    assert all(action.source_ref.startswith("synthetic://") for action in dataset.actions)


def test_every_game_gets_the_expected_eligibility_decision() -> None:
    decisions = {item.game_id: item.reason for item in assess_dataset(synthetic.load())}
    assert decisions == {
        **{f"syn-g{number:02d}": None for number in (1, 2, 3, 4, 5, 6, 7, 8, 13)},
        "syn-g09": ExclusionReason.SESSION_INVALID,
        "syn-g10": ExclusionReason.GAME_NOT_FINISHED,
        "syn-g11": ExclusionReason.DRAFT_INCOMPLETE,
        "syn-g12": ExclusionReason.CONFLICTING_DUPLICATE_ACTION,
        "syn-g14": ExclusionReason.CHAMPION_REFERENCE_UNKNOWN,
        "syn-g15": ExclusionReason.TEAM_REFERENCE_UNKNOWN,
        "syn-g16": ExclusionReason.ACTION_TEAM_NOT_IN_GAME,
        "syn-g17": ExclusionReason.CHAMPION_REPEATED_IN_DRAFT,
    }


def test_all_teams_totals(analytics: LolDraftAnalytics) -> None:
    sample = analytics.observed_counts(team=None, patch=None, series=("pick", "ban"), sort="count_desc").result.sample
    assert (sample.in_scope_game_count, sample.eligible_game_count, sample.excluded_game_count) == (17, 9, 8)
    assert (sample.coverage_numerator, sample.coverage_denominator) == (9, 17)
    assert sample.counted_pick_actions == 90  # 9 eligible games x 10 picks
    assert sample.counted_ban_actions == 60
    assert sample.duplicate_records_ignored == 1
    assert sample.eligible_series_count == 6
    assert sample.eligible_patches == ["syn-1.1", "syn-1.2", "syn-1.3"]
    assert (sample.first_played_on, sample.last_played_on) == ("2026-01-05", "2026-02-09")


def test_opponent_filter_counts_only_that_teams_actions_in_its_games(analytics: LolDraftAnalytics) -> None:
    run = analytics.observed_counts(team="syn-aurora", patch=None, series=("pick", "ban"), sort="count_desc")
    sample = run.result.sample
    assert (sample.in_scope_game_count, sample.eligible_game_count, sample.excluded_game_count) == (11, 6, 5)
    assert (sample.counted_pick_actions, sample.counted_ban_actions) == (30, 21)
    observed = counts(run.result.rows)
    assert observed["Nova"] == (0, 6)
    assert observed["Drift"] == (5, 0)
    assert observed["Onyx"] == (0, 5)
    assert observed["Pyre"] == (0, 5)
    assert observed["Aegis"] == (3, 0)
    assert observed["Rune"] == (1, 1)
    assert "Gale" not in observed  # only picked/banned by Aurora's opponents
    assert {item.code: item.game_count for item in sample.exclusion_reasons} == {
        ExclusionReason.SESSION_INVALID: 1,
        ExclusionReason.GAME_NOT_FINISHED: 1,
        ExclusionReason.CONFLICTING_DUPLICATE_ACTION: 1,
        ExclusionReason.CHAMPION_REFERENCE_UNKNOWN: 1,
        ExclusionReason.DRAFT_INCOMPLETE: 1,
    }


def test_patch_filter_narrows_scope(analytics: LolDraftAnalytics) -> None:
    run = analytics.observed_counts(team="syn-aurora", patch="syn-1.2", series=("pick", "ban"), sort="count_desc")
    sample = run.result.sample
    assert (sample.eligible_game_count, sample.excluded_game_count) == (3, 1)
    assert sample.eligible_patches == ["syn-1.2"]
    assert counts(run.result.rows)["Drift"] == (2, 0)
    assert counts(run.result.rows)["Aegis"] == (1, 0)


def test_identical_duplicate_action_is_counted_once(analytics: LolDraftAnalytics) -> None:
    run = analytics.observed_counts(team="syn-basalt", patch="syn-1.2", series=("ban",), sort="count_desc")
    assert run.result.sample.duplicate_records_ignored == 1
    assert counts(run.result.rows)["Drift"] == (0, 1)


def test_attribution_and_reference_failures_are_never_counted(analytics: LolDraftAnalytics) -> None:
    cobalt = analytics.observed_counts(team="syn-cobalt", patch=None, series=("pick", "ban"), sort="count_desc")
    assert (cobalt.result.sample.eligible_game_count, cobalt.result.sample.excluded_game_count) == (3, 4)
    all_rows = analytics.observed_counts(team=None, patch=None, series=("pick", "ban"), sort="count_desc").result.rows
    assert synthetic.UNLISTED_CHAMPION not in {row.champion_id for row in all_rows}
    # Yarrow's only appearances are the mis-attributed ban (g16) and Cobalt's g03 ban (eligible).
    assert counts(all_rows)["Yarrow"] == (0, 1)
    assert synthetic.UNLISTED_TEAM not in {option.value for option in analytics.filter_options()["team"]}


def test_in_scope_games_that_are_all_excluded_are_not_reported_as_zero_counts(analytics: LolDraftAnalytics) -> None:
    run = analytics.observed_counts(team="syn-ember", patch="syn-1.1", series=("pick", "ban"), sort="count_desc")
    assert run.result.rows == []
    assert (run.result.sample.eligible_game_count, run.result.sample.excluded_game_count) == (0, 2)
    empty = analytics.observed_counts(team="syn-ember", patch="syn-1.2", series=("pick", "ban"), sort="count_desc")
    assert empty.result.sample.in_scope_game_count == 0


def test_series_selection_keeps_picks_and_bans_separately_labeled(analytics: LolDraftAnalytics) -> None:
    picks = analytics.observed_counts(team="syn-aurora", patch=None, series=("pick",), sort="count_desc")
    assert all(row.pick_count > 0 for row in picks.result.rows)
    assert "Nova" not in counts(picks.result.rows)  # banned only
    assert picks.result.series == ["pick"]
    assert picks.result.sample.counted_ban_actions == 21  # the sample still reports both
    bans = analytics.observed_counts(team="syn-aurora", patch=None, series=("ban",), sort="count_desc")
    assert "Drift" not in counts(bans.result.rows)


def test_ordering_is_deterministic_with_name_tie_breaks(analytics: LolDraftAnalytics) -> None:
    rows = analytics.observed_counts(
        team="syn-aurora", patch=None, series=("pick", "ban"), sort="count_desc"
    ).result.rows
    names = [row.champion_name.removesuffix(" (synthetic)") for row in rows]
    assert names[:4] == ["Nova", "Drift", "Onyx", "Pyre"]
    assert names[4:8] == ["Aegis", "Bramble", "Cinder", "Echo"]
    totals = [row.pick_count + row.ban_count for row in rows]
    assert totals == sorted(totals, reverse=True)

    ascending = analytics.observed_counts(team="syn-aurora", patch=None, series=("pick", "ban"), sort="count_asc")
    assert [row.champion_id for row in ascending.result.rows][:1] == [ch(9)]  # Ion (1) sorts first by name
    labels = analytics.observed_counts(team="syn-aurora", patch=None, series=("pick", "ban"), sort="label_asc")
    label_names = [row.champion_name for row in labels.result.rows]
    assert label_names == sorted(label_names)


def test_results_are_reproducible_across_independent_loads() -> None:
    first = LolDraftAnalytics(synthetic.load())
    second = LolDraftAnalytics(synthetic.load())
    assert first.dataset_digest == second.dataset_digest
    for team in (None, "syn-aurora", "syn-dune"):
        a = first.observed_counts(team=team, patch=None, series=("pick", "ban"), sort="count_desc")
        b = second.observed_counts(team=team, patch=None, series=("pick", "ban"), sort="count_desc")
        assert a.result == b.result
        assert a.source_references == b.source_references


def test_source_references_are_synthetic_and_bounded(analytics: LolDraftAnalytics) -> None:
    run = analytics.observed_counts(team="syn-aurora", patch=None, series=("pick", "ban"), sort="count_desc")
    assert len(run.source_references) == 11
    assert run.source_references_truncated is False
    assert [ref.status for ref in run.source_references] == ["eligible"] * 6 + ["excluded"] * 5
    assert all(ref.ref.startswith("synthetic://lol-draft/v1/games/") for ref in run.source_references)


def _game(**overrides: object) -> Game:
    base = Game(
        game_id="t-g1",
        series_id="t-s1",
        game_number=1,
        patch="t-1",
        played_on="2026-01-01",
        session_valid=True,
        finished=True,
        blue_team_id="t-a",
        red_team_id="t-b",
        source_ref="synthetic://test/g1",
    )
    return dataclasses.replace(base, **overrides)  # type: ignore[arg-type]


def _draft(picks_a: int = 5, picks_b: int = 5, bans_a: int = 5, bans_b: int = 5) -> list[DraftAction]:
    plan = [("t-a", "ban")] * bans_a + [("t-b", "ban")] * bans_b + [("t-a", "pick")] * picks_a
    plan += [("t-b", "pick")] * picks_b
    return [
        DraftAction(f"t-g1:a{index}", "t-g1", index, team, kind, f"c{index}", "synthetic://test")  # type: ignore[arg-type]
        for index, (team, kind) in enumerate(plan, start=1)
    ]


TEAMS = {"t-a", "t-b"}
CHAMPIONS = {f"c{index}" for index in range(1, 40)}


def test_full_draft_with_ten_bans_is_eligible() -> None:
    assert assess_game(_game(), _draft(), TEAMS, CHAMPIONS).reason is None


@pytest.mark.parametrize(
    ("draft", "reason"),
    [
        (_draft(picks_a=6), ExclusionReason.DRAFT_COUNT_EXCEEDED),
        (_draft(bans_b=6), ExclusionReason.DRAFT_COUNT_EXCEEDED),
        (_draft(picks_b=0, bans_a=0, bans_b=0), ExclusionReason.DRAFT_INCOMPLETE),
        ([], ExclusionReason.DRAFT_INCOMPLETE),
    ],
)
def test_draft_completeness_rules(draft: list[DraftAction], reason: ExclusionReason) -> None:
    assert assess_game(_game(), draft, TEAMS, CHAMPIONS).reason == reason


def test_session_validity_is_checked_before_draft_content() -> None:
    assert assess_game(_game(session_valid=False), [], TEAMS, CHAMPIONS).reason == ExclusionReason.SESSION_INVALID


def test_structurally_broken_datasets_are_rejected_entirely() -> None:
    dataset = synthetic.load()
    with pytest.raises(DatasetIntegrityError, match="duplicate_game_identifier"):
        assess_dataset(dataclasses.replace(dataset, games=(*dataset.games, dataset.games[0])))
    orphan = dataclasses.replace(dataset.actions[0], game_id="syn-missing")
    with pytest.raises(DatasetIntegrityError, match="action_without_game"):
        assess_dataset(dataclasses.replace(dataset, actions=(*dataset.actions, orphan)))


def test_duplicate_catalog_identifiers_are_rejected() -> None:
    dataset = synthetic.load()
    with pytest.raises(DatasetIntegrityError, match="duplicate_team_identifier"):
        assess_dataset(dataclasses.replace(dataset, teams=(*dataset.teams, dataset.teams[0])))
    with pytest.raises(DatasetIntegrityError, match="duplicate_champion_identifier"):
        assess_dataset(dataclasses.replace(dataset, champions=(*dataset.champions, dataset.champions[0])))


def test_identical_game_participants_are_rejected() -> None:
    dataset = synthetic.load()
    game = dataclasses.replace(dataset.games[0], red_team_id=dataset.games[0].blue_team_id)
    with pytest.raises(DatasetIntegrityError, match="identical_game_participants"):
        assess_dataset(dataclasses.replace(dataset, games=(game, *dataset.games[1:])))


def test_invalid_action_types_are_rejected() -> None:
    dataset = synthetic.load()
    action = dataclasses.replace(dataset.actions[0], action_type="assist")  # type: ignore[arg-type]
    with pytest.raises(DatasetIntegrityError, match="invalid_action_type"):
        assess_dataset(dataclasses.replace(dataset, actions=(action, *dataset.actions[1:])))
