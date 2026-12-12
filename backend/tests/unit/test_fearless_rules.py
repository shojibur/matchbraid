from __future__ import annotations

import pytest

from matchbraid.draft_rules import (
    SUPPORTED_RULES_PROFILE_ID,
    ActionKind,
    ChampionPool,
    DraftPlan,
    DraftRuleError,
    GameStatus,
    Role,
    add_selection,
    assess_plan,
    availability_for_game,
    clear_game,
    create_plan,
    fearless_locks,
    mark_game_completed,
    remove_selection,
    reopen_latest_completed_game,
    reset_plan,
    set_coach_pools,
)
from matchbraid.draft_rules.catalog import CHAMPION_IDS

TEAMS = ("synthetic-team-a", "synthetic-team-b")
CATALOG = frozenset(f"synthetic-champion-{index:02d}" for index in range(1, 61))


def _plan(best_of: int = 3) -> DraftPlan:
    return create_plan(
        session_id="synthetic-plan",
        best_of=best_of,
        team_ids=TEAMS,
        champion_ids=CATALOG,
        pools=(
            ChampionPool(TEAMS[0], Role.TOP, ("synthetic-champion-01", "synthetic-champion-02")),
            ChampionPool(TEAMS[1], Role.JUNGLE, ("synthetic-champion-11",)),
        ),
    )


def _fill_game(plan: DraftPlan, game_id: str, start: int) -> DraftPlan:
    champions = [f"synthetic-champion-{index:02d}" for index in range(start, start + 20)]
    for team, offset in ((TEAMS[0], 0), (TEAMS[1], 5)):
        for champion in champions[offset : offset + 5]:
            plan = add_selection(plan, game_id=game_id, team_id=team, action=ActionKind.BAN, champion_id=champion)
    for team, offset in ((TEAMS[0], 10), (TEAMS[1], 15)):
        for champion in champions[offset : offset + 5]:
            plan = add_selection(plan, game_id=game_id, team_id=team, action=ActionKind.PICK, champion_id=champion)
    return plan


def test_supported_series_formats_and_profile_are_explicit() -> None:
    for best_of in (1, 3, 5):
        plan = _plan(best_of)
        assert plan.best_of == best_of
        assert len(plan.games) == best_of
        assert plan.rules_profile_id == SUPPORTED_RULES_PROFILE_ID
        assert all(game.status == GameStatus.HYPOTHETICAL for game in plan.games)


def test_completed_game_picks_lock_for_both_teams() -> None:
    plan = _fill_game(_plan(3), "game-1", 1)
    plan = mark_game_completed(plan, game_id="game-1")
    confirmed, projected = fearless_locks(plan, 1)
    assert len(confirmed) == 10
    assert projected == frozenset()
    with pytest.raises(DraftRuleError) as caught:
        add_selection(
            plan,
            game_id="game-2",
            team_id=TEAMS[1],
            action=ActionKind.PICK,
            champion_id="synthetic-champion-11",
        )
    assert caught.value.issues[0].code == "fearless_champion_unavailable"


def test_hypothetical_picks_are_projected_locks_not_confirmed_locks() -> None:
    plan = _plan(3)
    plan = add_selection(
        plan, game_id="game-1", team_id=TEAMS[0], action=ActionKind.PICK, champion_id="synthetic-champion-01"
    )
    confirmed, projected = fearless_locks(plan, 1)
    assert confirmed == frozenset()
    assert projected == frozenset({"synthetic-champion-01"})
    with pytest.raises(DraftRuleError) as caught:
        add_selection(
            plan,
            game_id="game-2",
            team_id=TEAMS[1],
            action=ActionKind.PICK,
            champion_id="synthetic-champion-01",
        )
    assert caught.value.issues[0].code == "projected_fearless_champion_unavailable"
    assert caught.value.issues[0].projected is True


def test_duplicate_and_excess_selections_are_rejected() -> None:
    plan = _plan(1)
    plan = add_selection(
        plan, game_id="game-1", team_id=TEAMS[0], action=ActionKind.BAN, champion_id="synthetic-champion-01"
    )
    with pytest.raises(DraftRuleError) as caught:
        add_selection(
            plan, game_id="game-1", team_id=TEAMS[1], action=ActionKind.PICK, champion_id="synthetic-champion-01"
        )
    assert caught.value.issues[0].code == "duplicate_champion_in_game"
    for index in range(2, 6):
        plan = add_selection(
            plan,
            game_id="game-1",
            team_id=TEAMS[0],
            action=ActionKind.BAN,
            champion_id=f"synthetic-champion-{index:02d}",
        )
    with pytest.raises(DraftRuleError) as caught:
        add_selection(
            plan,
            game_id="game-1",
            team_id=TEAMS[0],
            action=ActionKind.BAN,
            champion_id="synthetic-champion-07",
        )
    assert caught.value.issues[0].code == "too_many_standard_bans"


def test_removing_and_adding_selections_keeps_identity_unique() -> None:
    plan = _plan(1)
    plan = add_selection(
        plan, game_id="game-1", team_id=TEAMS[0], action=ActionKind.PICK, champion_id="synthetic-champion-01"
    )
    plan = add_selection(
        plan, game_id="game-1", team_id=TEAMS[0], action=ActionKind.PICK, champion_id="synthetic-champion-02"
    )
    first_id = plan.games[0].selections[0].selection_id
    plan = remove_selection(plan, game_id="game-1", selection_id=first_id)
    plan = add_selection(
        plan, game_id="game-1", team_id=TEAMS[0], action=ActionKind.PICK, champion_id="synthetic-champion-03"
    )
    assert len({selection.selection_id for selection in plan.games[0].selections}) == 2


