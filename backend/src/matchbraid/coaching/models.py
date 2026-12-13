"""Persistent coach-led drills and strategy playbook contracts.

These artifacts are coach-authored planning aids. They never grade strategic decisions, infer
counterfactual outcomes, or turn synthetic outcomes into real-world claims.
"""

from __future__ import annotations

from typing import Annotated, Any, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from matchbraid.preparation.models import ISODateTime, SavedEvidenceSnapshot
from matchbraid.registries import EvidenceClassification, GameId
from matchbraid.workspaces.spec import LocalId, WorkspaceId

_CLOSED = ConfigDict(extra="forbid", strict=True)

DrillSourceKind = Literal["recorded_synthetic", "coach_authored"]
DrillSourceType = Literal["match", "round", "draft_scenario", "manual"]


class DrillResponseOption(BaseModel):
    model_config = _CLOSED

    response_id: LocalId
    label: Annotated[str, Field(min_length=1, max_length=120)]
    text: Annotated[str, Field(min_length=1, max_length=1000)]


class DrillEvent(BaseModel):
    model_config = _CLOSED

    sequence: Annotated[int, Field(ge=0, le=10000)]
    label: Annotated[str, Field(min_length=1, max_length=240)]
    kind: Annotated[str, Field(min_length=1, max_length=64)]
    team_id: Annotated[str, Field(min_length=1, max_length=128)] | None = None
    champion_id: Annotated[str, Field(min_length=1, max_length=64)] | None = None
    agent_id: Annotated[str, Field(min_length=1, max_length=64)] | None = None
    source_ref: Annotated[str, Field(min_length=1, max_length=160)] | None = None


class DrillAttempt(BaseModel):
    model_config = _CLOSED

    attempt_id: WorkspaceId
    participant_name: Annotated[str, Field(max_length=120)] = ""
    selected_response_id: LocalId | None = None
    response_text: Annotated[str, Field(max_length=4000)] = ""
    created_at: ISODateTime

    @model_validator(mode="after")
    def _response_present(self) -> DrillAttempt:
        if self.selected_response_id is None and not self.response_text.strip():
            raise ValueError("response_required")
        return self


class DrillWorkspaceLink(BaseModel):
    model_config = _CLOSED

    link_id: LocalId
    workspace_id: WorkspaceId
    title: Annotated[str, Field(min_length=1, max_length=120)]
    revision: Annotated[int, Field(ge=1)]
    spec_digest: Annotated[str, Field(pattern=r"^sha256:[a-f0-9]{64}$")]
    stale: bool = False
    created_at: ISODateTime


class DrillSummary(BaseModel):
    model_config = _CLOSED

    drill_id: WorkspaceId
    revision: Annotated[int, Field(ge=1)]
    game: GameId
    title: Annotated[str, Field(min_length=1, max_length=120)]
    source_kind: DrillSourceKind
    source_type: DrillSourceType
    source_label: Annotated[str, Field(min_length=1, max_length=160)]
    attempt_count: Annotated[int, Field(ge=0)]
    updated_at: ISODateTime


class Drill(BaseModel):
    model_config = _CLOSED

    drill_id: WorkspaceId
    revision: Annotated[int, Field(ge=1)]
    data_mode: Literal["synthetic", "grid_metadata"] = "synthetic"
    game: GameId
    title: Annotated[str, Field(min_length=1, max_length=120)]
    source_kind: DrillSourceKind
    source_type: DrillSourceType
    source_id: Annotated[str, Field(min_length=1, max_length=160)]
    source_label: Annotated[str, Field(min_length=1, max_length=160)]
    source_version: Annotated[str, Field(min_length=1, max_length=160)]
    decision_index: Annotated[int, Field(ge=0, le=10000)]
    visible_context: Annotated[str, Field(max_length=4000)] = ""
    decision_point: Annotated[str, Field(min_length=1, max_length=2000)]
    question: Annotated[str, Field(min_length=1, max_length=2000)]
    responses: Annotated[list[DrillResponseOption], Field(min_length=1, max_length=8)]
    coach_feedback: Annotated[str, Field(max_length=4000)] = ""
    discussion_notes: Annotated[str, Field(max_length=4000)] = ""
    visible_events: Annotated[list[DrillEvent], Field(max_length=500)]
    reveal_available: bool
    attempts: Annotated[list[DrillAttempt], Field(max_length=100)] = []
    workspace_links: Annotated[list[DrillWorkspaceLink], Field(max_length=20)] = []
    preparation_ids: Annotated[list[WorkspaceId], Field(max_length=20)] = []
    created_at: ISODateTime
    updated_at: ISODateTime


class DrillReveal(BaseModel):
    model_config = _CLOSED

    drill_id: WorkspaceId
    source_kind: DrillSourceKind
    sequence: Annotated[list[DrillEvent], Field(max_length=500)]
    reveal_label: Annotated[str, Field(min_length=1, max_length=240)]
    coach_feedback: Annotated[str, Field(max_length=4000)]
    discussion_notes: Annotated[str, Field(max_length=4000)]
    attempt: DrillAttempt


