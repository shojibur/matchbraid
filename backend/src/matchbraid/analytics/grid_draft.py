"""Owner-local loader for normalized GRID draft records.

This is a validation/test adapter only. It is intentionally not imported by the application
registry, API, or renderer; real GRID mode stays disabled until the approved gate passes.
"""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, StrictBool, StrictInt, StrictStr, ValidationError

from matchbraid.analytics.lol_draft import (
    Champion,
    DraftAction,
    DraftDataset,
    Game,
    Team,
    assess_dataset,
)


class GridDraftRecordError(ValueError):
    """The normalized GRID record payload does not satisfy the local adapter contract."""


class _TeamRecord(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    team_id: StrictStr = Field(min_length=1)
    name: StrictStr = Field(min_length=1)


class _ChampionRecord(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    champion_id: StrictStr = Field(min_length=1)
    name: StrictStr = Field(min_length=1)


class _GameRecord(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    game_id: StrictStr = Field(min_length=1)
    series_id: StrictStr = Field(min_length=1)
    game_number: StrictInt = Field(ge=1)
    patch: StrictStr = Field(min_length=1)
    played_on: StrictStr = Field(min_length=1)
    session_valid: StrictBool
    finished: StrictBool
    blue_team_id: StrictStr = Field(min_length=1)
    red_team_id: StrictStr = Field(min_length=1)
    source_ref: StrictStr = Field(min_length=1)


class _ActionRecord(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    action_id: StrictStr = Field(min_length=1)
    game_id: StrictStr = Field(min_length=1)
    sequence: StrictInt = Field(ge=1)
    team_id: StrictStr = Field(min_length=1)
    action_type: Literal["pick", "ban"]
    champion_id: StrictStr = Field(min_length=1)
    source_ref: StrictStr = Field(min_length=1)


class _GridDraftRecords(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    dataset_id: StrictStr = Field(min_length=1)
    dataset_version: StrictStr = Field(min_length=1)
    synthetic: Literal[False]
    teams: tuple[_TeamRecord, ...]
    champions: tuple[_ChampionRecord, ...]
    games: tuple[_GameRecord, ...]
    actions: tuple[_ActionRecord, ...]


def load_grid_draft_records(payload: Any) -> DraftDataset:
    """Validate local normalized records and construct the existing normalized contract."""
    try:
        records = _GridDraftRecords.model_validate(payload)
    except ValidationError as exc:
        raise GridDraftRecordError("invalid_normalized_grid_records") from exc
    dataset = DraftDataset(
        dataset_id=records.dataset_id,
        dataset_version=records.dataset_version,
        synthetic=False,
        teams=tuple(Team(team.team_id, team.name) for team in records.teams),
        champions=tuple(Champion(champion.champion_id, champion.name) for champion in records.champions),
        games=tuple(
            Game(
                game_id=game.game_id,
                series_id=game.series_id,
                game_number=game.game_number,
                patch=game.patch,
                played_on=game.played_on,
                session_valid=game.session_valid,
                finished=game.finished,
                blue_team_id=game.blue_team_id,
                red_team_id=game.red_team_id,
                source_ref=game.source_ref,
            )
            for game in records.games
        ),
        actions=tuple(
            DraftAction(
                action_id=action.action_id,
                game_id=action.game_id,
                sequence=action.sequence,
                team_id=action.team_id,
                action_type=action.action_type,
                champion_id=action.champion_id,
                source_ref=action.source_ref,
            )
            for action in records.actions
        ),
    )
    assess_dataset(dataset)
    return dataset
