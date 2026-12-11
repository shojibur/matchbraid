"""Deterministic codecs between WorkspaceSpec scenarios and the Fearless rules module."""

from __future__ import annotations

import hashlib
from typing import Literal, cast

from matchbraid.draft_rules.catalog import CATALOG_VERSION, CHAMPION_IDS
from matchbraid.draft_rules.contracts import (
    AddSelectionCommand,
    ClearGameCommand,
    DraftCommand,
    MarkCompletedCommand,
    RemoveSelectionCommand,
    ReopenLatestCommand,
    ResetPlanCommand,
    SetPoolsCommand,
)
from matchbraid.draft_rules.lol_fearless import (
    SUPPORTED_RULES_PROFILE_ID,
    ActionKind,
    ChampionPool,
    DraftPlan,
    DraftPlanAssessment,
    DraftRuleError,
    DraftSelection,
    GameStatus,
    PlannedGame,
    Role,
    RuleIssue,
    add_selection,
    assess_plan,
    clear_game,
    mark_game_completed,
    remove_selection,
    reopen_latest_completed_game,
    reset_plan,
    set_coach_pools,
)
from matchbraid.workspaces.spec import (
    DraftScenario,
    ScenarioGame,
    ScenarioPool,
    ScenarioSelection,
    canonical_json,
)


def _issue(code: str, message: str) -> RuleIssue:
    return RuleIssue(code=code, message=message)


def scenario_to_plan(scenario: DraftScenario) -> DraftPlan:
    if scenario.rules_profile_id != SUPPORTED_RULES_PROFILE_ID:
        raise DraftRuleError((_issue("unsupported_rules_profile", "The selected rules profile is not supported."),))
    if scenario.champion_catalog_version != CATALOG_VERSION:
        raise DraftRuleError(
            (_issue("unsupported_champion_catalog", "The selected champion catalog is not supported."),)
        )
    if len(scenario.games) != scenario.best_of:
        raise DraftRuleError(
            (_issue("invalid_series_length", "The scenario does not contain the configured number of games."),)
        )
    if [game.game_number for game in scenario.games] != list(range(1, scenario.best_of + 1)):
        raise DraftRuleError((_issue("invalid_game_order", "Games must be ordered consecutively from Game 1."),))
    if len(set(scenario.team_ids)) != 2:
        raise DraftRuleError((_issue("invalid_team_pairing", "A scenario requires two distinct teams."),))
    games = tuple(
        PlannedGame(
            game_id=game.game_id,
            game_number=game.game_number,
            status=GameStatus(game.status),
            blue_team_id=game.blue_team_id,
            red_team_id=game.red_team_id,
            selections=tuple(
                DraftSelection(
                    selection_id=selection.selection_id,
                    team_id=selection.team_id,
                    action=ActionKind(selection.action),
                    champion_id=selection.champion_id,
                    role=Role(selection.role) if selection.role is not None else None,
                )
                for selection in game.selections
            ),
        )
        for game in scenario.games
    )
    pools = tuple(
        ChampionPool(
            team_id=pool.team_id,
            role=Role(pool.role),
            champion_ids=tuple(pool.champion_ids),
            source=pool.source,
        )
        for pool in scenario.pools
    )
    plan = DraftPlan(
        session_id=scenario.scenario_id,
        best_of=scenario.best_of,
        team_ids=(scenario.team_ids[0], scenario.team_ids[1]),
        champion_ids=CHAMPION_IDS,
        games=games,
        pools=pools,
        rules_profile_id=scenario.rules_profile_id,
    )
    return set_coach_pools(plan, pools)


def plan_to_scenario(plan: DraftPlan, template: DraftScenario) -> DraftScenario:
    return DraftScenario(
        scenario_id=template.scenario_id,
        name=template.name,
        rules_profile_id=plan.rules_profile_id,
        champion_catalog_version=template.champion_catalog_version,
        best_of=cast(Literal[1, 3, 5], plan.best_of),
        team_ids=[plan.team_ids[0], plan.team_ids[1]],
        games=[
            ScenarioGame(
                game_id=game.game_id,
                game_number=game.game_number,
                status=game.status.value,
                blue_team_id=game.blue_team_id,
                red_team_id=game.red_team_id,
                selections=[
                    ScenarioSelection(
                        selection_id=selection.selection_id,
                        team_id=selection.team_id,
                        action=selection.action.value,
                        champion_id=selection.champion_id,
                        role=selection.role.value if selection.role is not None else None,
                    )
                    for selection in game.selections
                ],
            )
            for game in plan.games
        ],
        pools=[
            ScenarioPool(
                team_id=pool.team_id,
                role=pool.role.value,
                champion_ids=list(pool.champion_ids),
                source="coach_authored",
            )
            for pool in plan.pools
        ],
    )


def assess_scenario(scenario: DraftScenario) -> DraftPlanAssessment:
    return assess_plan(scenario_to_plan(scenario))


def scenario_digest(scenario: DraftScenario) -> str:
    content = scenario.model_dump(mode="json")
    return "sha256:" + hashlib.sha256(canonical_json(content).encode("utf-8")).hexdigest()


def apply_command(scenario: DraftScenario, command: DraftCommand) -> DraftPlan:
    plan = scenario_to_plan(scenario)
    if isinstance(command, AddSelectionCommand):
        return add_selection(
            plan,
            game_id=command.game_id,
            team_id=command.team_id,
            action=ActionKind(command.action),
            champion_id=command.champion_id,
            role=Role(command.role) if command.role is not None else None,
        )
    if isinstance(command, RemoveSelectionCommand):
        return remove_selection(plan, game_id=command.game_id, selection_id=command.selection_id)
    if isinstance(command, ClearGameCommand):
        return clear_game(plan, game_id=command.game_id)
    if isinstance(command, MarkCompletedCommand):
        return mark_game_completed(plan, game_id=command.game_id)
    if isinstance(command, ReopenLatestCommand):
        return reopen_latest_completed_game(plan)
    if isinstance(command, ResetPlanCommand):
        return reset_plan(plan)
    if isinstance(command, SetPoolsCommand):
        return set_coach_pools(
            plan,
            tuple(
                ChampionPool(
                    team_id=pool.team_id,
                    role=Role(pool.role),
                    champion_ids=tuple(pool.champion_ids),
                    source=pool.source,
                )
                for pool in command.pools
            ),
        )
    raise DraftRuleError((_issue("unsupported_command", "The requested draft command is not supported."),))