class DrillCreateRequest(BaseModel):
    model_config = _CLOSED

    game: GameId
    title: Annotated[str, Field(min_length=1, max_length=120)]
    source_type: DrillSourceType
    source_id: Annotated[str, Field(min_length=1, max_length=160)] | None = None
    manual_events: Annotated[list[DrillEvent], Field(max_length=500)] = []
    decision_index: Annotated[int, Field(ge=0, le=10000)] = 0
    visible_context: Annotated[str, Field(max_length=4000)] = ""
    decision_point: Annotated[str, Field(min_length=1, max_length=2000)]
    question: Annotated[str, Field(min_length=1, max_length=2000)]
    responses: Annotated[list[DrillResponseOption], Field(min_length=1, max_length=8)]
    coach_feedback: Annotated[str, Field(max_length=4000)] = ""
    discussion_notes: Annotated[str, Field(max_length=4000)] = ""

    @model_validator(mode="after")
    def _manual_source(self) -> DrillCreateRequest:
        if self.source_type == "manual":
            if self.source_id is not None:
                raise ValueError("manual_source_must_not_reference_dataset")
            if not self.manual_events:
                raise ValueError("manual_events_required")
        elif self.source_id is None:
            raise ValueError("source_id_required")
        return self


class DrillUpdateRequest(BaseModel):
    model_config = _CLOSED

    expected_revision: Annotated[int, Field(ge=1)]
    title: Annotated[str, Field(min_length=1, max_length=120)] | None = None
    decision_index: Annotated[int, Field(ge=0, le=10000)] | None = None
    visible_context: Annotated[str, Field(max_length=4000)] | None = None
    decision_point: Annotated[str, Field(min_length=1, max_length=2000)] | None = None
    question: Annotated[str, Field(min_length=1, max_length=2000)] | None = None
    responses: Annotated[list[DrillResponseOption], Field(min_length=1, max_length=8)] | None = None
    coach_feedback: Annotated[str, Field(max_length=4000)] | None = None
    discussion_notes: Annotated[str, Field(max_length=4000)] | None = None


class DrillAttemptRequest(BaseModel):
    model_config = _CLOSED

    participant_name: Annotated[str, Field(max_length=120)] = ""
    selected_response_id: LocalId | None = None
    response_text: Annotated[str, Field(max_length=4000)] = ""

    @model_validator(mode="after")
    def _response_present(self) -> DrillAttemptRequest:
        if self.selected_response_id is None and not self.response_text.strip():
            raise ValueError("response_required")
        return self


class DrillRevealRequest(BaseModel):
    model_config = _CLOSED

    attempt_id: WorkspaceId


class DrillSourceOption(BaseModel):
    model_config = _CLOSED

    game: GameId
    source_type: DrillSourceType
    source_id: Annotated[str, Field(min_length=1, max_length=160)]
    source_kind: DrillSourceKind
    label: Annotated[str, Field(min_length=1, max_length=160)]
    source_version: Annotated[str, Field(min_length=1, max_length=160)]
    event_count: Annotated[int, Field(ge=0)]


class DrillSourceDetail(DrillSourceOption):
    sequence: Annotated[list[DrillEvent], Field(max_length=500)]


class DrillListResponse(BaseModel):
    model_config = _CLOSED

    items: list[DrillSummary]


class StrategyAlternative(BaseModel):
    model_config = _CLOSED

    alternative_id: LocalId
    strategy_id: WorkspaceId | None = None
    title: Annotated[str, Field(min_length=1, max_length=120)]
    description: Annotated[str, Field(max_length=2000)] = ""


class StrategyWorkspaceLink(BaseModel):
    model_config = _CLOSED

    link_id: LocalId
    workspace_id: WorkspaceId
    title: Annotated[str, Field(min_length=1, max_length=120)]
    revision: Annotated[int, Field(ge=1)]
    spec_digest: Annotated[str, Field(pattern=r"^sha256:[a-f0-9]{64}$")]
    scenario_id: LocalId | None = None
    scenario_digest: Annotated[str, Field(pattern=r"^sha256:[a-f0-9]{64}$")] | None = None
    stale: bool = False
    created_at: ISODateTime


class StrategyFindingLink(BaseModel):
    model_config = _CLOSED

    finding_id: WorkspaceId
    session_id: WorkspaceId
    title: Annotated[str, Field(min_length=1, max_length=160)]
    classification: EvidenceClassification
    evidence_ref: Annotated[str, Field(pattern=r"^ev_[a-z0-9]{8,64}$")]
    snapshot_digest: Annotated[str, Field(pattern=r"^sha256:[a-f0-9]{64}$")]
    snapshot: SavedEvidenceSnapshot
    created_at: ISODateTime


class StrategyDrillLink(BaseModel):
    model_config = _CLOSED

    drill_id: WorkspaceId
    title: Annotated[str, Field(min_length=1, max_length=120)]
    game: GameId
    source_kind: DrillSourceKind
    created_at: ISODateTime


