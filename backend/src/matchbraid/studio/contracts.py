"""Typed Studio generation contracts: provider-neutral and safe to expose."""

from __future__ import annotations

from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field

from matchbraid.registries import GameId
from matchbraid.workspaces.spec import (
    CapabilityId,
    EvidencePolicy,
    LocalId,
    Position,
    RegistryId,
    WorkspaceSpec,
)
from matchbraid.workspaces.validation import WorkspaceValidation

_CLOSED = ConfigDict(extra="forbid", strict=True)

PRIVACY_NOTICE = (
    "Do not paste restricted records, credentials, or private scenario content into prompts. "
    "Prompts are sent to the configured AI provider."
)


class StudioComponentParameters(BaseModel):
    """The bounded parameter surface shared by currently registered components."""

    model_config = _CLOSED

    measure: Literal["count"] | None = None
    split_by: Annotated[list[Literal["pick", "ban", "observed_game"]], Field(min_length=1, max_length=2)] | None = None
    sort: Literal["count_desc", "count_asc", "label_asc"] | None = None
    show_sample_status: bool | None = None
    best_of: Literal[1, 3, 5] | None = None
    rules_profile_id: RegistryId | None = None
    champion_catalog_version: RegistryId | None = None
    pool_source: Literal["coach_authored"] | None = None
    show_rule_sources: bool | None = None


class StudioComponent(BaseModel):
    model_config = _CLOSED

    instance_id: LocalId
    component_id: RegistryId
    component_version: Annotated[int, Field(ge=1, le=1000)]
    metric_id: RegistryId | None = None
    parameters: StudioComponentParameters
    position: Position
    required_capabilities: Annotated[list[CapabilityId], Field(max_length=32)] = []
    evidence_policy: EvidencePolicy | None = None


class StudioFilter(BaseModel):
    model_config = _CLOSED

    filter_id: LocalId
    kind: RegistryId
    label: Annotated[str, Field(min_length=1, max_length=80)]
    default: Annotated[str, Field(max_length=80)] | None = None
    component_scope: Annotated[list[LocalId], Field(min_length=1, max_length=24)]


class StudioWorkspaceDraft(BaseModel):
    """The only workspace shape a provider may propose; the service builds WorkspaceSpec."""

    model_config = _CLOSED

    title: Annotated[str, Field(min_length=1, max_length=120)]
    description: Annotated[str, Field(min_length=1, max_length=400)]
    game: GameId
    components: Annotated[list[StudioComponent], Field(min_length=1, max_length=24)]
    shared_filters: Annotated[list[StudioFilter], Field(max_length=16)] = []


class StudioUnsupportedReason(BaseModel):
    model_config = _CLOSED

    code: Literal[
        "historical_bans_unavailable",
        "capability_unavailable",
        "real_data_disabled",
        "game_unavailable",
        "ambiguous_request",
    ]
    message: Annotated[str, Field(min_length=1, max_length=240)]
    missing_capability: CapabilityId | None = None


class StudioModelResponse(BaseModel):
    """Structured provider output. It is untrusted until parsed and server-validated."""

    model_config = _CLOSED

    status: Literal["candidate", "unsupported"]
    unsupported_reasons: Annotated[list[StudioUnsupportedReason], Field(max_length=8)] = []
    workspace: StudioWorkspaceDraft | None = None


class StudioGenerationRequest(BaseModel):
    model_config = _CLOSED

    intent: Annotated[str, Field(min_length=8, max_length=4000)]
    game: GameId
    session_id: Annotated[str, Field(pattern=r"^[a-f0-9]{32}$")]
    base_spec: WorkspaceSpec | None = None


class StudioUsage(BaseModel):
    model_config = _CLOSED

    prompt_tokens: int | None = None
    completion_tokens: int | None = None
    total_tokens: int | None = None


class StudioGenerationResult(BaseModel):
    model_config = _CLOSED

    status: Literal["candidate", "invalid", "unsupported"]
    candidate: WorkspaceSpec | None
    validation: WorkspaceValidation | None
    unsupported_reasons: list[StudioUnsupportedReason]
    provider: str
    model: str | None
    game: GameId
    manifest_version: str
    usage: StudioUsage
    warnings: list[str]
    privacy_notice: str


class StudioLimits(BaseModel):
    model_config = _CLOSED

    max_intent_chars: int
    max_output_bytes: int
    timeout_seconds: float
    max_output_tokens: int
    max_requests_per_session: int
    max_tokens_per_session: int


class StudioUsageTotals(BaseModel):
    model_config = _CLOSED

    request_count: int
    prompt_tokens: int
    completion_tokens: int


class StudioStatus(BaseModel):
    model_config = _CLOSED

    enabled: bool
    provider: str
    provider_type: Literal["disabled", "simulation", "live"]
    model: str | None
    reason: str
    manifest_version: str
    limits: StudioLimits
    usage: StudioUsageTotals
    session_usage: StudioUsageTotals | None = None
    privacy_notice: str
