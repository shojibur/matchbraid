"""Persistent match preparation and coach-brief contracts.

Preparation is a coach-authored planning artifact. It references workspaces and preserves bounded
evidence snapshots, but it never executes queries or fabricates recommendations.
"""

from __future__ import annotations

import json
from datetime import date, datetime
from typing import Annotated, Any, Literal

from pydantic import BaseModel, BeforeValidator, ConfigDict, Field, model_validator

from matchbraid.registries import EvidenceClassification, GameId
from matchbraid.workspaces.spec import LocalId, WorkspaceId, json_depth

_CLOSED = ConfigDict(extra="forbid", strict=True)

PreparationStatus = Literal["draft", "ready"]


class DrillLink(BaseModel):
    model_config = _CLOSED

    drill_id: WorkspaceId
    title: Annotated[str, Field(min_length=1, max_length=120)]
    game: GameId
    source_kind: Literal["recorded_synthetic", "coach_authored"]
    source_type: Literal["match", "round", "draft_scenario", "manual"]


class StrategyLink(BaseModel):
    model_config = _CLOSED

    strategy_id: WorkspaceId
    title: Annotated[str, Field(min_length=1, max_length=120)]
    game: GameId
    category: Annotated[str, Field(min_length=1, max_length=80)]
    archived: bool = False


def _iso_date(value: object) -> object:
    if isinstance(value, str):
        return date.fromisoformat(value)
    return value


def _iso_datetime(value: object) -> object:
    if isinstance(value, str):
        return datetime.fromisoformat(value.replace("Z", "+00:00"))
    return value


ISODate = Annotated[date, BeforeValidator(_iso_date)]
ISODateTime = Annotated[datetime, BeforeValidator(_iso_datetime)]
WorkspaceRole = Literal["scouting", "draft", "generated", "other"]
FindingKind = Literal["analytical", "scenario_comparison"]
BriefSection = Literal[
    "context",
    "findings",
    "comparisons",
    "observations",
    "plans",
    "checklist",
    "questions",
]

DEFAULT_SECTION_ORDER: tuple[BriefSection, ...] = (
    "context",
    "findings",
    "comparisons",
    "observations",
    "plans",
    "checklist",
    "questions",
)


class WorkspaceLink(BaseModel):
    model_config = _CLOSED

    link_id: LocalId
    workspace_id: WorkspaceId
    role: WorkspaceRole
    title: Annotated[str, Field(min_length=1, max_length=120)]
    revision: Annotated[int, Field(ge=1)]
    spec_digest: Annotated[str, Field(pattern=r"^sha256:[a-f0-9]{64}$")]
    scenario_id: LocalId | None = None
    scenario_digest: Annotated[str, Field(pattern=r"^sha256:[a-f0-9]{64}$")] | None = None
    stale: bool = False
    created_at: ISODateTime


class SavedEvidenceSnapshot(BaseModel):
    model_config = _CLOSED

    schema_version: Literal[1] = 1
    captured_at: ISODateTime
    evidence: dict[str, Any]
    result: dict[str, Any]

    @model_validator(mode="after")
    def _bounded(self) -> SavedEvidenceSnapshot:
        if not self.evidence or not self.result:
            raise ValueError("snapshot_content_required")
        if json_depth(self.model_dump(mode="json")) > 12:
            raise ValueError("snapshot_too_deep")
        size = len(json.dumps(self.model_dump(mode="json"), sort_keys=True, separators=(",", ":")).encode("utf-8"))
        if size > 262144:
            raise ValueError("snapshot_too_large")
        return self


class SavedFinding(BaseModel):
    model_config = _CLOSED

    finding_id: WorkspaceId
    evidence_ref: Annotated[str, Field(pattern=r"^ev_[a-z0-9]{8,64}$")]
    kind: FindingKind
    source_instance_id: LocalId | None = None
    presentation_instance_id: LocalId | None = None
    title: Annotated[str, Field(min_length=1, max_length=160)]
    classification: EvidenceClassification
    note: Annotated[str, Field(max_length=4000)]
    snapshot: SavedEvidenceSnapshot
    snapshot_digest: Annotated[str, Field(pattern=r"^sha256:[a-f0-9]{64}$")]
    created_at: ISODateTime


