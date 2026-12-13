"""Synthetic and coach-authored source options for Decision Drills."""

from __future__ import annotations

from matchbraid.analytics.lol_draft import DraftDataset
from matchbraid.analytics.synthetic_lol_draft import load as load_lol_dataset
from matchbraid.analytics.synthetic_valorant import build_dataset as build_valorant_dataset
from matchbraid.coaching.models import (
    DrillEvent,
    DrillSourceKind,
    DrillSourceOption,
    DrillSourceType,
)
from matchbraid.registries import GameId
from matchbraid.workspaces.spec import DraftScenario
from matchbraid.workspaces.store import WorkspaceStore


def _lol_actions(dataset: DraftDataset, game_id: str) -> list[DrillEvent]:
    teams = {team.team_id: team.name for team in dataset.teams}
    champions = {champion.champion_id: champion.name for champion in dataset.champions}
    actions = sorted(
        (action for action in dataset.actions if action.game_id == game_id),
        key=lambda action: action.sequence,
    )
    return [
        DrillEvent(
            sequence=action.sequence,
            label=(
                f"{teams.get(action.team_id, action.team_id)} {action.action_type} "
                f"{champions.get(action.champion_id, action.champion_id)}"
            ),
            kind=action.action_type,
            team_id=action.team_id,
            champion_id=action.champion_id,
            source_ref=action.source_ref,
        )
        for action in actions
    ]


def _scenario_events(scenario: DraftScenario) -> list[DrillEvent]:
    events: list[DrillEvent] = []
    sequence = 1
    for game in scenario.games:
        for selection in game.selections:
            events.append(
                DrillEvent(
                    sequence=sequence,
                    label=f"Game {game.game_number}: {selection.team_id} {selection.action} {selection.champion_id}",
                    kind=f"coach_authored_{selection.action}",
                    team_id=selection.team_id,
                    champion_id=selection.champion_id,
                    source_ref=f"scenario:{scenario.scenario_id}:{selection.selection_id}",
                )
            )
            sequence += 1
    return events


def source_options(*, game: GameId, workspaces: WorkspaceStore, limit: int = 80) -> list[DrillSourceOption]:
    options: list[DrillSourceOption] = []
    if game == "lol":
        lol_dataset = load_lol_dataset()
        for game_record in lol_dataset.games:
            event_count = sum(1 for action in lol_dataset.actions if action.game_id == game_record.game_id)
            if event_count == 0:
                continue
            options.append(
                DrillSourceOption(
                    game=game,
                    source_type="match",
                    source_id=f"lol-match:{game_record.game_id}",
                    source_kind="recorded_synthetic",
                    label=f"Synthetic match {game_record.series_id} · game {game_record.game_id}",
                    source_version=lol_dataset.dataset_version,
                    event_count=event_count,
                )
            )
        for workspace in workspaces.list(game="lol", query=None, page_size=100, cursor=None)[0]:
            for scenario in workspace.spec.scenarios:
                options.append(
                    DrillSourceOption(
                        game=game,
                        source_type="draft_scenario",
                        source_id=f"scenario:{workspace.id}:{scenario.scenario_id}",
                        source_kind="coach_authored",
                        label=f"Hypothetical draft · {scenario.name} ({workspace.title})",
                        source_version=workspace.content_digest,
                        event_count=sum(len(game.selections) for game in scenario.games),
                    )
                )
    else:
        valorant_dataset = build_valorant_dataset()
        for val_game in valorant_dataset.games:
            val_map = next(item for item in valorant_dataset.maps if item.map_id == val_game.map_id)
            event_count = len(val_game.eliminations) + len(val_game.ability_casts) + len(val_game.operator_events)
            options.append(
                DrillSourceOption(
                    game=game,
                    source_type="match",
                    source_id=f"valorant-match:{val_game.game_id}",
                    source_kind="recorded_synthetic",
                    label=f"Synthetic {val_map.name} · {val_game.game_id}",
                    source_version=valorant_dataset.dataset_version,
                    event_count=event_count,
                )
            )
            for round_ in val_game.rounds[:12]:
                round_events = (
                    sum(1 for event in val_game.eliminations if event.round_id == round_.round_id)
                    + sum(1 for event in val_game.ability_casts if event.round_id == round_.round_id)
                    + sum(1 for event in val_game.operator_events if event.round_id == round_.round_id)
                )
                options.append(
                    DrillSourceOption(
                        game=game,
                        source_type="round",
                        source_id=f"valorant-round:{round_.round_id}",
                        source_kind="recorded_synthetic",
                        label=f"Synthetic round {round_.round_number} · {val_game.game_id}",
                        source_version=valorant_dataset.dataset_version,
                        event_count=round_events,
                    )
                )
    return options[:limit]


