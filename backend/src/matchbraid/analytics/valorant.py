"""VALORANT synthetic dataset contracts and analytical implementation.

All records are independently authored synthetic fixtures. Real GRID event reconstruction is not
implemented; registry metadata availability for every VALORANT metric stays unavailable.
"""

from __future__ import annotations

import hashlib
import json
from collections import defaultdict
from dataclasses import dataclass
from typing import Literal

from pydantic import BaseModel, ConfigDict

from matchbraid.analytics.lol_draft import (
    FilterOption,
    MetricSourceReference,
    ValAbilityCastResult,
    ValAbilityCastRow,
    ValAgentCompositionResult,
    ValAgentCompositionRow,
    ValAgentUsageRow,
    ValDensityCell,
    ValEconomyResult,
    ValEconomyRow,
    ValFirstEliminationResult,
    ValFirstEliminationRow,
    ValMapCallout,
    ValMapGeometry,
    ValMapPerformanceResult,
    ValMapRegion,
    ValMapRow,
    ValOperatorDistributionRow,
    ValOperatorEventResult,
    ValOperatorEventRow,
    ValOpponentPerformanceResult,
    ValOpponentPerformanceRow,
    ValorantSampleSummary,
    ValorantSourceReference,
    ValRoundOutcomeRow,
    ValRoundOutcomesResult,
    ValRoundSidePerformanceResult,
    ValRoundTrendRow,
    ValSidePerformanceRow,
)
from matchbraid.analytics.store import AnalyticsStore, RegisteredQuery, TableDefinition

_CONFIG = ConfigDict(frozen=True, extra="forbid", strict=True)


class ValTeam(BaseModel):
    model_config = _CONFIG

    team_id: str
    name: str


class ValPlayer(BaseModel):
    model_config = _CONFIG

    player_id: str
    team_id: str
    name: str


class ValAgent(BaseModel):
    model_config = _CONFIG

    agent_id: str
    name: str


class ValAbility(BaseModel):
    model_config = _CONFIG

    ability_id: str
    agent_id: str
    name: str


class ValMap(BaseModel):
    model_config = _CONFIG

    map_id: str
    name: str
    width: float
    height: float
    regions: tuple[ValMapRegion, ...]
    callouts: tuple[ValMapCallout, ...]


class ValRoundSide(BaseModel):
    model_config = _CONFIG

    round_id: str
    team_id: str
    side: Literal["attack", "defense"]


class ValRound(BaseModel):
    model_config = _CONFIG

    round_id: str
    game_id: str
    round_number: int
    round_phase: str
    winner_team_id: str
    sides: tuple[ValRoundSide, ...]
    economy_credits: tuple[tuple[str, int], ...]


class ValAgentAssignment(BaseModel):
    model_config = _CONFIG

    game_id: str
    team_id: str
    player_id: str
    agent_id: str


class ValElimination(BaseModel):
    model_config = _CONFIG

    event_id: str
    game_id: str
    round_id: str
    event_order: int
    actor_player_id: str
    target_player_id: str
    actor_team_id: str
    target_team_id: str
    actor_agent_id: str
    target_agent_id: str
    x: float | None
    y: float | None


class ValAbilityCast(BaseModel):
    model_config = _CONFIG

    event_id: str
    game_id: str
    round_id: str
    team_id: str
    player_id: str
    agent_id: str
    ability_id: str
    side: Literal["attack", "defense"]
    x: float
    y: float
    event_order: int
    quality: Literal["validated", "low_quality"]
    in_grid: bool
    location_semantics: Literal["cast_location"] = "cast_location"
    source_ref: str


class ValOperatorEvent(BaseModel):
    model_config = _CONFIG

    event_id: str
    game_id: str
    round_id: str
    team_id: str
    player_id: str
    agent_id: str
    event_type: Literal["operator_hold", "operator_damage", "operator_elimination"]
    event_order: int
    side: Literal["attack", "defense"]
    round_phase: str
    x: float | None
    y: float | None
    location_semantics: Literal["operator_event_location"] = "operator_event_location"
    source_ref: str


class ValGame(BaseModel):
    model_config = _CONFIG

    game_id: str
    series_id: str
    map_id: str
    played_on: str
    team_ids: tuple[str, str]
    winner_team_id: str
    starting_sides: tuple[ValRoundSide, ...]
    rounds: tuple[ValRound, ...]
    agent_assignments: tuple[ValAgentAssignment, ...]
    eliminations: tuple[ValElimination, ...]
    ability_casts: tuple[ValAbilityCast, ...]
    operator_events: tuple[ValOperatorEvent, ...]
    session_valid: bool = True
    completed: bool = True
    restart_of: str | None = None
    roster_complete: bool = True
    source_ref: str


class ValorantDataset(BaseModel):
    model_config = _CONFIG

    dataset_id: str
    dataset_version: str
    synthetic: bool
    maps: tuple[ValMap, ...]
    teams: tuple[ValTeam, ...]
    players: tuple[ValPlayer, ...]
    agents: tuple[ValAgent, ...]
    abilities: tuple[ValAbility, ...]
    games: tuple[ValGame, ...]


@dataclass(frozen=True)
class ValorantRun:
    result: (
        ValMapPerformanceResult
        | ValAgentCompositionResult
        | ValRoundSidePerformanceResult
        | ValOpponentPerformanceResult
        | ValRoundOutcomesResult
        | ValFirstEliminationResult
        | ValEconomyResult
        | ValAbilityCastResult
        | ValOperatorEventResult
    )
    source_references: list[MetricSourceReference]
    source_references_truncated: bool