class CoachObservation(BaseModel):
    model_config = _CLOSED

    observation_id: LocalId
    text: Annotated[str, Field(min_length=1, max_length=2000)]
    created_at: ISODateTime


class ChecklistItem(BaseModel):
    model_config = _CLOSED

    item_id: LocalId
    label: Annotated[str, Field(min_length=1, max_length=240)]
    done: bool = False


class OutstandingQuestion(BaseModel):
    model_config = _CLOSED

    question_id: LocalId
    text: Annotated[str, Field(min_length=1, max_length=500)]
    resolved: bool = False


class CoachBrief(BaseModel):
    model_config = _CLOSED

    title: Annotated[str, Field(min_length=1, max_length=120)] = "Coach Brief"
    summary: Annotated[str, Field(max_length=4000)] = ""
    opponent_tendencies: Annotated[str, Field(max_length=4000)] = ""
    risks: Annotated[str, Field(max_length=4000)] = ""
    tactical_plans: Annotated[str, Field(max_length=4000)] = ""
    training_priorities: Annotated[str, Field(max_length=4000)] = ""
    strategy_notes: Annotated[str, Field(max_length=4000)] = ""
    drill_notes: Annotated[str, Field(max_length=4000)] = ""
    observations: Annotated[list[CoachObservation], Field(max_length=50)] = []
    discussion_points: Annotated[list[Annotated[str, Field(min_length=1, max_length=500)]], Field(max_length=50)] = []
    checklist: Annotated[list[ChecklistItem], Field(max_length=50)] = []
    outstanding_questions: Annotated[list[OutstandingQuestion], Field(max_length=50)] = []
    section_order: Annotated[list[BriefSection], Field(min_length=7, max_length=7)] = list(DEFAULT_SECTION_ORDER)

    @model_validator(mode="after")
    def _section_order_complete(self) -> CoachBrief:
        if set(self.section_order) != set(DEFAULT_SECTION_ORDER):
            raise ValueError("section_order_incomplete")
        return self


class PreparationSession(BaseModel):
    model_config = _CLOSED

    schema_version: Literal[1] = 1
    session_id: WorkspaceId
    revision: Annotated[int, Field(ge=1)]
    data_mode: Literal["synthetic", "grid_metadata"] = "synthetic"
    game: GameId
    our_team: Annotated[str, Field(min_length=1, max_length=80)]
    opponent: Annotated[str, Field(min_length=1, max_length=80)]
    planned_match_date: ISODate
    best_of: Literal[1, 3, 5]
    title: Annotated[str, Field(min_length=1, max_length=120)]
    coach_notes: Annotated[str, Field(max_length=4000)] = ""
    historical_period: Annotated[str, Field(min_length=1, max_length=160)] = "Unavailable"
    tournament_context: Annotated[str, Field(min_length=1, max_length=160)] = "Unavailable"
    objectives: Annotated[list[Annotated[str, Field(min_length=1, max_length=240)]], Field(max_length=20)] = []
    status: PreparationStatus = "draft"
    workspace_links: Annotated[list[WorkspaceLink], Field(max_length=12)] = []
    findings: Annotated[list[SavedFinding], Field(max_length=50)] = []
    brief: CoachBrief = Field(default_factory=CoachBrief)
    drill_links: Annotated[list[DrillLink], Field(max_length=50)] = []
    strategy_links: Annotated[list[StrategyLink], Field(max_length=50)] = []
    created_at: ISODateTime
    updated_at: datetime

    @model_validator(mode="after")
    def _distinct_teams(self) -> PreparationSession:
        if self.our_team.strip().casefold() == self.opponent.strip().casefold():
            raise ValueError("teams_must_be_distinct")
        return self


