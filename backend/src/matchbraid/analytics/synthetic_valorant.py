"""Independently authored synthetic VALORANT fixture.

No GRID records, Riot assets, or reconstructed events are used. Map geometry, teams, agents,
rounds, eliminations, economy values, cast snapshots, and operator-related events are fictional.
"""

from __future__ import annotations

import random

from matchbraid.analytics.lol_draft import ValMapCallout, ValMapRegion
from matchbraid.analytics.valorant import (
    ValAbility,
    ValAbilityCast,
    ValAgent,
    ValAgentAssignment,
    ValElimination,
    ValGame,
    ValMap,
    ValOperatorEvent,
    ValorantDataset,
    ValPlayer,
    ValRound,
    ValRoundSide,
    ValTeam,
)

DATASET_ID = "synthetic-valorant-tactical"
DATASET_VERSION = "synthetic-valorant-tactical-v1"


def _regions(*entries: tuple[str, str, list[tuple[float, float]]]) -> tuple[ValMapRegion, ...]:
    return tuple(
        ValMapRegion(
            region_id=region_id,
            name=name,
            polygon=[list(point) for point in polygon],
        )
        for region_id, name, polygon in entries
    )


def _callouts(*entries: tuple[str, float, float]) -> tuple[ValMapCallout, ...]:
    return tuple(ValMapCallout(label=label, x=x, y=y) for label, x, y in entries)


def _maps() -> tuple[ValMap, ...]:
    return (
        ValMap(
            map_id="val-map-harbor",
            name="Harbor (synthetic)",
            width=1000,
            height=1000,
            regions=_regions(
                ("harbor-a", "A Site", [(80, 80), (300, 80), (300, 280), (80, 280)]),
                ("harbor-mid", "Mid", [(360, 280), (640, 280), (640, 600), (360, 600)]),
                ("harbor-b", "B Site", [(700, 700), (920, 700), (920, 920), (700, 920)]),
                ("harbor-defense", "Defender Spawn", [(80, 760), (300, 760), (300, 920), (80, 920)]),
                ("harbor-attack", "Attacker Spawn", [(700, 80), (920, 80), (920, 280), (700, 280)]),
            ),
            callouts=_callouts(
                ("A", 190, 180),
                ("Mid", 500, 440),
                ("B", 810, 810),
                ("Defense Spawn", 190, 850),
                ("Attack Spawn", 810, 180),
            ),
        ),
        ValMap(
            map_id="val-map-canyon",
            name="Canyon (synthetic)",
            width=1200,
            height=800,
            regions=_regions(
                ("canyon-a", "A Site", [(90, 90), (340, 90), (340, 300), (90, 300)]),
                ("canyon-mid", "Mid", [(450, 160), (760, 160), (760, 620), (450, 620)]),
                ("canyon-b", "B Site", [(880, 500), (1120, 500), (1120, 720), (880, 720)]),
                ("canyon-defense", "Defender Spawn", [(90, 540), (340, 540), (340, 720), (90, 720)]),
                ("canyon-attack", "Attacker Spawn", [(880, 80), (1120, 80), (1120, 300), (880, 300)]),
            ),
            callouts=_callouts(
                ("A", 215, 195),
                ("Mid", 605, 390),
                ("B", 1000, 610),
                ("Defense Spawn", 215, 630),
                ("Attack Spawn", 1000, 190),
            ),
        ),
        ValMap(
            map_id="val-map-forge",
            name="Forge (synthetic)",
            width=900,
            height=900,
            regions=_regions(
                ("forge-a", "A Site", [(70, 70), (280, 70), (280, 260), (70, 260)]),
                ("forge-mid", "Mid", [(330, 300), (570, 300), (570, 570), (330, 570)]),
                ("forge-b", "B Site", [(640, 640), (840, 640), (840, 840), (640, 840)]),
                ("forge-defense", "Defender Spawn", [(70, 650), (280, 650), (280, 840), (70, 840)]),
                ("forge-attack", "Attacker Spawn", [(640, 70), (840, 70), (840, 260), (640, 260)]),
            ),
            callouts=_callouts(
                ("A", 175, 165),
                ("Mid", 450, 435),
                ("B", 740, 740),
                ("Defense Spawn", 175, 745),
                ("Attack Spawn", 740, 165),
            ),
        ),
    )


def _teams() -> tuple[ValTeam, ...]:
    return (
        ValTeam(team_id="val-team-vanguard", name="Vanguard (synthetic)"),
        ValTeam(team_id="val-team-northstar", name="Northstar (synthetic)"),
        ValTeam(team_id="val-team-helix", name="Helix (synthetic)"),
        ValTeam(team_id="val-team-quarry", name="Quarry (synthetic)"),
    )


