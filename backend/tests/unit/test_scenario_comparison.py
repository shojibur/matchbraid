from __future__ import annotations

from dataclasses import replace

from matchbraid.draft_rules.catalog import CATALOG_VERSION, CHAMPION_IDS
from matchbraid.draft_rules.codec import plan_to_scenario
from matchbraid.draft_rules.comparison import compare_scenarios
from matchbraid.draft_rules.lol_fearless import (
    ActionKind,
    ChampionPool,
    DraftPlan,
    DraftSelection,
    Role,
    add_selection,
    create_plan,
    mark_game_completed,
)
from matchbraid.workspaces.spec import DraftScenario, ScenarioGame

TEAMS = ("compare-team-a", "compare-team-b")


def _template(name: str) -> DraftScenario:
    return DraftScenario(
        scenario_id=name,
        name=name,
        rules_profile_id="lol-fst-2025-fearless-v1",
        champion_catalog_version=CATALOG_VERSION,
        best_of=3,
        team_ids=list(TEAMS),
        games=[
            ScenarioGame(
                game_id="game-1",
                game_number=1,
                status="hypothetical",
                blue_team_id=TEAMS[0],
                red_team_id=TEAMS[1],
                selections=[],
            )
        ],
        pools=[],
    )


def _base_plan(name: str) -> DraftPlan:
    return create_plan(
        session_id=name,
        best_of=3,
        team_ids=TEAMS,
        champion_ids=CHAMPION_IDS,
        pools=(
            ChampionPool(TEAMS[0], Role.TOP, ("synthetic-fearless-01",)),
            ChampionPool(TEAMS[1], Role.JUNGLE, ("synthetic-fearless-02", "synthetic-fearless-03")),
        ),
    )


def _scenario(name: str, plan: DraftPlan) -> DraftScenario:
    return plan_to_scenario(plan, _template(name))


def _complete_game(plan: DraftPlan, game_id: str, start: int) -> DraftPlan:
    champions = sorted(CHAMPION_IDS)
    bans = champions[start : start + 10]
    picks = champions[start + 10 : start + 20]
    for team_id, team_bans in zip(TEAMS, (bans[:5], bans[5:]), strict=True):
        for champion_id in team_bans:
            plan = add_selection(
                plan,
                game_id=game_id,
                team_id=team_id,
                action=ActionKind.BAN,
                champion_id=champion_id,
            )
    for team_id, team_picks in zip(TEAMS, (picks[:5], picks[5:]), strict=True):
        for champion_id in team_picks:
            plan = add_selection(
                plan,
                game_id=game_id,
                team_id=team_id,
                action=ActionKind.PICK,
                champion_id=champion_id,
            )
    return mark_game_completed(plan, game_id=game_id)


def test_comparison_reports_lock_availability_and_pool_differences() -> None:
    left_plan = _base_plan("left")
    left_plan = add_selection(
        left_plan,
        game_id="game-1",
        team_id=TEAMS[0],
        action=ActionKind.PICK,
        champion_id="synthetic-fearless-01",
        role=Role.TOP,
    )
    right_plan = _base_plan("right")
    right_plan = add_selection(
        right_plan,
        game_id="game-1",
        team_id=TEAMS[0],
        action=ActionKind.PICK,
        champion_id="synthetic-fearless-02",
        role=Role.TOP,
    )
    comparison = compare_scenarios(_scenario("left", left_plan), _scenario("right", right_plan))

    assert comparison.differing_games >= 1
    game_two = next(game for game in comparison.games if game.game_number == 2)
    assert "synthetic-fearless-01" in game_two.projected_locks_only_left
    assert "synthetic-fearless-02" in game_two.projected_locks_only_right
    top_pool = next(pool for pool in game_two.pools if pool.team_id == TEAMS[0] and pool.role == "top")
    assert top_pool.left_depleted is True
    assert top_pool.right_depleted is False
    assert top_pool.only_left == []
    assert "synthetic-fearless-01" in top_pool.only_right
    assert comparison.evidence_classification == "hypothetical_scenario"


def test_comparison_reports_rule_conflicts_without_effectiveness_scores() -> None:
    left_plan = _base_plan("left")
    left_plan = add_selection(
        left_plan,
        game_id="game-1",
        team_id=TEAMS[0],
        action=ActionKind.PICK,
        champion_id="synthetic-fearless-01",
        role=Role.TOP,
    )
    right_plan = _base_plan("right")
    right_plan = add_selection(
        right_plan,
        game_id="game-1",
        team_id=TEAMS[0],
        action=ActionKind.PICK,
        champion_id="synthetic-fearless-02",
        role=Role.TOP,
    )
    illegal_game = replace(
        right_plan.games[1],
        selections=(
            DraftSelection(
                selection_id="illegal-projection",
                team_id=TEAMS[1],
                action=ActionKind.PICK,
                champion_id="synthetic-fearless-02",
            ),
        ),
    )
    right_plan = replace(
        right_plan,
        games=(right_plan.games[0], illegal_game, right_plan.games[2]),
    )
    comparison = compare_scenarios(_scenario("left", left_plan), _scenario("right", right_plan))
    game_two = next(game for game in comparison.games if game.game_number == 2)
    assert any(conflict.code == "projected_fearless_champion_unavailable" for conflict in game_two.right_conflicts)
    assert comparison.right_issue_count > 0
    assert comparison.left_issue_count == 0
    assert not hasattr(comparison, "win_probability")
    assert not hasattr(comparison, "effectiveness_score")


def test_completed_games_contribute_confirmed_lock_differences() -> None:
    left_plan = _complete_game(_base_plan("left"), "game-1", 0)
    right_plan = _complete_game(_base_plan("right"), "game-1", 20)
    comparison = compare_scenarios(_scenario("left", left_plan), _scenario("right", right_plan))
    game_two = next(game for game in comparison.games if game.game_number == 2)
    left_picks = {f"synthetic-fearless-{index:02d}" for index in range(11, 21)}
    right_picks = {f"synthetic-fearless-{index:02d}" for index in range(31, 41)}
    assert left_picks <= set(game_two.confirmed_locks_only_left)
    assert right_picks <= set(game_two.confirmed_locks_only_right)
