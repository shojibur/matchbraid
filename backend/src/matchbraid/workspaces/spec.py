"""WorkspaceSpec v1: the single declarative workspace contract (see docs/WORKSPACE_SPEC.md).

The models are strict and closed: unknown keys, coerced types, and unbounded collections are
rejected. Structural validity says nothing about executability; see `validation.py`.
"""

from __future__ import annotations

import hashlib
import json
from typing import Annotated, Any, Literal

from pydantic import BaseModel, ConfigDict, Field, StrictBool, StrictInt, StrictStr

from matchbraid.registries import EvidenceClassification, GameId

SCHEMA_VERSION = 1
MAX_SPEC_BYTES = 65536
MAX_JSON_DEPTH = 8

LocalId = Annotated[str, Field(pattern=r"^[a-z0-9][a-z0-9-]{0,63}$")]
RegistryId = Annotated[str, Field(pattern=r"^[a-z0-9][a-z0-9._-]{0,79}$")]
CapabilityId = Annotated[str, Field(pattern=r"^CAP-[A-Z]{2,8}-[0-9]{3}$")]
EvidenceRef = Annotated[str, Field(pattern=r"^ev_[a-z0-9]{8,64}$")]
WorkspaceId = Annotated[str, Field(pattern=r"^[a-f0-9]{32}$")]
ParameterScalar = StrictBool | StrictInt | Annotated[StrictStr, Field(max_length=120)] | None
ParameterValue = ParameterScalar | Annotated[list[StrictStr | StrictInt], Field(max_length=16)]

_CLOSED = ConfigDict(extra="forbid", strict=True)


class Origin(BaseModel):
    model_config = _CLOSED

    kind: Literal["predefined_tool", "template", "ai_generated"]
    template_id: RegistryId | None


class WorkspaceMeta(BaseModel):
    model_config = _CLOSED

    id: WorkspaceId | None
    title: Annotated[str, Field(min_length=1, max_length=120)]
    description: Annotated[str, Field(max_length=1000)]
    game: GameId
    revision: Annotated[int, Field(ge=1, le=1_000_000)]
    origin: Origin


class DataRequirements(BaseModel):
    model_config = _CLOSED

    capabilities: Annotated[list[CapabilityId], Field(max_length=64)]
    metrics: Annotated[list[RegistryId], Field(max_length=32)]
    coverage_policy: Literal["require_all", "allow_partial"]


class Layout(BaseModel):
    model_config = _CLOSED

    columns: Annotated[int, Field(ge=1, le=24)]
    row_height: Annotated[int, Field(ge=8, le=200)]
    gap: Annotated[int, Field(ge=0, le=64)]


class Position(BaseModel):
    model_config = _CLOSED

    x: Annotated[int, Field(ge=0, le=23)]
    y: Annotated[int, Field(ge=0, le=199)]
    w: Annotated[int, Field(ge=1, le=24)]
    h: Annotated[int, Field(ge=1, le=100)]


class EvidencePolicy(BaseModel):
    model_config = _CLOSED

    required: bool
    allowed_classifications: Annotated[list[EvidenceClassification], Field(min_length=1, max_length=8)]


class ComponentInstance(BaseModel):
    model_config = _CLOSED

    instance_id: LocalId
    component_id: RegistryId
    component_version: Annotated[int, Field(ge=1, le=1000)]
    metric_id: RegistryId | None
    parameters: Annotated[
        dict[Annotated[str, Field(pattern=r"^[a-z][a-z0-9_]{0,39}$")], ParameterValue], Field(max_length=16)
    ]
    position: Position
    required_capabilities: Annotated[list[CapabilityId], Field(max_length=32)]
    evidence_policy: EvidencePolicy


class SharedFilter(BaseModel):
    model_config = _CLOSED

    filter_id: LocalId
    kind: RegistryId
    label: Annotated[str, Field(min_length=1, max_length=60)]
    default: Annotated[str, Field(pattern=r"^[A-Za-z0-9][A-Za-z0-9._:-]{0,63}$")] | None
    component_scope: Annotated[list[LocalId], Field(min_length=1, max_length=24)]


class InteractionSpec(BaseModel):
    model_config = _CLOSED

    interaction_id: LocalId
    source_filter_id: LocalId
    event: RegistryId
    targets: Annotated[list[LocalId], Field(min_length=1, max_length=24)]
    action: RegistryId


ScenarioKey = Annotated[str, Field(pattern=r"^[A-Za-z0-9][A-Za-z0-9._:-]{0,127}$")]


class ScenarioSelection(BaseModel):
    model_config = _CLOSED

    selection_id: ScenarioKey
    team_id: ScenarioKey
    action: Literal["pick", "ban"]
    champion_id: ScenarioKey
    role: Literal["top", "jungle", "middle", "bottom", "support"] | None = None


class ScenarioGame(BaseModel):
    model_config = _CLOSED

    game_id: LocalId
    game_number: Annotated[int, Field(ge=1, le=5)]
    status: Literal["hypothetical", "completed"]
    blue_team_id: ScenarioKey
    red_team_id: ScenarioKey
    selections: Annotated[list[ScenarioSelection], Field(max_length=20)] = Field(default_factory=list)


class ScenarioPool(BaseModel):
    model_config = _CLOSED

    team_id: ScenarioKey
    role: Literal["top", "jungle", "middle", "bottom", "support"]
    champion_ids: Annotated[list[ScenarioKey], Field(max_length=64)]
    source: Literal["coach_authored"] = "coach_authored"


class DraftScenario(BaseModel):
    model_config = _CLOSED

    scenario_id: LocalId
    name: Annotated[str, Field(min_length=1, max_length=80)]
    rules_profile_id: RegistryId
    champion_catalog_version: RegistryId
    best_of: Literal[1, 3, 5]
    team_ids: Annotated[list[ScenarioKey], Field(min_length=2, max_length=2)]
    games: Annotated[list[ScenarioGame], Field(min_length=1, max_length=5)]
    pools: Annotated[list[ScenarioPool], Field(max_length=20)] = Field(default_factory=list)


class WorkspaceSpec(BaseModel):
    model_config = _CLOSED

    schema_version: Literal[1]
    workspace: WorkspaceMeta
    data_requirements: DataRequirements
    layout: Layout
    components: Annotated[list[ComponentInstance], Field(min_length=1, max_length=24)]
    shared_filters: Annotated[list[SharedFilter], Field(max_length=16)]
    interactions: Annotated[list[InteractionSpec], Field(max_length=32)]
    evidence_references: Annotated[list[EvidenceRef], Field(max_length=32)]
    scenarios: Annotated[list[DraftScenario], Field(max_length=4)] = Field(default_factory=list)


def canonical_json(value: Any) -> str:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def spec_digest(spec: WorkspaceSpec) -> str:
    """Reproducible content digest.

    Server-assigned identity (`workspace.id`) and the persistence counter (`workspace.revision`)
    are excluded, so the same authored content always has the same digest wherever it is stored.
    """
    content = spec.model_dump(mode="json")
    content["workspace"].pop("id")
    content["workspace"].pop("revision")
    return "sha256:" + hashlib.sha256(canonical_json(content).encode("utf-8")).hexdigest()


def json_depth(value: Any, depth: int = 1) -> int:
    if isinstance(value, dict):
        return max((json_depth(item, depth + 1) for item in value.values()), default=depth)
    if isinstance(value, list):
        return max((json_depth(item, depth + 1) for item in value), default=depth)
    return depth