class PreparationSummary(BaseModel):
    model_config = _CLOSED

    session_id: WorkspaceId
    revision: Annotated[int, Field(ge=1)]
    data_mode: Literal["synthetic", "grid_metadata"] = "synthetic"
    game: GameId
    title: Annotated[str, Field(min_length=1, max_length=120)]
    our_team: Annotated[str, Field(min_length=1, max_length=80)]
    opponent: Annotated[str, Field(min_length=1, max_length=80)]
    planned_match_date: ISODate
    best_of: Literal[1, 3, 5]
    status: PreparationStatus
    updated_at: datetime
    drill_links: Annotated[list[DrillLink], Field(max_length=50)] = []
    strategy_links: Annotated[list[StrategyLink], Field(max_length=50)] = []


class PreparationCreateRequest(BaseModel):
    model_config = _CLOSED

    game: GameId
    our_team: Annotated[str, Field(min_length=1, max_length=80)]
    opponent: Annotated[str, Field(min_length=1, max_length=80)]
    planned_match_date: ISODate
    best_of: Literal[1, 3, 5]
    title: Annotated[str, Field(min_length=1, max_length=120)]
    coach_notes: Annotated[str, Field(max_length=4000)] = ""
    historical_period: Annotated[str, Field(min_length=1, max_length=160)] = "Unavailable"
    tournament_context: Annotated[str, Field(min_length=1, max_length=160)] = "Unavailable"
    objectives: Annotated[list[Annotated[str, Field(min_length=1, max_length=240)]], Field(max_length=20)] = []


class PreparationUpdateRequest(BaseModel):
    model_config = _CLOSED

    expected_revision: Annotated[int, Field(ge=1)]
    title: Annotated[str, Field(min_length=1, max_length=120)] | None = None
    our_team: Annotated[str, Field(min_length=1, max_length=80)] | None = None
    opponent: Annotated[str, Field(min_length=1, max_length=80)] | None = None
    planned_match_date: ISODate | None = None
    best_of: Literal[1, 3, 5] | None = None
    coach_notes: Annotated[str, Field(max_length=4000)] | None = None
    historical_period: Annotated[str, Field(min_length=1, max_length=160)] | None = None
    tournament_context: Annotated[str, Field(min_length=1, max_length=160)] | None = None
    objectives: Annotated[list[Annotated[str, Field(min_length=1, max_length=240)]], Field(max_length=20)] | None = None
    status: PreparationStatus | None = None


class WorkspaceLinkRequest(BaseModel):
    model_config = _CLOSED

    expected_revision: Annotated[int, Field(ge=1)]
    workspace_id: WorkspaceId
    role: WorkspaceRole = "other"
    scenario_id: LocalId | None = None


class BriefUpdateRequest(BaseModel):
    model_config = _CLOSED

    expected_revision: Annotated[int, Field(ge=1)]
    brief: CoachBrief


class SaveFindingRequest(BaseModel):
    model_config = _CLOSED

    expected_revision: Annotated[int, Field(ge=1)]
    evidence_ref: Annotated[str, Field(pattern=r"^ev_[a-z0-9]{8,64}$")]
    workspace_id: WorkspaceId
    instance_id: LocalId | None = Field(
        default=None,
        description=(
            "Presentation component instance. The evidence source instance is always taken from "
            "the server-side evidence record; only the validation-summary view of a rule assessment "
            "may use a different presentation instance."
        ),
    )
    note: Annotated[str, Field(max_length=4000)] = ""


class FindingNoteRequest(BaseModel):
    model_config = _CLOSED

    expected_revision: Annotated[int, Field(ge=1)]
    note: Annotated[str, Field(max_length=4000)]


class PreparationListResponse(BaseModel):
    model_config = _CLOSED

    items: list[PreparationSummary]
