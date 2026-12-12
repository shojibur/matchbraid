"""Typed API contracts for the Fearless Draft planning workspace."""

from __future__ import annotations

from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from matchbraid.analytics.evidence import RuleEvidenceContext
from matchbraid.registries import EvidenceClassification
from matchbraid.workspaces.spec import (
    DraftScenario,
    LocalId,
    RegistryId,
    ScenarioKey,
    ScenarioPool,
    WorkspaceId,
)

_CLOSED = ConfigDict(extra="forbid", strict=True)


class DraftBinding(BaseModel):
    model_config = _CLOSED

    workspace_id: WorkspaceId | None = None
    revision: Annotated[int, Field(ge=1, le=1_000_000)] | None = None
    spec_digest: Annotated[str, Field(pattern=r"^sha256:[a-f0-9]{64}$")] | None = None
    instance_id: LocalId | None = None
    scenario_digest: Annotated[str, Field(pattern=r"^sha256:[a-f0-9]{64}$")] | None = None
    source_scenario_digest: Annotated[str, Field(pattern=r"^sha256:[a-f0-9]{64}$")] | None = None

    @model_validator(mode="after")
    def _complete_binding(self) -> DraftBinding:
        core = (self.workspace_id, self.revision, self.spec_digest, self.instance_id)
        if any(value is not None for value in core) and not all(value is not None for value in core):
            raise ValueError("binding_requires_workspace_revision_digest_instance")
        if (self.scenario_digest is not None or self.source_scenario_digest is not None) and not all(
            value is not None for value in core
        ):
            raise ValueError("binding_requires_workspace_revision_digest_instance")
        return self


class DraftAssessmentRequest(BaseModel):
    model_config = _CLOSED

    scenario: DraftScenario
    binding: DraftBinding | None = None


class RuleIssueModel(BaseModel):
    model_config = _CLOSED

    code: str
    message: str
    game_id: str | None
    team_id: str | None
    champion_id: str | None
    projected: bool


class PoolAvailabilityModel(BaseModel):
    model_config = _CLOSED

    team_id: str
    role: str
    champion_ids: list[str]
    remaining_champion_ids: list[str]
    depleted: bool
    source: str


class GameAvailabilityModel(BaseModel):
    model_config = _CLOSED

    game_id: str
    game_number: int
    confirmed_fearless_champion_ids: list[str]
    projected_fearless_champion_ids: list[str]
    unavailable_champion_ids: list[str]
    available_champion_ids: list[str]
    pools: list[PoolAvailabilityModel]


class RulesProfileModel(BaseModel):
    model_config = _CLOSED

    profile_id: str
    name: str
    source_title: str
    source_url: str
    applicability: str
    standard_bans_per_team: int
    picks_per_team: int


class DraftAssessmentModel(BaseModel):
    model_config = _CLOSED

    valid: bool
    issues: list[RuleIssueModel]
    games: list[GameAvailabilityModel]
    rules_profile: RulesProfileModel
    scenario_digest: str
    evidence_ref: str
    evidence_classification: EvidenceClassification
    rule_context: RuleEvidenceContext | None = None


class CatalogChampionModel(BaseModel):
    model_config = _CLOSED

    champion_id: str
    name: str


class CatalogResponse(BaseModel):
    model_config = _CLOSED

    catalog_version: str
    synthetic: bool
    champions: list[CatalogChampionModel]


class AddSelectionCommand(BaseModel):
    model_config = _CLOSED

    type: Literal["add_selection"]
    game_id: LocalId
    team_id: ScenarioKey
    action: Literal["pick", "ban"]
    champion_id: ScenarioKey
    role: Literal["top", "jungle", "middle", "bottom", "support"] | None = None


class RemoveSelectionCommand(BaseModel):
    model_config = _CLOSED

    type: Literal["remove_selection"]
    game_id: LocalId
    selection_id: ScenarioKey


class ClearGameCommand(BaseModel):
    model_config = _CLOSED

    type: Literal["clear_game"]
    game_id: LocalId


class MarkCompletedCommand(BaseModel):
    model_config = _CLOSED

    type: Literal["mark_completed"]
    game_id: LocalId


class ReopenLatestCommand(BaseModel):
    model_config = _CLOSED

    type: Literal["reopen_latest_completed"]


class ResetPlanCommand(BaseModel):
    model_config = _CLOSED

    type: Literal["reset_plan"]


class SetPoolsCommand(BaseModel):
    model_config = _CLOSED

    type: Literal["set_pools"]
    pools: Annotated[list[ScenarioPool], Field(max_length=20)]


DraftCommand = Annotated[
    AddSelectionCommand
    | RemoveSelectionCommand
    | ClearGameCommand
    | MarkCompletedCommand
    | ReopenLatestCommand
    | ResetPlanCommand
    | SetPoolsCommand,
    Field(discriminator="type"),
]


class DraftApplyRequest(BaseModel):
    model_config = _CLOSED

    scenario: DraftScenario
    command: DraftCommand
    binding: DraftBinding | None = None


class DraftApplyResponse(BaseModel):
    model_config = _CLOSED

    scenario: DraftScenario
    assessment: DraftAssessmentModel
    command_issues: list[RuleIssueModel]
    evidence_ref: str
    evidence_classification: EvidenceClassification
    rule_context: RuleEvidenceContext | None = None


class ProfileCatalogReference(BaseModel):
    model_config = _CLOSED

    rules_profile_id: RegistryId
    champion_catalog_version: RegistryId


class ScenarioSummaryModel(BaseModel):
    model_config = _CLOSED

    scenario_id: LocalId
    name: Annotated[str, Field(min_length=1, max_length=80)]
    digest: str


class ScenarioRuleConflictModel(BaseModel):
    model_config = _CLOSED

    code: str
    message: str
    game_id: str
    team_id: str | None
    champion_id: str | None
    projected: bool


class ScenarioPoolComparisonModel(BaseModel):
    model_config = _CLOSED

    team_id: str
    role: str
    left_remaining: list[str]
    right_remaining: list[str]
    left_depleted: bool
    right_depleted: bool
    only_left: list[str]
    only_right: list[str]


class ScenarioGameComparisonModel(BaseModel):
    model_config = _CLOSED

    game_number: int
    left_game_id: str
    right_game_id: str
    left_status: str
    right_status: str
    confirmed_locks_only_left: list[str]
    confirmed_locks_only_right: list[str]
    projected_locks_only_left: list[str]
    projected_locks_only_right: list[str]
    available_only_left: list[str]
    available_only_right: list[str]
    pools: list[ScenarioPoolComparisonModel]
    left_conflicts: list[ScenarioRuleConflictModel]
    right_conflicts: list[ScenarioRuleConflictModel]


class ScenarioComparisonRequest(BaseModel):
    model_config = _CLOSED

    left: DraftScenario
    right: DraftScenario
    binding: DraftBinding | None = None


class ScenarioComparisonModel(BaseModel):
    model_config = _CLOSED

    left: ScenarioSummaryModel
    right: ScenarioSummaryModel
    games: list[ScenarioGameComparisonModel]
    left_issue_count: int
    right_issue_count: int
    differing_games: int
    workspace_binding_verified: bool = False
    scenario_persisted: bool = False
    evidence_ref: str
    evidence_classification: EvidenceClassification