def test_editing_an_earlier_hypothetical_game_recalculates_later_games() -> None:
    plan = _plan(3)
    plan = add_selection(
        plan, game_id="game-1", team_id=TEAMS[0], action=ActionKind.PICK, champion_id="synthetic-champion-01"
    )
    plan = add_selection(
        plan, game_id="game-2", team_id=TEAMS[1], action=ActionKind.PICK, champion_id="synthetic-champion-02"
    )
    assert assess_plan(plan).valid is True
    plan = add_selection(
        plan, game_id="game-1", team_id=TEAMS[1], action=ActionKind.PICK, champion_id="synthetic-champion-02"
    )
    assessment = assess_plan(plan)
    assert assessment.valid is False
    issue = next(issue for issue in assessment.issues if issue.game_id == "game-2")
    assert issue.code == "projected_fearless_champion_unavailable"
    assert issue.projected is True
    availability = availability_for_game(plan, 1)
    assert "synthetic-champion-02" not in availability.available_champion_ids
    assert "synthetic-champion-01" in availability.projected_fearless_champion_ids


def test_completed_games_are_sequential_and_immutable() -> None:
    plan = _fill_game(_plan(3), "game-1", 1)
    with pytest.raises(DraftRuleError) as caught:
        mark_game_completed(plan, game_id="game-2")
    assert caught.value.issues[0].code == "prior_game_not_completed"
    plan = mark_game_completed(plan, game_id="game-1")
    with pytest.raises(DraftRuleError) as caught:
        add_selection(
            plan,
            game_id="game-1",
            team_id=TEAMS[0],
            action=ActionKind.PICK,
            champion_id="synthetic-champion-30",
        )
    assert caught.value.issues[0].code == "completed_game_locked"
    with pytest.raises(DraftRuleError) as caught:
        mark_game_completed(plan, game_id="game-2")
    assert caught.value.issues[0].code == "completed_game_incomplete"


def test_reopen_latest_completed_game_and_reset_preserve_pools() -> None:
    plan = _fill_game(_plan(1), "game-1", 1)
    plan = mark_game_completed(plan, game_id="game-1")
    reopened = reopen_latest_completed_game(plan)
    assert reopened.games[0].status == GameStatus.HYPOTHETICAL
    assert reopened.pools == plan.pools
    cleared = clear_game(reopened, game_id="game-1")
    assert cleared.games[0].selections == ()
    reset = reset_plan(plan)
    assert all(game.status == GameStatus.HYPOTHETICAL and not game.selections for game in reset.games)
    assert reset.pools == plan.pools


def test_availability_and_coach_pool_depletion_are_derived() -> None:
    plan = _plan(3)
    plan = add_selection(
        plan, game_id="game-1", team_id=TEAMS[0], action=ActionKind.PICK, champion_id="synthetic-champion-01"
    )
    plan = add_selection(
        plan, game_id="game-1", team_id=TEAMS[1], action=ActionKind.PICK, champion_id="synthetic-champion-02"
    )
    availability = availability_for_game(plan, 1)
    assert availability.confirmed_fearless_champion_ids == ()
    assert set(availability.projected_fearless_champion_ids) == {
        "synthetic-champion-01",
        "synthetic-champion-02",
    }
    top_pool = next(pool for pool in availability.pools if pool.team_id == TEAMS[0] and pool.role == Role.TOP)
    assert top_pool.source == "coach_authored"
    assert top_pool.remaining_champion_ids == ()
    assert top_pool.depleted is True
    jungle_pool = next(pool for pool in availability.pools if pool.team_id == TEAMS[1])
    assert jungle_pool.depleted is False


def test_complete_legal_bo5_is_possible_with_the_expanded_catalog() -> None:
    plan = create_plan(
        session_id="synthetic-bo5",
        best_of=5,
        team_ids=TEAMS,
        champion_ids=CHAMPION_IDS,
    )
    ban_champions = sorted(CHAMPION_IDS)[:10]
    pick_champions = sorted(CHAMPION_IDS)[10:60]
    for game_number in range(1, 6):
        game_id = f"game-{game_number}"
        for team_id, bans in zip(TEAMS, (ban_champions[:5], ban_champions[5:]), strict=True):
            for champion_id in bans:
                plan = add_selection(
                    plan,
                    game_id=game_id,
                    team_id=team_id,
                    action=ActionKind.BAN,
                    champion_id=champion_id,
                )
        start = (game_number - 1) * 10
        for team_id, picks in zip(
            TEAMS,
            (pick_champions[start : start + 5], pick_champions[start + 5 : start + 10]),
            strict=True,
        ):
            for champion_id in picks:
                plan = add_selection(
                    plan,
                    game_id=game_id,
                    team_id=team_id,
                    action=ActionKind.PICK,
                    champion_id=champion_id,
                )
        plan = mark_game_completed(plan, game_id=game_id)
    assessment = assess_plan(plan)
    assert assessment.valid is True
    assert [game.status for game in plan.games] == [GameStatus.COMPLETED] * 5
    confirmed, projected = fearless_locks(plan, 5)
    assert len(confirmed) == 50
    assert projected == frozenset()


def test_coach_pools_validate_team_and_catalog() -> None:
    plan = _plan(1)
    with pytest.raises(DraftRuleError) as caught:
        set_coach_pools(plan, (ChampionPool("unknown-team", Role.TOP, ("synthetic-champion-01",)),))
    assert caught.value.issues[0].code == "pool_team_not_in_plan"
    with pytest.raises(DraftRuleError) as caught:
        set_coach_pools(plan, (ChampionPool(TEAMS[0], Role.TOP, ("synthetic-champion-99",)),))
    assert caught.value.issues[0].code == "pool_champion_not_in_catalog"
