"""Offline loader for gated GRID metadata champion-usage records.

This module is owner-local validation tooling. It is not imported by the application registry,
API, or renderer, and it cannot activate real GRID mode.
"""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, StrictBool, StrictInt, StrictStr, ValidationError

from matchbraid.analytics.lol_draft import (
    Champion,
    DraftDataset,
    Game,
    RosterEntry,
    Team,
)
from matchbraid.analytics.lol_usage import UsageDatasetIntegrityError, assess_usage_dataset


class GridMetadataRecordError(ValueError):
    """The normalized metadata payload does not satisfy the offline loader contract."""


class _TeamRecord(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    team_id: StrictStr = Field(min_length=1)
    name: StrictStr = Field(min_length=1)


class _ChampionRecord(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    champion_id: StrictStr = Field(min_length=1)
    name: StrictStr = Field(min_length=1)


class _UsageGameRecord(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    game_id: StrictStr = Field(min_length=1)
    series_id: StrictStr = Field(min_length=1)
    game_number: StrictInt | None = Field(default=None, ge=1)
    patch: StrictStr
    played_on: StrictStr
    session_id: StrictStr
    session_valid: StrictBool | None
    finished: StrictBool | None
    team_ids: tuple[StrictStr, ...]
    blue_team_id: StrictStr
    red_team_id: StrictStr
    winner_team_id: StrictStr
    source_ref: StrictStr = Field(min_length=1)
    exclusion_reasons: tuple[StrictStr, ...] = ()


class _RosterEntryRecord(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    game_id: StrictStr = Field(min_length=1)
    team_id: StrictStr = Field(min_length=1)
    player_id: StrictStr = Field(min_length=1)
    champion_id: StrictStr = Field(min_length=1)
    source_ref: StrictStr = Field(min_length=1)
    game_number: StrictInt | None = Field(default=None, ge=1)


class _UsageRecords(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    dataset_id: StrictStr = Field(min_length=1)
    dataset_version: StrictStr = Field(min_length=1)
    synthetic: Literal[False]
    teams: tuple[_TeamRecord, ...]
    champions: tuple[_ChampionRecord, ...]
    games: tuple[_UsageGameRecord, ...]
    roster_entries: tuple[_RosterEntryRecord, ...]


def load_grid_metadata_records(payload: Any) -> DraftDataset:
    """Validate a gated metadata export and construct the shared analytical dataset."""
    try:
        records = _UsageRecords.model_validate(payload)
    except ValidationError as exc:
        raise GridMetadataRecordError("invalid_normalized_metadata_records") from exc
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
                session_id=game.session_id,
                winner_team_id=game.winner_team_id,
                participant_team_ids=tuple(game.team_ids),
                usage_exclusion_reasons=tuple(game.exclusion_reasons),
            )
            for game in records.games
        ),
        actions=(),
        roster_entries=tuple(
            RosterEntry(
                game_id=entry.game_id,
                team_id=entry.team_id,
                player_id=entry.player_id,
                champion_id=entry.champion_id,
                source_ref=entry.source_ref,
                game_number=entry.game_number,
            )
            for entry in records.roster_entries
        ),
    )
    try:
        assess_usage_dataset(dataset)
    except UsageDatasetIntegrityError as exc:
        raise GridMetadataRecordError(str(exc)) from exc
    return dataset
