"""Deterministic comparison of two coach-authored Fearless scenarios.

Only state differences are reported: locks, availability, coach-pool remainders, and rule
findings. No effectiveness, win-probability, proficiency, or optimization score is calculated.
"""

from __future__ import annotations

from matchbraid.draft_rules.codec import assess_scenario, scenario_digest
from matchbraid.draft_rules.contracts import (
    ScenarioComparisonModel,
    ScenarioGameComparisonModel,
    ScenarioPoolComparisonModel,
    ScenarioRuleConflictModel,
    ScenarioSummaryModel,
)
from matchbraid.draft_rules.lol_fearless import DraftPlanAssessment
from matchbraid.workspaces.spec import DraftScenario


def _conflicts(assessment: DraftPlanAssessment, game_id: str) -> list[ScenarioRuleConflictModel]:
    return [
        ScenarioRuleConflictModel(
            code=issue.code,
            message=issue.message,
            game_id=game_id,
            team_id=issue.team_id,
            champion_id=issue.champion_id,
            projected=issue.projected,
        )
        for issue in assessment.issues
        if issue.game_id == game_id
    ]


def compare_scenarios(left: DraftScenario, right: DraftScenario) -> ScenarioComparisonModel:
    left_plan = assess_scenario(left)
    right_plan = assess_scenario(right)
    left_digest = scenario_digest(left)
    right_digest = scenario_digest(right)
    games: list[ScenarioGameComparisonModel] = []
    differing = 0
    game_count = max(len(left_plan.games), len(right_plan.games))
    for index in range(game_count):
        left_game = left_plan.games[index] if index < len(left_plan.games) else None
        right_game = right_plan.games[index] if index < len(right_plan.games) else None
        left_confirmed = set(left_game.confirmed_fearless_champion_ids) if left_game else set()
        right_confirmed = set(right_game.confirmed_fearless_champion_ids) if right_game else set()
        left_projected = set(left_game.projected_fearless_champion_ids) if left_game else set()
        right_projected = set(right_game.projected_fearless_champion_ids) if right_game else set()
        left_available = set(left_game.available_champion_ids) if left_game else set()
        right_available = set(right_game.available_champion_ids) if right_game else set()
        pool_keys = {
            (pool.team_id, pool.role.value)
            for source in (left_game, right_game)
            if source is not None
            for pool in source.pools
        }
        pools: list[ScenarioPoolComparisonModel] = []
        for team_id, role in sorted(pool_keys):
            left_pool = (
                next(
                    (pool for pool in left_game.pools if pool.team_id == team_id and pool.role.value == role),
                    None,
                )
                if left_game
                else None
            )
            right_pool = (
                next(
                    (pool for pool in right_game.pools if pool.team_id == team_id and pool.role.value == role),
                    None,
                )
                if right_game
                else None
            )
            left_remaining = set(left_pool.remaining_champion_ids) if left_pool else set()
            right_remaining = set(right_pool.remaining_champion_ids) if right_pool else set()
            pools.append(
                ScenarioPoolComparisonModel(
                    team_id=team_id,
                    role=role,
                    left_remaining=sorted(left_remaining),
                    right_remaining=sorted(right_remaining),
                    left_depleted=left_pool.depleted if left_pool else False,
                    right_depleted=right_pool.depleted if right_pool else False,
                    only_left=sorted(left_remaining - right_remaining),
                    only_right=sorted(right_remaining - left_remaining),
                )
            )
        left_conflicts = _conflicts(left_plan, left_game.game_id) if left_game else []
        right_conflicts = _conflicts(right_plan, right_game.game_id) if right_game else []
        comparison = ScenarioGameComparisonModel(
            game_number=index + 1,
            left_game_id=left_game.game_id if left_game else "",
            right_game_id=right_game.game_id if right_game else "",
            left_status=left.games[index].status if left_game else "not_present",
            right_status=right.games[index].status if right_game else "not_present",
            confirmed_locks_only_left=sorted(left_confirmed - right_confirmed),
            confirmed_locks_only_right=sorted(right_confirmed - left_confirmed),
            projected_locks_only_left=sorted(left_projected - right_projected),
            projected_locks_only_right=sorted(right_projected - left_projected),
            available_only_left=sorted(left_available - right_available),
            available_only_right=sorted(right_available - left_available),
            pools=pools,
            left_conflicts=left_conflicts,
            right_conflicts=right_conflicts,
        )
        games.append(comparison)
        if (
            comparison.left_status != comparison.right_status
            or comparison.confirmed_locks_only_left
            or comparison.confirmed_locks_only_right
            or comparison.projected_locks_only_left
            or comparison.projected_locks_only_right
            or comparison.available_only_left
            or comparison.available_only_right
            or comparison.left_conflicts
            or comparison.right_conflicts
            or any(pool.only_left or pool.only_right or pool.left_depleted != pool.right_depleted for pool in pools)
        ):
            differing += 1
    return ScenarioComparisonModel(
        left=ScenarioSummaryModel(
            scenario_id=left.scenario_id,
            name=left.name,
            digest=left_digest,
        ),
        right=ScenarioSummaryModel(
            scenario_id=right.scenario_id,
            name=right.name,
            digest=right_digest,
        ),
        games=games,
        left_issue_count=len(left_plan.issues),
        right_issue_count=len(right_plan.issues),
        differing_games=differing,
        evidence_ref="",
        evidence_classification="hypothetical_scenario",
    )