_VALORANT_TABLES = {
    "maps": TableDefinition(
        "val_maps", (("map_id", "VARCHAR"), ("name", "VARCHAR"), ("width", "DOUBLE"), ("height", "DOUBLE"))
    ),
    "regions": TableDefinition(
        "val_map_regions",
        (
            ("map_id", "VARCHAR"),
            ("region_id", "VARCHAR"),
            ("name", "VARCHAR"),
            ("polygon_json", "VARCHAR"),
        ),
    ),
    "teams": TableDefinition("val_teams", (("team_id", "VARCHAR"), ("name", "VARCHAR"))),
    "players": TableDefinition("val_players", (("player_id", "VARCHAR"), ("team_id", "VARCHAR"), ("name", "VARCHAR"))),
    "agents": TableDefinition("val_agents", (("agent_id", "VARCHAR"), ("name", "VARCHAR"))),
    "abilities": TableDefinition(
        "val_abilities", (("ability_id", "VARCHAR"), ("agent_id", "VARCHAR"), ("name", "VARCHAR"))
    ),
    "games": TableDefinition(
        "val_games",
        (
            ("game_id", "VARCHAR"),
            ("series_id", "VARCHAR"),
            ("map_id", "VARCHAR"),
            ("played_on", "VARCHAR"),
            ("winner_team_id", "VARCHAR"),
            ("session_valid", "BOOLEAN"),
            ("completed", "BOOLEAN"),
            ("restart_of", "VARCHAR"),
            ("roster_complete", "BOOLEAN"),
            ("source_ref", "VARCHAR"),
        ),
    ),
    "game_teams": TableDefinition(
        "val_game_teams",
        (
            ("game_id", "VARCHAR"),
            ("team_id", "VARCHAR"),
            ("starting_side", "VARCHAR"),
        ),
    ),
    "rounds": TableDefinition(
        "val_rounds",
        (
            ("round_id", "VARCHAR"),
            ("game_id", "VARCHAR"),
            ("round_number", "INTEGER"),
            ("round_phase", "VARCHAR"),
            ("winner_team_id", "VARCHAR"),
        ),
    ),
    "round_sides": TableDefinition(
        "val_round_sides",
        (("round_id", "VARCHAR"), ("team_id", "VARCHAR"), ("side", "VARCHAR")),
    ),
    "assignments": TableDefinition(
        "val_agent_assignments",
        (
            ("game_id", "VARCHAR"),
            ("team_id", "VARCHAR"),
            ("player_id", "VARCHAR"),
            ("agent_id", "VARCHAR"),
        ),
    ),
    "eliminations": TableDefinition(
        "val_eliminations",
        (
            ("event_id", "VARCHAR"),
            ("game_id", "VARCHAR"),
            ("round_id", "VARCHAR"),
            ("event_order", "INTEGER"),
            ("actor_player_id", "VARCHAR"),
            ("target_player_id", "VARCHAR"),
            ("actor_team_id", "VARCHAR"),
            ("target_team_id", "VARCHAR"),
            ("actor_agent_id", "VARCHAR"),
            ("target_agent_id", "VARCHAR"),
            ("x", "DOUBLE"),
            ("y", "DOUBLE"),
        ),
    ),
    "casts": TableDefinition(
        "val_ability_casts",
        (
            ("event_id", "VARCHAR"),
            ("game_id", "VARCHAR"),
            ("round_id", "VARCHAR"),
            ("team_id", "VARCHAR"),
            ("player_id", "VARCHAR"),
            ("agent_id", "VARCHAR"),
            ("ability_id", "VARCHAR"),
            ("side", "VARCHAR"),
            ("x", "DOUBLE"),
            ("y", "DOUBLE"),
            ("quality", "VARCHAR"),
            ("in_grid", "BOOLEAN"),
            ("location_semantics", "VARCHAR"),
            ("source_ref", "VARCHAR"),
        ),
    ),
    "operator_events": TableDefinition(
        "val_operator_events",
        (
            ("event_id", "VARCHAR"),
            ("game_id", "VARCHAR"),
            ("round_id", "VARCHAR"),
            ("team_id", "VARCHAR"),
            ("player_id", "VARCHAR"),
            ("agent_id", "VARCHAR"),
            ("event_type", "VARCHAR"),
            ("side", "VARCHAR"),
            ("round_phase", "VARCHAR"),
            ("x", "DOUBLE"),
            ("y", "DOUBLE"),
            ("location_semantics", "VARCHAR"),
            ("source_ref", "VARCHAR"),
        ),
    ),
    "economy": TableDefinition(
        "val_round_economy",
        (("round_id", "VARCHAR"), ("team_id", "VARCHAR"), ("credits", "INTEGER")),
    ),
}