def source_detail(
    *, game: GameId, source_type: DrillSourceType, source_id: str, workspaces: WorkspaceStore
) -> tuple[DrillSourceKind, DrillSourceType, str, str, str, list[DrillEvent]] | None:
    if source_type == "draft_scenario" and source_id.startswith("scenario:"):
        _, workspace_id, scenario_id = source_id.split(":", 2)
        try:
            workspace = workspaces.get(workspace_id)
        except Exception:
            return None
        scenario = next((item for item in workspace.spec.scenarios if item.scenario_id == scenario_id), None)
        if scenario is None:
            return None
        return (
            "coach_authored",
            source_type,
            source_id,
            f"Hypothetical draft · {scenario.name}",
            workspace.content_digest,
            _scenario_events(scenario),
        )
    if game == "lol" and source_type == "match" and source_id.startswith("lol-match:"):
        dataset = load_lol_dataset()
        game_id = source_id.removeprefix("lol-match:")
        game_record = next((item for item in dataset.games if item.game_id == game_id), None)
        if game_record is None:
            return None
        return (
            "recorded_synthetic",
            source_type,
            source_id,
            f"Synthetic match {game_record.series_id}",
            dataset.dataset_version,
            _lol_actions(dataset, game_id),
        )
    if game == "valorant" and source_id.startswith("valorant-match:"):
        valorant_dataset = build_valorant_dataset()
        game_id = source_id.removeprefix("valorant-match:")
        val_game = next((item for item in valorant_dataset.games if item.game_id == game_id), None)
        if val_game is None:
            return None
        events: list[DrillEvent] = []
        sequence = 1
        for round_ in val_game.rounds:
            round_events: list[tuple[int, DrillEvent]] = []
            for elim_event in val_game.eliminations:
                if elim_event.round_id == round_.round_id:
                    round_events.append(
                        (
                            elim_event.event_order,
                            DrillEvent(
                                sequence=0,
                                label=(
                                    f"R{round_.round_number} elimination · {elim_event.actor_player_id} "
                                    f"eliminated {elim_event.target_player_id}"
                                ),
                                kind="elimination",
                                team_id=elim_event.actor_team_id,
                                agent_id=elim_event.actor_agent_id,
                                source_ref=f"synthetic-val-elim:{elim_event.event_id}",
                            ),
                        )
                    )
            for cast_event in val_game.ability_casts:
                if cast_event.round_id == round_.round_id:
                    round_events.append(
                        (
                            cast_event.event_order,
                            DrillEvent(
                                sequence=0,
                                label=f"R{round_.round_number} cast · {cast_event.player_id} · {cast_event.ability_id}",
                                kind="ability_cast",
                                team_id=cast_event.team_id,
                                agent_id=cast_event.agent_id,
                                source_ref=cast_event.source_ref,
                            ),
                        )
                    )
            for operator_event in val_game.operator_events:
                if operator_event.round_id == round_.round_id:
                    round_events.append(
                        (
                            operator_event.event_order,
                            DrillEvent(
                                sequence=0,
                                label=(
                                    f"R{round_.round_number} operator · {operator_event.player_id} "
                                    f"· {operator_event.event_type}"
                                ),
                                kind="operator_event",
                                team_id=operator_event.team_id,
                                agent_id=operator_event.agent_id,
                                source_ref=operator_event.source_ref,
                            ),
                        )
                    )
            for _order, event in sorted(round_events, key=lambda item: item[0]):
                events.append(event.model_copy(update={"sequence": sequence}))
                sequence += 1
        return (
            "recorded_synthetic",
            source_type,
            source_id,
            f"Synthetic map {val_game.game_id}",
            valorant_dataset.dataset_version,
            events,
        )
    if game == "valorant" and source_id.startswith("valorant-round:"):
        valorant_dataset = build_valorant_dataset()
        round_id = source_id.removeprefix("valorant-round:")
        for val_game in valorant_dataset.games:
            found_round = next((item for item in val_game.rounds if item.round_id == round_id), None)
            if found_round is None:
                continue
            events = []
            sequence = 1
            round_event_items: list[tuple[int, DrillEvent]] = []
            for elim_event in val_game.eliminations:
                if elim_event.round_id == found_round.round_id:
                    round_event_items.append(
                        (
                            elim_event.event_order,
                            DrillEvent(
                                sequence=0,
                                label=(
                                    f"R{found_round.round_number} elimination · "
                                    f"{elim_event.actor_player_id} eliminated "
                                    f"{elim_event.target_player_id}"
                                ),
                                kind="elimination",
                                team_id=elim_event.actor_team_id,
                                agent_id=elim_event.actor_agent_id,
                                source_ref=f"synthetic-val-elim:{elim_event.event_id}",
                            ),
                        )
                    )
            for cast_event in val_game.ability_casts:
                if cast_event.round_id == found_round.round_id:
                    round_event_items.append(
                        (
                            cast_event.event_order,
                            DrillEvent(
                                sequence=0,
                                label=(
                                    f"R{found_round.round_number} cast · {cast_event.player_id} "
                                    f"· {cast_event.ability_id}"
                                ),
                                kind="ability_cast",
                                team_id=cast_event.team_id,
                                agent_id=cast_event.agent_id,
                                source_ref=cast_event.source_ref,
                            ),
                        )
                    )
            for operator_event in val_game.operator_events:
                if operator_event.round_id == found_round.round_id:
                    round_event_items.append(
                        (
                            operator_event.event_order,
                            DrillEvent(
                                sequence=0,
                                label=(
                                    f"R{found_round.round_number} operator · "
                                    f"{operator_event.player_id} · {operator_event.event_type}"
                                ),
                                kind="operator_event",
                                team_id=operator_event.team_id,
                                agent_id=operator_event.agent_id,
                                source_ref=operator_event.source_ref,
                            ),
                        )
                    )
            for _order, event in sorted(round_event_items, key=lambda item: item[0]):
                events.append(event.model_copy(update={"sequence": sequence}))
                sequence += 1
            return (
                "recorded_synthetic",
                source_type,
                source_id,
                f"Synthetic round {found_round.round_number} · {val_game.game_id}",
                valorant_dataset.dataset_version,
                events,
            )
    return None