def _players(teams: tuple[ValTeam, ...]) -> tuple[ValPlayer, ...]:
    roles = ("Duelist", "Controller", "Initiator", "Sentinel", "Flex")
    return tuple(
        ValPlayer(
            player_id=f"val-player-{team.team_id.removeprefix('val-team-')}-{index + 1}",
            team_id=team.team_id,
            name=f"{team.name.removesuffix(' (synthetic)')} {role} (synthetic)",
        )
        for team in teams
        for index, role in enumerate(roles)
    )


def _agents() -> tuple[ValAgent, ...]:
    return tuple(
        ValAgent(agent_id=f"val-agent-{name.lower()}", name=f"{name} (synthetic)")
        for name in ("Kestrel", "Lumen", "Mako", "Nix", "Onyx")
    )


def _abilities(agents: tuple[ValAgent, ...]) -> tuple[ValAbility, ...]:
    abilities = {
        "Kestrel": ("Kestrel Dash", "Kestrel Decoy"),
        "Lumen": ("Lumen Barrier", "Lumen Pulse"),
        "Mako": ("Mako Tide", "Mako Anchor"),
        "Nix": ("Nix Veil", "Nix Spark"),
        "Onyx": ("Onyx Stone", "Onyx Echo"),
    }
    return tuple(
        ValAbility(
            ability_id=f"val-ability-{agent.agent_id.removeprefix('val-agent-')}-{index + 1}",
            agent_id=agent.agent_id,
            name=name,
        )
        for agent in agents
        for index, name in enumerate(abilities[agent.name.removesuffix(" (synthetic)")])
    )


def _phase(round_number: int) -> str:
    if round_number <= 8:
        return "early"
    if round_number <= 16:
        return "mid"
    return "late"