def _dataset_digest(dataset: ValorantDataset) -> str:
    payload = dataset.model_dump(mode="json")
    return (
        "sha256:"
        + hashlib.sha256(json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")).hexdigest()
    )


def _point_in_polygon(x: float, y: float, polygon: list[list[float]]) -> bool:
    inside = False
    for index, (x1, y1) in enumerate(polygon):
        x2, y2 = polygon[(index + 1) % len(polygon)]
        if (y1 > y) != (y2 > y) and x < (x2 - x1) * (y - y1) / ((y2 - y1) or 1e-9) + x1:
            inside = not inside
    return inside


def _rate(wins: int, games: int) -> float:
    return wins / games if games else 0.0


def _side(value: str | None) -> Literal["attack", "defense", "unknown"]:
    if value == "attack":
        return "attack"
    if value == "defense":
        return "defense"
    return "unknown"


def _phase(round_number: int) -> str:
    if round_number <= 8:
        return "early"
    if round_number <= 16:
        return "mid"
    return "late"


class ValorantAnalytics:
    """Analytical implementation for the independently authored synthetic VALORANT fixture."""

    def __init__(self, dataset: ValorantDataset, *, store: AnalyticsStore | None = None) -> None:
        self.dataset = dataset
        self.dataset_id = dataset.dataset_id
        self.dataset_version = dataset.dataset_version
        self.synthetic = dataset.synthetic
        self.dataset_digest = _dataset_digest(dataset)
        self._store = store or AnalyticsStore()
        self._maps = {item.map_id: item for item in dataset.maps}
        self._teams = {item.team_id: item for item in dataset.teams}
        self._players = {item.player_id: item for item in dataset.players}
        self._agents = {item.agent_id: item for item in dataset.agents}
        self._abilities = {item.ability_id: item for item in dataset.abilities}
        self._games = {game.game_id: game for game in dataset.games}
        self._rounds = {(round_.game_id, round_.round_id): round_ for game in dataset.games for round_ in game.rounds}
        self._populate()

    def _populate(self) -> None:
        self._store.create_table(
            _VALORANT_TABLES["maps"],
            [(item.map_id, item.name, item.width, item.height) for item in self.dataset.maps],
        )
        self._store.create_table(
            _VALORANT_TABLES["regions"],
            [
                (item.map_id, region.region_id, region.name, json.dumps(region.polygon))
                for item in self.dataset.maps
                for region in item.regions
            ],
        )
        self._store.create_table(_VALORANT_TABLES["teams"], [(item.team_id, item.name) for item in self.dataset.teams])
        self._store.create_table(
            _VALORANT_TABLES["players"],
            [(item.player_id, item.team_id, item.name) for item in self.dataset.players],
        )
        self._store.create_table(
            _VALORANT_TABLES["agents"], [(item.agent_id, item.name) for item in self.dataset.agents]
        )
        self._store.create_table(
            _VALORANT_TABLES["abilities"],
            [(item.ability_id, item.agent_id, item.name) for item in self.dataset.abilities],
        )
        self._store.create_table(
            _VALORANT_TABLES["games"],
            [
                (
                    game.game_id,
                    game.series_id,
                    game.map_id,
                    game.played_on,
                    game.winner_team_id,
                    game.session_valid,
                    game.completed,
                    game.restart_of,
                    game.roster_complete,
                    game.source_ref,
                )
                for game in self.dataset.games
            ],
        )
        self._store.create_table(
            _VALORANT_TABLES["game_teams"],
            [(game.game_id, side.team_id, side.side) for game in self.dataset.games for side in game.starting_sides],
        )
        self._store.create_table(
            _VALORANT_TABLES["rounds"],
            [
                (round_.round_id, round_.game_id, round_.round_number, round_.round_phase, round_.winner_team_id)
                for game in self.dataset.games
                for round_ in game.rounds
            ],
        )
        self._store.create_table(
            _VALORANT_TABLES["round_sides"],
            [
                (round_.round_id, side.team_id, side.side)
                for game in self.dataset.games
                for round_ in game.rounds
                for side in round_.sides
            ],
        )
        self._store.create_table(
            _VALORANT_TABLES["assignments"],
            [
                (assignment.game_id, assignment.team_id, assignment.player_id, assignment.agent_id)
                for game in self.dataset.games
                for assignment in game.agent_assignments
            ],
        )
        self._store.create_table(
            _VALORANT_TABLES["eliminations"],
            [
                (
                    event.event_id,
                    event.game_id,
                    event.round_id,
                    event.event_order,
                    event.actor_player_id,
                    event.target_player_id,
                    event.actor_team_id,
                    event.target_team_id,
                    event.actor_agent_id,
                    event.target_agent_id,
                    event.x,
                    event.y,
                )
                for game in self.dataset.games
                for event in game.eliminations
            ],
        )
        self._store.create_table(
            _VALORANT_TABLES["casts"],
            [
                (
                    event.event_id,
                    event.game_id,
                    event.round_id,
                    event.team_id,
                    event.player_id,
                    event.agent_id,
                    event.ability_id,
                    event.side,
                    event.x,
                    event.y,
                    event.quality,
                    event.in_grid,
                    event.location_semantics,
                    event.source_ref,
                )
                for game in self.dataset.games
                for event in game.ability_casts
            ],
        )
        self._store.create_table(
            _VALORANT_TABLES["operator_events"],
            [
                (
                    event.event_id,
                    event.game_id,
                    event.round_id,
                    event.team_id,
                    event.player_id,
                    event.agent_id,
                    event.event_type,
                    event.side,
                    event.round_phase,
                    event.x,
                    event.y,
                    event.location_semantics,
                    event.source_ref,
                )
                for game in self.dataset.games
                for event in game.operator_events
            ],
        )
        self._store.create_table(
            _VALORANT_TABLES["economy"],
            [
                (round_.round_id, team_id, credits)
                for game in self.dataset.games
                for round_ in game.rounds
                for team_id, credits in round_.economy_credits
            ],
        )

    def filter_options(self) -> dict[str, list[FilterOption]]:
        teams = [
            FilterOption(value=team_id, label=name)
            for team_id, name in self._store.fetch(
                RegisteredQuery("valorant.team-options.v1", "SELECT team_id, name FROM val_teams ORDER BY name"),
                {},
            )
        ]
        maps = [
            FilterOption(value=map_id, label=name)
            for map_id, name in self._store.fetch(
                RegisteredQuery("valorant.map-options.v1", "SELECT map_id, name FROM val_maps ORDER BY name"),
                {},
            )
        ]
        players = [
            FilterOption(value=player_id, label=f"{name} · {self._teams[team_id].name}")
            for player_id, team_id, name in self._store.fetch(
                RegisteredQuery(
                    "valorant.player-options.v1",
                    "SELECT player_id, team_id, name FROM val_players ORDER BY name, player_id",
                ),
                {},
            )
        ]
        agents = [
            FilterOption(value=agent_id, label=name)
            for agent_id, name in self._store.fetch(
                RegisteredQuery("valorant.agent-options.v1", "SELECT agent_id, name FROM val_agents ORDER BY name"),
                {},
            )
        ]
        abilities = [
            FilterOption(value=ability_id, label=name)
            for ability_id, name in self._store.fetch(
                RegisteredQuery(
                    "valorant.ability-options.v1", "SELECT ability_id, name FROM val_abilities ORDER BY name"
                ),
                {},
            )
        ]
        sides = [FilterOption(value="attack", label="Attack"), FilterOption(value="defense", label="Defense")]
        rounds = [FilterOption(value=str(number), label=f"Round {number}") for number in range(1, 25)]
        phases = [
            FilterOption(value="early", label="Early (1-8)"),
            FilterOption(value="mid", label="Mid (9-16)"),
            FilterOption(value="late", label="Late (17+)"),
        ]
        return {
            "team": teams,
            "opponent": teams,
            "map": maps,
            "player": players,
            "comparison_player": players,
            "agent": agents,
            "comparison_agent": agents,
            "ability": abilities,
            "comparison_ability": abilities,
            "side": sides,
            "round": rounds,
            "round_phase": phases,
        }

    def _eligible_games(
        self,
        *,
        map_id: str | None,
        team: str | None,
        opponent: str | None,
        require_roster: bool = False,
    ) -> tuple[list[ValGame], list[tuple[ValGame, str]]]:
        eligible: list[ValGame] = []
        excluded: list[tuple[ValGame, str]] = []
        for game in self.dataset.games:
            if map_id is not None and game.map_id != map_id:
                continue
            if team is not None and team not in game.team_ids:
                continue
            if opponent is not None and (team is None or opponent not in game.team_ids or opponent == team):
                continue
            if not game.session_valid:
                excluded.append((game, "session_invalid"))
            elif not game.completed:
                excluded.append((game, "map_incomplete"))
            elif game.restart_of is not None:
                excluded.append((game, "restart_superseded"))
            elif require_roster and not game.roster_complete:
                excluded.append((game, "roster_incomplete"))
            else:
                eligible.append(game)
        return eligible, excluded

    def _sample(
        self,
        *,
        in_scope: list[ValGame],
        eligible: list[ValGame],
        excluded: list[tuple[ValGame, str]],
        counted_events: int,
        event_exclusions: dict[str, int] | None = None,
    ) -> ValorantSampleSummary:
        reasons: dict[str, int] = defaultdict(int)
        for _game, reason in excluded:
            reasons[reason] += 1
        descriptions = {
            "session_invalid": "The map session is not valid.",
            "map_incomplete": "The map is not completed.",
            "restart_superseded": "The map was superseded by a restart.",
            "roster_incomplete": "The map roster is incomplete.",
            "spatial_quality": "The cast snapshot failed spatial quality checks.",
            "out_of_grid": "The cast snapshot is outside the map grid.",
            "missing_coordinates": "The event has no recorded coordinates.",
        }
        from matchbraid.analytics.lol_draft import ValorantExclusionCount

        event_exclusions = event_exclusions or {}
        return ValorantSampleSummary(
            in_scope_game_count=len(in_scope),
            eligible_game_count=len(eligible),
            excluded_game_count=len(in_scope) - len(eligible),
            coverage_numerator=len(eligible),
            coverage_denominator=len(in_scope),
            counted_events=counted_events,
            duplicate_records_ignored=0,
            eligible_series_count=len({game.series_id for game in eligible}),
            map_names=sorted({self._maps[game.map_id].name for game in eligible}),
            first_played_on=min((game.played_on for game in eligible), default=None),
            last_played_on=max((game.played_on for game in eligible), default=None),
            exclusion_reasons=[
                ValorantExclusionCount(
                    code=reason,
                    game_count=count,
                    description=descriptions.get(reason, "The record is excluded."),
                )
                for reason, count in sorted(reasons.items())
            ],
            excluded_event_count=sum(event_exclusions.values()),
            event_exclusion_reasons=[
                ValorantExclusionCount(
                    code=reason,
                    game_count=count,
                    description=descriptions.get(reason, "The event is excluded."),
                )
                for reason, count in sorted(event_exclusions.items())
            ],
        )

    def _references(
        self, games: list[ValGame], *, event_refs: list[str] | None = None
    ) -> tuple[list[MetricSourceReference], bool]:
        refs: list[MetricSourceReference] = [
            ValorantSourceReference(ref=game.source_ref, status="eligible") for game in games[:40]
        ]
        if event_refs:
            refs.extend(ValorantSourceReference(ref=ref, status="eligible") for ref in event_refs[:40])
        return refs[:40], len(games) + len(event_refs or []) > 40

    def _team_name(self, team_id: str) -> str:
        team = self._teams.get(team_id)
        return team.name if team else team_id

    def _player_name(self, player_id: str) -> str:
        player = self._players.get(player_id)
        return player.name if player else player_id

    def _agent_name(self, agent_id: str) -> str:
        agent = self._agents.get(agent_id)
        return agent.name if agent else agent_id

    def _ability_name(self, ability_id: str) -> str:
        ability = self._abilities.get(ability_id)
        return ability.name if ability else ability_id

    def _map_name(self, map_id: str) -> str:
        map_ = self._maps.get(map_id)
        return map_.name if map_ else map_id

    def _geometry(self, map_id: str | None) -> ValMapGeometry | None:
        if map_id is None:
            return None
        map_ = self._maps.get(map_id)
        if map_ is None:
            return None
        return ValMapGeometry(
            map_id=map_.map_id,
            map_name=map_.name,
            width=map_.width,
            height=map_.height,
            regions=list(map_.regions),
            callouts=list(map_.callouts),
        )

    def map_performance(
        self, *, team: str | None, opponent: str | None, map_id: str | None, side: str | None
    ) -> ValorantRun:
        eligible, excluded = self._eligible_games(map_id=map_id, team=team, opponent=opponent)
        rows: list[ValMapRow] = []
        for game in eligible:
            teams = (team,) if team is not None else game.team_ids
            for entry_team in teams:
                starting_side = next((item.side for item in game.starting_sides if item.team_id == entry_team), None)
                if side is not None and starting_side != side:
                    continue
                wins = 1 if game.winner_team_id == entry_team else 0
                rows.append(
                    ValMapRow(
                        map_id=game.map_id,
                        map_name=self._map_name(game.map_id),
                        team_id=entry_team,
                        team_name=self._team_name(entry_team),
                        side=_side(starting_side),
                        game_count=1,
                        wins=wins,
                        losses=1 - wins,
                        win_rate=float(wins),
                    )
                )
        grouped: dict[tuple[str, str, str], list[ValMapRow]] = defaultdict(list)
        for row in rows:
            grouped[(row.map_id, row.team_id, row.side)].append(row)
        grouped_rows: list[ValMapRow] = []
        for (map_key, team_key, side_key), group in grouped.items():
            wins = sum(row.wins for row in group)
            grouped_rows.append(
                ValMapRow(
                    map_id=map_key,
                    map_name=self._map_name(map_key),
                    team_id=team_key,
                    team_name=self._team_name(team_key),
                    side=_side(side_key),
                    game_count=len(group),
                    wins=wins,
                    losses=len(group) - wins,
                    win_rate=_rate(wins, len(group)),
                )
            )
        grouped_rows.sort(key=lambda row: (row.map_name, row.team_name, row.side))
        sample = self._sample(
            in_scope=eligible + [game for game, _ in excluded],
            eligible=eligible,
            excluded=excluded,
            counted_events=len(grouped_rows),
        )
        references, truncated = self._references(eligible)
        return ValorantRun(
            result=ValMapPerformanceResult(kind="val.map.outcome-counts", rows=grouped_rows, sample=sample),
            source_references=references,
            source_references_truncated=truncated,
        )

    def _assignments(self, game: ValGame) -> list[ValAgentAssignment]:
        return list(game.agent_assignments)

    def agent_composition(
        self,
        *,
        team: str | None,
        opponent: str | None,
        map_id: str | None,
        player: str | None = None,
        agent: str | None = None,
    ) -> ValorantRun:
        eligible, excluded = self._eligible_games(map_id=map_id, team=team, opponent=opponent, require_roster=True)
        usage: dict[tuple[str, str], set[str]] = defaultdict(set)
        compositions: dict[tuple[str, str, tuple[str, ...]], set[str]] = defaultdict(set)
        for game in eligible:
            by_team: dict[str, list[ValAgentAssignment]] = defaultdict(list)
            for assignment in self._assignments(game):
                by_team[assignment.team_id].append(assignment)
            for entry_team, assignments in by_team.items():
                if team is not None and entry_team != team:
                    continue
                matching = [
                    assignment
                    for assignment in assignments
                    if (player is None or assignment.player_id == player)
                    and (agent is None or assignment.agent_id == agent)
                ]
                if not matching:
                    continue
                for assignment in matching:
                    usage[(entry_team, assignment.agent_id)].add(game.game_id)
                if len(assignments) == 5:
                    agent_ids = tuple(sorted(assignment.agent_id for assignment in assignments))
                    compositions[(entry_team, game.map_id, agent_ids)].add(game.game_id)
        team_games: dict[str, set[str]] = defaultdict(set)
        for game in eligible:
            for entry_team in game.team_ids:
                if team is None or entry_team == team:
                    team_games[entry_team].add(game.game_id)
        rows = [
            ValAgentUsageRow(
                agent_id=agent_id,
                agent_name=self._agent_name(agent_id),
                team_id=team_id,
                team_name=self._team_name(team_id),
                game_count=len(game_ids),
                usage_frequency=len(game_ids) / len(team_games.get(team_id, set()) or {1}),
            )
            for (team_id, agent_id), game_ids in usage.items()
        ]
        rows.sort(key=lambda row: (-row.game_count, row.team_name, row.agent_name))
        composition_rows: list[ValAgentCompositionRow] = []
        for (team_id, map_id, agent_ids), game_ids in compositions.items():
            wins = sum(1 for game_id in game_ids if self._games[game_id].winner_team_id == team_id)
            composition_rows.append(
                ValAgentCompositionRow(
                    composition_id="valcomp_"
                    + hashlib.sha256(f"{team_id}|{map_id}|{','.join(agent_ids)}".encode()).hexdigest()[:16],
                    team_id=team_id,
                    team_name=self._team_name(team_id),
                    map_id=map_id,
                    map_name=self._map_name(map_id),
                    agent_ids=list(agent_ids),
                    agent_names=[self._agent_name(agent_id) for agent_id in agent_ids],
                    game_count=len(game_ids),
                    wins=wins,
                    losses=len(game_ids) - wins,
                    win_rate=_rate(wins, len(game_ids)),
                )
            )
        composition_rows.sort(key=lambda row: (-row.game_count, row.team_name, row.map_name, row.agent_names))
        sample = self._sample(
            in_scope=eligible + [game for game, _ in excluded],
            eligible=eligible,
            excluded=excluded,
            counted_events=len(rows),
        )
        references, truncated = self._references(eligible)
        return ValorantRun(
            result=ValAgentCompositionResult(
                kind="val.agent.composition", rows=rows, compositions=composition_rows, sample=sample
            ),
            source_references=references,
            source_references_truncated=truncated,
        )

    def _round_side(self, round_: ValRound, team_id: str) -> str | None:
        return next((side.side for side in round_.sides if side.team_id == team_id), None)

    def round_side_performance(
        self,
        *,
        team: str | None,
        opponent: str | None,
        map_id: str | None,
        side: str | None,
        round_phase: str | None,
    ) -> ValorantRun:
        eligible, excluded = self._eligible_games(map_id=map_id, team=team, opponent=opponent)
        grouped: dict[tuple[str, str], list[ValRound]] = defaultdict(list)
        for game in eligible:
            for round_ in game.rounds:
                if round_phase is not None and round_.round_phase != round_phase:
                    continue
                teams = (team,) if team is not None else game.team_ids
                for entry_team in teams:
                    if entry_team not in game.team_ids:
                        continue
                    round_side = self._round_side(round_, entry_team)
                    if round_side is None:
                        continue
                    if side is not None and round_side != side:
                        continue
                    grouped[(entry_team, round_side)].append(round_)
        rows: list[ValSidePerformanceRow] = []
        for (team_id, side_key), rounds in grouped.items():
            wins = sum(1 for round_ in rounds if round_.winner_team_id == team_id)
            rows.append(
                ValSidePerformanceRow(
                    team_id=team_id,
                    team_name=self._team_name(team_id),
                    side=_side(side_key),
                    rounds_played=len(rounds),
                    round_wins=wins,
                    round_losses=len(rounds) - wins,
                    round_win_rate=_rate(wins, len(rounds)),
                )
            )
        rows.sort(key=lambda row: (row.team_name, row.side))
        sample = self._sample(
            in_scope=eligible + [game for game, _ in excluded],
            eligible=eligible,
            excluded=excluded,
            counted_events=len(rows),
        )
        references, truncated = self._references(eligible)
        return ValorantRun(
            result=ValRoundSidePerformanceResult(kind="val.round.side-performance", rows=rows, sample=sample),
            source_references=references,
            source_references_truncated=truncated,
        )

    def opponent_performance(self, *, team: str | None, opponent: str | None, map_id: str | None) -> ValorantRun:
        eligible, excluded = self._eligible_games(map_id=map_id, team=team, opponent=opponent)
        grouped: dict[tuple[str, str], list[ValGame]] = defaultdict(list)
        for game in eligible:
            if team is None:
                continue
            opponent_id = next((item for item in game.team_ids if item != team), None)
            if opponent_id is None or (opponent is not None and opponent_id != opponent):
                continue
            grouped[(opponent_id, game.map_id)].append(game)
        rows: list[ValOpponentPerformanceRow] = []
        for (opponent_id, map_id), games in grouped.items():
            wins = sum(1 for game in games if game.winner_team_id == team)
            rows.append(
                ValOpponentPerformanceRow(
                    opponent_id=opponent_id,
                    opponent_name=self._team_name(opponent_id),
                    map_id=map_id,
                    map_name=self._map_name(map_id),
                    game_count=len(games),
                    wins=wins,
                    losses=len(games) - wins,
                    win_rate=_rate(wins, len(games)),
                )
            )
        rows.sort(key=lambda row: (row.map_name, row.opponent_name))
        sample = self._sample(
            in_scope=eligible + [game for game, _ in excluded],
            eligible=eligible,
            excluded=excluded,
            counted_events=len(rows),
        )
        references, truncated = self._references(eligible)
        return ValorantRun(
            result=ValOpponentPerformanceResult(kind="val.opponent.performance", rows=rows, sample=sample),
            source_references=references,
            source_references_truncated=truncated,
        )

    def round_outcomes(
        self,
        *,
        team: str | None,
        opponent: str | None,
        map_id: str | None,
        side: str | None,
        round_phase: str | None,
    ) -> ValorantRun:
        eligible, excluded = self._eligible_games(map_id=map_id, team=team, opponent=opponent)
        rounds: list[tuple[ValGame, ValRound, str | None]] = []
        for game in eligible:
            for round_ in game.rounds:
                if round_phase is not None and round_.round_phase != round_phase:
                    continue
                round_side = self._round_side(round_, team) if team is not None else None
                if side is not None and round_side != side:
                    continue
                rounds.append((game, round_, round_side))
        rounds.sort(key=lambda item: (item[0].played_on, item[0].game_id, item[1].round_number))
        rows = [
            ValRoundOutcomeRow(
                round_id=round_.round_id,
                game_id=game.game_id,
                map_id=game.map_id,
                map_name=self._map_name(game.map_id),
                round_number=round_.round_number,
                round_phase=round_.round_phase,
                winning_team_id=round_.winner_team_id,
                winning_team_name=self._team_name(round_.winner_team_id),
                side=_side(round_side),
                economy_credits=dict(round_.economy_credits),
                played_on=game.played_on,
            )
            for game, round_, round_side in rounds
        ]
        trend_rows: list[ValRoundTrendRow] = []
        if team is not None:
            cumulative_wins = 0
            cumulative_losses = 0
            for game, round_, _round_side in rounds:
                won = round_.winner_team_id == team
                if won:
                    cumulative_wins += 1
                else:
                    cumulative_losses += 1
                trend_rows.append(
                    ValRoundTrendRow(
                        round_id=round_.round_id,
                        game_id=game.game_id,
                        played_on=game.played_on,
                        map_id=game.map_id,
                        map_name=self._map_name(game.map_id),
                        round_number=round_.round_number,
                        result="win" if won else "loss",
                        cumulative_wins=cumulative_wins,
                        cumulative_losses=cumulative_losses,
                        cumulative_win_rate=_rate(cumulative_wins, cumulative_wins + cumulative_losses),
                    )
                )
        sample = self._sample(
            in_scope=eligible + [game for game, _ in excluded],
            eligible=eligible,
            excluded=excluded,
            counted_events=len(rows),
        )
        references, truncated = self._references(eligible)
        return ValorantRun(
            result=ValRoundOutcomesResult(kind="val.round.outcomes", rows=rows, trend_rows=trend_rows, sample=sample),
            source_references=references,
            source_references_truncated=truncated,
        )

    def first_eliminations(
        self,
        *,
        team: str | None,
        opponent: str | None,
        map_id: str | None,
        player: str | None,
        agent: str | None,
        side: str | None,
        round_phase: str | None,
    ) -> ValorantRun:
        eligible, excluded = self._eligible_games(map_id=map_id, team=team, opponent=opponent)
        first_events: list[tuple[ValGame, ValElimination, ValRound]] = []
        rounds_with = 0
        rounds_without = 0
        for game in eligible:
            for round_ in game.rounds:
                if round_phase is not None and round_.round_phase != round_phase:
                    continue
                events = [event for event in game.eliminations if event.round_id == round_.round_id]
                if not events:
                    rounds_without += 1
                    continue
                first = min(events, key=lambda event: event.event_order)
                event_side = next((item.side for item in round_.sides if item.team_id == first.actor_team_id), None)
                if side is not None and event_side != side:
                    continue
                rounds_with += 1
                if team is not None and first.actor_team_id != team:
                    continue
                if player is not None and first.actor_player_id != player:
                    continue
                if agent is not None and first.actor_agent_id != agent:
                    continue
                first_events.append((game, first, round_))
        grouped: dict[tuple[str, str, str, str], list[tuple[ValGame, ValElimination, ValRound]]] = defaultdict(list)
        for game, event, round_ in first_events:
            grouped[
                (
                    event.actor_team_id,
                    event.actor_player_id,
                    event.actor_agent_id,
                    _side(next((item.side for item in round_.sides if item.team_id == event.actor_team_id), None)),
                )
            ].append((game, event, round_))
        rows = [
            ValFirstEliminationRow(
                team_id=team_id,
                team_name=self._team_name(team_id),
                player_id=player_id,
                player_name=self._player_name(player_id),
                agent_id=agent_id,
                agent_name=self._agent_name(agent_id),
                side=_side(side_key),
                first_elimination_count=len(events),
                rounds_with_first_elimination=rounds_with,
                share_of_rounds_with_first_elimination=_rate(len(events), rounds_with),
            )
            for (team_id, player_id, agent_id, side_key), events in grouped.items()
        ]
        rows.sort(key=lambda row: (-row.first_elimination_count, row.player_name, row.agent_name))
        sample = self._sample(
            in_scope=eligible + [game for game, _ in excluded],
            eligible=eligible,
            excluded=excluded,
            counted_events=len(first_events),
        )
        references, truncated = self._references(eligible)
        return ValorantRun(
            result=ValFirstEliminationResult(
                kind="val.first-elimination",
                rows=rows,
                rounds_with_first_elimination=rounds_with,
                rounds_without_elimination=rounds_without,
                sample=sample,
            ),
            source_references=references,
            source_references_truncated=truncated,
        )

    def economy(
        self,
        *,
        team: str | None,
        opponent: str | None,
        map_id: str | None,
        side: str | None,
        round_phase: str | None,
    ) -> ValorantRun:
        eligible, excluded = self._eligible_games(map_id=map_id, team=team, opponent=opponent)
        grouped: dict[tuple[str, str, str], list[tuple[ValRound, int]]] = defaultdict(list)
        for game in eligible:
            for round_ in game.rounds:
                if round_phase is not None and round_.round_phase != round_phase:
                    continue
                for team_id, credits in round_.economy_credits:
                    if team is not None and team_id != team:
                        continue
                    round_side = self._round_side(round_, team_id)
                    if round_side is None:
                        continue
                    if side is not None and round_side != side:
                        continue
                    grouped[(team_id, round_side, round_.round_phase)].append((round_, credits))
        rows: list[ValEconomyRow] = []
        for (team_id, side_key, phase), entries in grouped.items():
            wins = sum(1 for round_, _credits in entries if round_.winner_team_id == team_id)
            rows.append(
                ValEconomyRow(
                    team_id=team_id,
                    team_name=self._team_name(team_id),
                    side=_side(side_key),
                    round_phase=phase,
                    rounds_played=len(entries),
                    average_credits=sum(credits for _, credits in entries) / len(entries),
                    round_wins=wins,
                    round_losses=len(entries) - wins,
                    round_win_rate=_rate(wins, len(entries)),
                )
            )
        rows.sort(key=lambda row: (row.team_name, row.side, row.round_phase))
        sample = self._sample(
            in_scope=eligible + [game for game, _ in excluded],
            eligible=eligible,
            excluded=excluded,
            counted_events=len(rows),
        )
        references, truncated = self._references(eligible)
        return ValorantRun(
            result=ValEconomyResult(kind="val.economy", rows=rows, sample=sample),
            source_references=references,
            source_references_truncated=truncated,
        )

    def _cast_rows(
        self,
        *,
        map_id: str | None,
        team: str | None,
        player: str | None,
        agent: str | None,
        ability: str | None,
        side: str | None,
        round_number: str | None,
        comparison: tuple[str | None, str | None, str | None, str | None],
        group: Literal["primary", "comparison"],
    ) -> list[ValAbilityCastRow]:
        comparison_team, comparison_player, comparison_agent, comparison_ability = comparison
        rows: list[ValAbilityCastRow] = []
        for game in self.dataset.games:
            if map_id is not None and game.map_id != map_id:
                continue
            for event in game.ability_casts:
                if event.quality != "validated" or not event.in_grid:
                    continue
                if group == "primary":
                    if team is not None and event.team_id != team:
                        continue
                    if player is not None and event.player_id != player:
                        continue
                    if agent is not None and event.agent_id != agent:
                        continue
                    if ability is not None and event.ability_id != ability:
                        continue
                else:
                    if comparison_team is not None and event.team_id != comparison_team:
                        continue
                    if comparison_player is not None and event.player_id != comparison_player:
                        continue
                    if comparison_agent is not None and event.agent_id != comparison_agent:
                        continue
                    if comparison_ability is not None and event.ability_id != comparison_ability:
                        continue
                if side is not None and event.side != side:
                    continue
                if round_number is not None:
                    round_ = self._rounds.get((game.game_id, event.round_id))
                    if round_ is None or str(round_.round_number) != round_number:
                        continue
                rows.append(
                    ValAbilityCastRow(
                        event_id=event.event_id,
                        game_id=game.game_id,
                        round_id=event.round_id,
                        map_id=game.map_id,
                        map_name=self._map_name(game.map_id),
                        team_id=event.team_id,
                        team_name=self._team_name(event.team_id),
                        player_id=event.player_id,
                        player_name=self._player_name(event.player_id),
                        agent_id=event.agent_id,
                        agent_name=self._agent_name(event.agent_id),
                        ability_id=event.ability_id,
                        ability_name=self._ability_name(event.ability_id),
                        side=event.side,
                        round_number=self._rounds[(game.game_id, event.round_id)].round_number,
                        x=event.x,
                        y=event.y,
                        quality=event.quality,
                        in_grid=event.in_grid,
                        location_semantics=event.location_semantics,
                        source_ref=event.source_ref,
                    )
                )
        return rows

    def _density(
        self, rows: list[ValAbilityCastRow], group: Literal["primary", "comparison"], map_id: str | None
    ) -> list[ValDensityCell]:
        if map_id is None:
            return []
        map_ = self._maps.get(map_id)
        if map_ is None:
            return []
        columns = 10
        rows_count = 10
        cell_width = map_.width / columns
        cell_height = map_.height / rows_count
        counts: dict[tuple[int, int], int] = defaultdict(int)
        for row in rows:
            column = min(columns - 1, max(0, int(row.x // cell_width)))
            row_index = min(rows_count - 1, max(0, int(row.y // cell_height)))
            counts[(column, row_index)] += 1
        return [
            ValDensityCell(
                group=group,
                x=column * cell_width,
                y=row_index * cell_height,
                w=cell_width,
                h=cell_height,
                count=count,
            )
            for (column, row_index), count in sorted(counts.items())
        ]

    def ability_casts(
        self,
        *,
        map_id: str | None,
        team: str | None,
        player: str | None,
        agent: str | None,
        ability: str | None,
        side: str | None,
        round_number: str | None,
        comparison_team: str | None,
        comparison_player: str | None,
        comparison_agent: str | None,
        comparison_ability: str | None,
    ) -> ValorantRun:
        scope_team_ids = {value for value in (team, comparison_team) if value is not None}
        scope_games = [
            game
            for game in self.dataset.games
            if (map_id is None or game.map_id == map_id)
            and (not scope_team_ids or any(team_id in game.team_ids for team_id in scope_team_ids))
        ]
        scope_ids = {game.game_id for game in scope_games}
        all_eligible, all_excluded = self._eligible_games(map_id=map_id, team=None, opponent=None)
        eligible = [game for game in all_eligible if game.game_id in scope_ids]
        excluded = [(game, reason) for game, reason in all_excluded if game.game_id in scope_ids]
        primary = self._cast_rows(
            map_id=map_id,
            team=team,
            player=player,
            agent=agent,
            ability=ability,
            side=side,
            round_number=round_number,
            comparison=(None, None, None, None),
            group="primary",
        )
        comparison = (
            self._cast_rows(
                map_id=map_id,
                team=None,
                player=None,
                agent=None,
                ability=None,
                side=side,
                round_number=round_number,
                comparison=(comparison_team, comparison_player, comparison_agent, comparison_ability),
                group="comparison",
            )
            if any(
                value is not None
                for value in (comparison_team, comparison_player, comparison_agent, comparison_ability)
            )
            else []
        )
        rows = primary + comparison
        density = self._density(primary, "primary", map_id) + self._density(comparison, "comparison", map_id)
        sample = self._sample(
            in_scope=eligible + [game for game, _ in excluded],
            eligible=eligible,
            excluded=excluded,
            counted_events=len(rows),
        )
        references, truncated = self._references(eligible, event_refs=[row.source_ref for row in rows[:40]])
        return ValorantRun(
            result=ValAbilityCastResult(
                kind="val.ability-casts",
                rows=rows,
                geometry=self._geometry(map_id),
                density_cells=density,
                sample=sample,
            ),
            source_references=references,
            source_references_truncated=truncated,
        )

    def operator_events(
        self,
        *,
        map_id: str | None,
        team: str | None,
        player: str | None,
        agent: str | None,
        side: str | None,
        round_phase: str | None,
    ) -> ValorantRun:
        eligible, excluded = self._eligible_games(map_id=map_id, team=team, opponent=None)
        rows: list[ValOperatorEventRow] = []
        missing_coordinates = 0
        for game in eligible:
            for event in game.operator_events:
                if team is not None and event.team_id != team:
                    continue
                if player is not None and event.player_id != player:
                    continue
                if agent is not None and event.agent_id != agent:
                    continue
                if side is not None and event.side != side:
                    continue
                if round_phase is not None and event.round_phase != round_phase:
                    continue
                if event.x is None or event.y is None:
                    missing_coordinates += 1
                rows.append(
                    ValOperatorEventRow(
                        event_id=event.event_id,
                        game_id=game.game_id,
                        round_id=event.round_id,
                        map_id=game.map_id,
                        map_name=self._map_name(game.map_id),
                        team_id=event.team_id,
                        team_name=self._team_name(event.team_id),
                        player_id=event.player_id,
                        player_name=self._player_name(event.player_id),
                        agent_id=event.agent_id,
                        agent_name=self._agent_name(event.agent_id),
                        side=event.side,
                        round_phase=event.round_phase,
                        event_type=event.event_type,
                        x=event.x,
                        y=event.y,
                        location_semantics=event.location_semantics,
                        source_ref=event.source_ref,
                    )
                )
        rows.sort(key=lambda row: (row.map_name, row.player_name, row.event_id))
        grouped: dict[tuple[str, str, str, str, str, str, str, str], int] = defaultdict(int)
        for row in rows:
            grouped[
                (
                    row.map_id,
                    row.team_id,
                    row.player_id,
                    row.agent_id,
                    row.side,
                    row.round_phase,
                    row.event_type,
                    row.game_id,
                )
            ] += 1
        distribution_counts: dict[tuple[str, str, str, str, str, str, str], int] = defaultdict(int)
        for (map_id, team_id, player_id, agent_id, side, phase, event_type, _game_id), count in grouped.items():
            distribution_counts[(map_id, team_id, player_id, agent_id, side, phase, event_type)] += count
        distribution = [
            ValOperatorDistributionRow(
                map_id=map_id,
                map_name=self._map_name(map_id),
                team_id=team_id,
                team_name=self._team_name(team_id),
                player_id=player_id,
                player_name=self._player_name(player_id),
                agent_id=agent_id,
                agent_name=self._agent_name(agent_id),
                side=_side(side),
                round_phase=phase,
                event_type=event_type,
                event_count=count,
            )
            for (map_id, team_id, player_id, agent_id, side, phase, event_type), count in distribution_counts.items()
        ]
        distribution.sort(
            key=lambda row: (
                row.map_name,
                row.team_name,
                row.player_name,
                row.side,
                row.round_phase,
                row.event_type,
            )
        )
        sample = self._sample(
            in_scope=eligible + [game for game, _ in excluded],
            eligible=eligible,
            excluded=excluded,
            counted_events=len(rows),
        )
        references, truncated = self._references(eligible, event_refs=[row.source_ref for row in rows[:40]])
        return ValorantRun(
            result=ValOperatorEventResult(
                kind="val.operator-events",
                rows=rows,
                distribution=distribution,
                geometry=self._geometry(map_id),
                sample=sample,
            ),
            source_references=references,
            source_references_truncated=truncated,
        )