class MapAnnotation(BaseModel):
    model_config = _CLOSED

    annotation_id: LocalId
    map_id: Annotated[str, Field(min_length=1, max_length=64)]
    map_name: Annotated[str, Field(min_length=1, max_length=120)]
    x: Annotated[float, Field(ge=0)]
    y: Annotated[float, Field(ge=0)]
    label: Annotated[str, Field(min_length=1, max_length=120)]
    note: Annotated[str, Field(max_length=2000)] = ""
    geometry_version: Annotated[str, Field(min_length=1, max_length=160)]
    source: Literal["coach_authored"] = "coach_authored"


class Strategy(BaseModel):
    model_config = _CLOSED

    strategy_id: WorkspaceId
    revision: Annotated[int, Field(ge=1)]
    data_mode: Literal["synthetic", "grid_metadata"] = "synthetic"
    game: GameId
    title: Annotated[str, Field(min_length=1, max_length=120)]
    category: Annotated[str, Field(min_length=1, max_length=80)]
    description: Annotated[str, Field(max_length=4000)] = ""
    tags: Annotated[list[Annotated[str, Field(min_length=1, max_length=40)]], Field(max_length=20)] = []
    objectives: Annotated[list[Annotated[str, Field(min_length=1, max_length=240)]], Field(max_length=20)] = []
    execution_notes: Annotated[str, Field(max_length=8000)] = ""
    alternatives: Annotated[list[StrategyAlternative], Field(max_length=20)] = []
    workspace_links: Annotated[list[StrategyWorkspaceLink], Field(max_length=20)] = []
    finding_links: Annotated[list[StrategyFindingLink], Field(max_length=50)] = []
    drill_links: Annotated[list[StrategyDrillLink], Field(max_length=20)] = []
    map_annotations: Annotated[list[MapAnnotation], Field(max_length=100)] = []
    preparation_ids: Annotated[list[WorkspaceId], Field(max_length=20)] = []
    archived: bool = False
    created_at: ISODateTime
    updated_at: ISODateTime


class StrategySummary(BaseModel):
    model_config = _CLOSED

    strategy_id: WorkspaceId
    revision: Annotated[int, Field(ge=1)]
    game: GameId
    title: Annotated[str, Field(min_length=1, max_length=120)]
    category: Annotated[str, Field(min_length=1, max_length=80)]
    tags: list[str]
    archived: bool
    updated_at: ISODateTime


class StrategyCreateRequest(BaseModel):
    model_config = _CLOSED

    game: GameId
    title: Annotated[str, Field(min_length=1, max_length=120)]
    category: Annotated[str, Field(min_length=1, max_length=80)]
    description: Annotated[str, Field(max_length=4000)] = ""
    tags: Annotated[list[Annotated[str, Field(min_length=1, max_length=40)]], Field(max_length=20)] = []
    objectives: Annotated[list[Annotated[str, Field(min_length=1, max_length=240)]], Field(max_length=20)] = []
    execution_notes: Annotated[str, Field(max_length=8000)] = ""
    alternatives: Annotated[list[StrategyAlternative], Field(max_length=20)] = []
    map_annotations: Annotated[list[MapAnnotation], Field(max_length=100)] = []


class StrategyUpdateRequest(BaseModel):
    model_config = _CLOSED

    expected_revision: Annotated[int, Field(ge=1)]
    title: Annotated[str, Field(min_length=1, max_length=120)] | None = None
    category: Annotated[str, Field(min_length=1, max_length=80)] | None = None
    description: Annotated[str, Field(max_length=4000)] | None = None
    tags: Annotated[list[Annotated[str, Field(min_length=1, max_length=40)]], Field(max_length=20)] | None = None
    objectives: Annotated[list[Annotated[str, Field(min_length=1, max_length=240)]], Field(max_length=20)] | None = None
    execution_notes: Annotated[str, Field(max_length=8000)] | None = None
    alternatives: Annotated[list[StrategyAlternative], Field(max_length=20)] | None = None
    map_annotations: Annotated[list[MapAnnotation], Field(max_length=100)] | None = None
    archived: bool | None = None


class StrategyLinkWorkspaceRequest(BaseModel):
    model_config = _CLOSED

    workspace_id: WorkspaceId
    scenario_id: LocalId | None = None


class StrategyLinkFindingRequest(BaseModel):
    model_config = _CLOSED

    session_id: WorkspaceId
    finding_id: WorkspaceId


class StrategyLinkDrillRequest(BaseModel):
    model_config = _CLOSED

    drill_id: WorkspaceId


class StrategyListResponse(BaseModel):
    model_config = _CLOSED

    items: list[StrategySummary]


class MapGeometryOption(BaseModel):
    model_config = _CLOSED

    map_id: Annotated[str, Field(min_length=1, max_length=64)]
    map_name: Annotated[str, Field(min_length=1, max_length=120)]
    width: float
    height: float
    regions: list[dict[str, Any]]
    callouts: list[dict[str, Any]]
    geometry_version: Annotated[str, Field(min_length=1, max_length=160)]