def build_dataset() -> ValorantDataset:
    rng = random.Random(20261213)  # noqa: S311 - deterministic synthetic fixture only
    maps = _maps()
    teams = _teams()
    players = _players(teams)
    agents = _agents()
    abilities = _abilities(agents)
    players_by_team = {team.team_id: [player for player in players if player.team_id == team.team_id] for team in teams}
    pairings = ((0, 1), (2, 3), (0, 2), (1, 3), (0, 3), (1, 2))
    games: list[ValGame] = []
    for map_index, map_ in enumerate(maps):
        for game_index, (first, second) in enumerate(pairings):
            team_a = teams[first]
            team_b = teams[second]
            game_id = f"val-game-{map_.map_id.removeprefix('val-map-')}-{game_index + 1}"
            series_id = f"val-series-{map_index + 1}-{game_index + 1}"
            played_on = f"2026-10-{map_index * 6 + game_index + 1:02d}"
            starting_attack = team_a if game_index % 2 == 0 else team_b
            starting_defense = team_b if starting_attack == team_a else team_a
            starting_sides = (
                ValRoundSide(round_id="", team_id=starting_attack.team_id, side="attack"),
                ValRoundSide(round_id="", team_id=starting_defense.team_id, side="defense"),
            )
            assignments: list[ValAgentAssignment] = []
            for team in (team_a, team_b):
                selected_agents = rng.sample(list(agents), 5)
                for player, agent in zip(players_by_team[team.team_id], selected_agents, strict=True):
                    assignments.append(
                        ValAgentAssignment(
                            game_id=game_id,
                            team_id=team.team_id,
                            player_id=player.player_id,
                            agent_id=agent.agent_id,
                        )
                    )
            agent_by_player = {assignment.player_id: assignment.agent_id for assignment in assignments}
            rounds: list[ValRound] = []
            eliminations: list[ValElimination] = []
            casts: list[ValAbilityCast] = []
            operator_events: list[ValOperatorEvent] = []
            for round_number in range(1, 25):
                round_id = f"{game_id}-round-{round_number}"
                phase = _phase(round_number)
                first_half = round_number <= 12
                round_sides = (
                    ValRoundSide(
                        round_id=round_id,
                        team_id=starting_attack.team_id,
                        side="attack" if first_half else "defense",
                    ),
                    ValRoundSide(
                        round_id=round_id,
                        team_id=starting_defense.team_id,
                        side="defense" if first_half else "attack",
                    ),
                )
                attack_team = starting_attack if first_half else starting_defense
                defense_team = starting_defense if first_half else starting_attack
                attack_win = rng.random() < 0.52
                winner = attack_team if attack_win else defense_team
                loser = defense_team if attack_win else attack_team
                economy = tuple(
                    sorted(
                        (
                            (team_a.team_id, rng.randrange(2400, 5600, 100)),
                            (team_b.team_id, rng.randrange(2400, 5600, 100)),
                        )
                    )
                )
                rounds.append(
                    ValRound(
                        round_id=round_id,
                        game_id=game_id,
                        round_number=round_number,
                        round_phase=phase,
                        winner_team_id=winner.team_id,
                        sides=round_sides,
                        economy_credits=economy,
                    )
                )
                elimination_count = rng.choices((0, 1, 2, 3), weights=(12, 38, 32, 18))[0]
                winner_players = players_by_team[winner.team_id]
                loser_players = players_by_team[loser.team_id]
                for event_index in range(elimination_count):
                    actor = rng.choice(winner_players)
                    target = rng.choice(loser_players)
                    eliminations.append(
                        ValElimination(
                            event_id=f"{round_id}-elim-{event_index + 1}",
                            game_id=game_id,
                            round_id=round_id,
                            event_order=event_index + 1,
                            actor_player_id=actor.player_id,
                            target_player_id=target.player_id,
                            actor_team_id=winner.team_id,
                            target_team_id=loser.team_id,
                            actor_agent_id=agent_by_player[actor.player_id],
                            target_agent_id=agent_by_player[target.player_id],
                            x=round(rng.uniform(40, map_.width - 40), 2),
                            y=round(rng.uniform(40, map_.height - 40), 2),
                        )
                    )
                for cast_index in range(rng.randrange(0, 4)):
                    team = rng.choice((team_a, team_b))
                    player = rng.choice(players_by_team[team.team_id])
                    agent_id = agent_by_player[player.player_id]
                    agent_abilities = [item for item in abilities if item.agent_id == agent_id]
                    ability = rng.choice(agent_abilities)
                    side = next(item.side for item in round_sides if item.team_id == team.team_id)
                    low_quality = rng.random() < 0.08
                    in_grid = rng.random() >= 0.06
                    x = rng.uniform(0, map_.width) if in_grid else rng.uniform(-100, map_.width + 100)
                    y = rng.uniform(0, map_.height) if in_grid else rng.uniform(-100, map_.height + 100)
                    casts.append(
                        ValAbilityCast(
                            event_id=f"{round_id}-cast-{cast_index + 1}",
                            game_id=game_id,
                            round_id=round_id,
                            team_id=team.team_id,
                            player_id=player.player_id,
                            agent_id=agent_id,
                            ability_id=ability.ability_id,
                            side=side,
                            x=round(x, 2),
                            y=round(y, 2),
                            event_order=10 + cast_index,
                            quality="low_quality" if low_quality else "validated",
                            in_grid=in_grid,
                            source_ref=f"synthetic-val-cast:{round_id}:{cast_index + 1}",
                        )
                    )
                if rng.random() < 0.28:
                    team = rng.choice((team_a, team_b))
                    player = rng.choice(players_by_team[team.team_id])
                    agent_id = agent_by_player[player.player_id]
                    side = next(item.side for item in round_sides if item.team_id == team.team_id)
                    has_coordinates = rng.random() < 0.75
                    operator_events.append(
                        ValOperatorEvent(
                            event_id=f"{round_id}-operator",
                            game_id=game_id,
                            round_id=round_id,
                            team_id=team.team_id,
                            player_id=player.player_id,
                            agent_id=agent_id,
                            event_type=rng.choice(("operator_hold", "operator_damage", "operator_elimination")),
                            event_order=20,
                            side=side,
                            round_phase=phase,
                            x=round(rng.uniform(0, map_.width), 2) if has_coordinates else None,
                            y=round(rng.uniform(0, map_.height), 2) if has_coordinates else None,
                            source_ref=f"synthetic-val-operator:{round_id}",
                        )
                    )
            session_valid = not (map_index == 0 and game_index == 4)
            completed = not (map_index == 2 and game_index == 5)
            roster_complete = not (map_index == 2 and game_index == 3)
            restart_of = (
                f"val-game-{map_.map_id.removeprefix('val-map-')}-{game_index}"
                if map_index == 1 and game_index == 5
                else None
            )
            winner_team_id = max(
                (team_a, team_b),
                key=lambda team: sum(1 for round_ in rounds if round_.winner_team_id == team.team_id),
            ).team_id
            games.append(
                ValGame(
                    game_id=game_id,
                    series_id=series_id,
                    map_id=map_.map_id,
                    played_on=played_on,
                    team_ids=(team_a.team_id, team_b.team_id),
                    winner_team_id=winner_team_id,
                    starting_sides=starting_sides,
                    rounds=tuple(rounds),
                    agent_assignments=tuple(assignments),
                    eliminations=tuple(eliminations),
                    ability_casts=tuple(casts),
                    operator_events=tuple(operator_events),
                    session_valid=session_valid,
                    completed=completed,
                    restart_of=restart_of,
                    roster_complete=roster_complete,
                    source_ref=f"synthetic-val-game:{game_id}",
                )
            )
    return ValorantDataset(
        dataset_id=DATASET_ID,
        dataset_version=DATASET_VERSION,
        synthetic=True,
        maps=maps,
        teams=teams,
        players=players,
        agents=agents,
        abilities=abilities,
        games=tuple(games),
    )
