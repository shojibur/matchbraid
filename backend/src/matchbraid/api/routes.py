"""Versioned `/api/v1` routes. Routes adapt HTTP to the registry, validator, and store only."""

from __future__ import annotations

import json
from typing import Annotated, Any, Literal

from fastapi import APIRouter, Depends, Query, Request
from pydantic import BaseModel
from sqlalchemy.exc import SQLAlchemyError

from matchbraid import __version__
from matchbraid.api.envelopes import ERROR_RESPONSES, AppError, Envelope, ErrorCode, meta
from matchbraid.db import migration_state
from matchbraid.registries import (
    Availability,
    Capability,
    DataMode,
    EvidenceClassification,
    FilterKind,
    Game,
    GameId,
    Interaction,
    Metric,
    Registry,
    SourceSupport,
)
from matchbraid.workspaces.predefined import PredefinedTool
from matchbraid.workspaces.spec import MAX_SPEC_BYTES, WorkspaceSpec
from matchbraid.workspaces.store import (
    CursorInvalidError,
    RevisionConflictError,
    StoredWorkspace,
    WorkspaceNotFoundError,
    WorkspaceStore,
)
from matchbraid.workspaces.validation import ValidationStatus, WorkspaceValidation, validate_workspace

router = APIRouter(prefix="/api/v1", responses=ERROR_RESPONSES)

_SPEC_BODY: dict[str, Any] = {
    "requestBody": {
        "required": True,
        "content": {"application/json": {"schema": {"$ref": "#/components/schemas/WorkspaceSpec"}}},
    }
}


def get_registry(request: Request) -> Registry:
    registry: Registry = request.app.state.registry
    return registry


def get_store(request: Request) -> WorkspaceStore:
    store: WorkspaceStore = request.app.state.store
    return store


def get_predefined(request: Request) -> dict[str, PredefinedTool]:
    tools: dict[str, PredefinedTool] = request.app.state.predefined_tools
    return tools


RegistryDep = Annotated[Registry, Depends(get_registry)]
StoreDep = Annotated[WorkspaceStore, Depends(get_store)]
PredefinedDep = Annotated[dict[str, PredefinedTool], Depends(get_predefined)]
GameQuery = Annotated[GameId | None, Query(description="Restrict results to one registered game.")]


# --- Response models -------------------------------------------------------------------------


class HealthStatus(BaseModel):
    status: Literal["ok"]


class ReadinessStatus(BaseModel):
    status: Literal["ready"]
    database: Literal["ok"]
    migration_revision: str


class ModeStatus(BaseModel):
    status: Literal["enabled", "disabled"]
    reason: str


class SystemStatus(BaseModel):
    version: str
    data_mode: DataMode
    synthetic_mode: ModeStatus
    metadata_mode: ModeStatus
    grid_mode: ModeStatus
    runtime_ai: ModeStatus
    registry_version: str


class CapabilityCoverage(BaseModel):
    registered: int
    available: int
    unavailable: int
    unsupported: int


class DatasetStatus(BaseModel):
    game: GameId
    data_mode: DataMode
    status: Literal["not_configured", "not_authorized", "processing", "partial", "ready", "error"]
    reason: str
    dataset_version: str | None
    metadata_mode: ModeStatus
    grid_mode: ModeStatus
    capability_coverage: CapabilityCoverage
    integrity_issue_categories: list[str]


class ComponentEntry(BaseModel):
    component_id: str
    version: int
    name: str
    games: list[GameId]
    metric_mode: Literal["required", "none"]
    filter_kinds: list[str]
    evidence_classifications: list[EvidenceClassification]
    availability: Availability
    parameter_schema: dict[str, Any]


class CapabilityEntry(BaseModel):
    capability_id: str
    game: GameId
    name: str
    source_support: SourceSupport
    availability: Availability


class PredefinedToolEntry(BaseModel):
    tool_id: str
    title: str
    description: str
    game: GameId
    validation_status: ValidationStatus
    spec: WorkspaceSpec


class WorkspaceRecord(BaseModel):
    id: str
    revision: int
    schema_version: int
    data_mode: DataMode
    content_digest: str
    created_at: str
    updated_at: str
    spec: WorkspaceSpec
    validation: WorkspaceValidation


class WorkspaceSummary(BaseModel):
    id: str
    title: str
    game: GameId
    data_mode: DataMode
    revision: int
    content_digest: str
    origin_kind: Literal["predefined_tool", "template", "ai_generated"]
    validation_status: ValidationStatus
    created_at: str
    updated_at: str


class WorkspacePage(BaseModel):
    items: list[WorkspaceSummary]
    next_cursor: str | None


class DeletedWorkspace(BaseModel):
    id: str
    deleted: Literal[True]


_GRID_DISABLED = ModeStatus(status="disabled", reason="real_data_validation_gate_not_passed")
_METADATA_DISABLED = ModeStatus(status="disabled", reason="metadata_activation_gate_not_passed")
_METADATA_ENABLED = ModeStatus(status="enabled", reason="owner_attested_metadata_active")


# --- System -----------------------------------------------------------------------------------


@router.get("/health", tags=["system"])
def health(request: Request) -> Envelope[HealthStatus]:
    return Envelope(data=HealthStatus(status="ok"), meta=meta(request))


@router.get("/ready", tags=["system"])
def ready(request: Request) -> Envelope[ReadinessStatus]:
    try:
        current, head = migration_state(request.app.state.engine)
    except SQLAlchemyError as error:
        raise AppError(
            503, ErrorCode.SERVICE_NOT_READY, "The application database is unavailable.", retryable=True
        ) from error
    if current is None or current != head:
        raise AppError(
            503,
            ErrorCode.SERVICE_NOT_READY,
            "Database migrations are not at the expected revision.",
            retryable=True,
        )
    return Envelope(data=ReadinessStatus(status="ready", database="ok", migration_revision=current), meta=meta(request))


@router.get("/system/status", tags=["system"])
def system_status(request: Request, registry: RegistryDep) -> Envelope[SystemStatus]:
    settings = request.app.state.settings
    runtime_ai = (
        ModeStatus(status="enabled", reason="runtime_ai_provider_configured")
        if settings.ai_provider != "disabled"
        else ModeStatus(status="disabled", reason="runtime_ai_disabled_by_default")
    )
    data_mode = request.app.state.data_mode
    return Envelope(
        data=SystemStatus(
            version=__version__,
            data_mode=data_mode,
            synthetic_mode=(
                ModeStatus(status="enabled", reason="default_development_mode")
                if data_mode == "synthetic"
                else ModeStatus(status="disabled", reason="metadata_mode_active")
            ),
            metadata_mode=_METADATA_ENABLED if data_mode == "grid_metadata" else _METADATA_DISABLED,
            grid_mode=_GRID_DISABLED,
            runtime_ai=runtime_ai,
            registry_version=registry.version,
        ),
        meta=meta(request),
    )


# --- Catalog ----------------------------------------------------------------------------------


@router.get("/games", tags=["catalog"])
def list_games(request: Request, registry: RegistryDep) -> Envelope[list[Game]]:
    return Envelope(data=list(registry.games.values()), meta=meta(request))


@router.get("/datasets/status", tags=["catalog"])
def dataset_status(request: Request, registry: RegistryDep, game: GameQuery = None) -> Envelope[list[DatasetStatus]]:
    statuses = []
    data_mode = request.app.state.data_mode
    activation = request.app.state.metadata_activation
    for game_id in registry.games:
        if game is not None and game_id != game:
            continue
        capabilities = [item for item in registry.capabilities.values() if item.game == game_id]
        descriptor = registry.dataset(game_id, data_mode)
        availability = [
            item.availability.metadata if data_mode == "grid_metadata" else item.availability.synthetic
            for item in capabilities
        ]
        statuses.append(
            DatasetStatus(
                game=game_id,  # type: ignore[arg-type]
                data_mode=data_mode,
                status=descriptor.status,
                reason=descriptor.reason,
                dataset_version=descriptor.dataset_version,
                metadata_mode=_METADATA_ENABLED if data_mode == "grid_metadata" else _METADATA_DISABLED,
                grid_mode=_GRID_DISABLED,
                capability_coverage=CapabilityCoverage(
                    registered=len(capabilities),
                    available=sum(value == "available" for value in availability),
                    unavailable=sum(value == "unavailable" for value in availability),
                    unsupported=sum(value == "unsupported" for value in availability),
                ),
                integrity_issue_categories=(
                    sorted(activation.excluded_game_reasons)
                    if data_mode == "grid_metadata" and activation is not None and game_id == "lol"
                    else []
                ),
            )
        )
    return Envelope(data=statuses, meta=meta(request))


@router.get("/capabilities", tags=["catalog"])
def list_capabilities(
    request: Request, registry: RegistryDep, game: GameQuery = None
) -> Envelope[list[CapabilityEntry]]:
    items: list[Capability] = [item for item in registry.capabilities.values() if game in (None, item.game)]
    return Envelope(data=[CapabilityEntry(**item.model_dump()) for item in items], meta=meta(request))


@router.get("/metrics", tags=["catalog"])
def list_metrics(request: Request, registry: RegistryDep, game: GameQuery = None) -> Envelope[list[Metric]]:
    return Envelope(data=[item for item in registry.metrics.values() if game in (None, item.game)], meta=meta(request))


@router.get("/components", tags=["catalog"])
def list_components(request: Request, registry: RegistryDep, game: GameQuery = None) -> Envelope[list[ComponentEntry]]:
    entries = [
        ComponentEntry(
            component_id=item.component_id,
            version=item.version,
            name=item.name,
            games=list(item.games),
            metric_mode=item.metric_mode,
            filter_kinds=list(item.filter_kinds),
            evidence_classifications=list(item.evidence_classifications),
            availability=item.availability,
            parameter_schema=item.parameters_model.model_json_schema(),
        )
        for item in registry.components.values()
        if game is None or game in item.games
    ]
    return Envelope(data=entries, meta=meta(request))


@router.get("/filters", tags=["catalog"])
def list_filters(request: Request, registry: RegistryDep, game: GameQuery = None) -> Envelope[list[FilterKind]]:
    return Envelope(
        data=[item for item in registry.filter_kinds.values() if game is None or game in item.games],
        meta=meta(request),
    )


@router.get("/interactions", tags=["catalog"])
def list_interactions(request: Request, registry: RegistryDep) -> Envelope[list[Interaction]]:
    return Envelope(data=list(registry.interactions.values()), meta=meta(request))


@router.get("/predefined-tools", tags=["catalog"])
def list_predefined_tools(
    request: Request, registry: RegistryDep, tools: PredefinedDep, game: GameQuery = None
) -> Envelope[list[PredefinedToolEntry]]:
    entries = []
    for tool in tools.values():
        if game is not None and tool.spec.workspace.game != game:
            continue
        validation, _ = validate_workspace(
            tool.spec.model_dump(mode="json"), registry, data_mode=request.app.state.data_mode
        )
        entries.append(
            PredefinedToolEntry(
                tool_id=tool.tool_id,
                title=tool.spec.workspace.title,
                description=tool.spec.workspace.description,
                game=tool.spec.workspace.game,
                validation_status=validation.status,
                spec=tool.spec,
            )
        )
    return Envelope(data=entries, meta=meta(request))


# --- Workspaces -------------------------------------------------------------------------------


async def _json_body(request: Request) -> object:
    body = await request.body()
    if len(body) > MAX_SPEC_BYTES:
        raise AppError(413, ErrorCode.REQUEST_TOO_LARGE, "The workspace specification exceeds the size limit.")
    try:
        return json.loads(body)
    except (ValueError, UnicodeDecodeError) as error:
        raise AppError(400, ErrorCode.REQUEST_INVALID, "The request body must be valid JSON.") from error


async def _valid_spec(request: Request, registry: Registry) -> WorkspaceSpec:
    validation, spec = validate_workspace(await _json_body(request), registry, data_mode=request.app.state.data_mode)
    if validation.status == "invalid" or spec is None:
        raise AppError(
            422,
            ErrorCode.WORKSPACE_SPEC_INVALID,
            "The workspace specification is invalid and was not saved.",
            issues=validation.issues,
        )
    return spec


def _record(stored: StoredWorkspace, registry: Registry) -> WorkspaceRecord:
    validation, _ = validate_workspace(stored.spec.model_dump(mode="json"), registry, data_mode=stored.data_mode)
    return WorkspaceRecord(
        id=stored.id,
        revision=stored.revision,
        schema_version=stored.schema_version,
        data_mode=stored.data_mode,
        content_digest=stored.content_digest,
        created_at=stored.created_at,
        updated_at=stored.updated_at,
        spec=stored.spec,
        validation=validation,
    )


def _workspace_id(workspace_id: str) -> str:
    if len(workspace_id) != 32 or any(char not in "0123456789abcdef" for char in workspace_id):
        raise AppError(404, ErrorCode.WORKSPACE_NOT_FOUND, "The workspace does not exist.")
    return workspace_id


@router.post("/workspaces/validate", tags=["workspaces"], openapi_extra=_SPEC_BODY)
async def validate_spec(request: Request, registry: RegistryDep) -> Envelope[WorkspaceValidation]:
    """Validate a candidate WorkspaceSpec. Never saves and never executes analytical queries."""
    validation, _ = validate_workspace(await _json_body(request), registry, data_mode=request.app.state.data_mode)
    return Envelope(data=validation, meta=meta(request))


@router.get("/workspaces", tags=["workspaces"])
def list_workspaces(
    request: Request,
    registry: RegistryDep,
    store: StoreDep,
    game: GameQuery = None,
    q: Annotated[str | None, Query(max_length=120, description="Case-insensitive title search.")] = None,
    page_size: Annotated[int, Query(ge=1, le=100)] = 50,
    cursor: Annotated[str | None, Query(max_length=256)] = None,
) -> Envelope[WorkspacePage]:
    try:
        items, next_cursor = store.list(game=game, query=q, page_size=page_size, cursor=cursor)
    except CursorInvalidError as error:
        raise AppError(
            422, ErrorCode.CURSOR_INVALID, "The page cursor is invalid.", field_path="query.cursor"
        ) from error
    summaries = [
        WorkspaceSummary(
            id=item.id,
            title=item.title,
            game=item.spec.workspace.game,
            data_mode=item.data_mode,
            revision=item.revision,
            content_digest=item.content_digest,
            origin_kind=item.spec.workspace.origin.kind,
            validation_status=validate_workspace(item.spec.model_dump(mode="json"), registry, data_mode=item.data_mode)[
                0
            ].status,
            created_at=item.created_at,
            updated_at=item.updated_at,
        )
        for item in items
    ]
    return Envelope(data=WorkspacePage(items=summaries, next_cursor=next_cursor), meta=meta(request))


@router.post("/workspaces", tags=["workspaces"], status_code=201, openapi_extra=_SPEC_BODY)
async def create_workspace(request: Request, registry: RegistryDep, store: StoreDep) -> Envelope[WorkspaceRecord]:
    spec = await _valid_spec(request, registry)
    return Envelope(data=_record(store.create(spec), registry), meta=meta(request))


@router.get("/workspaces/{workspace_id}", tags=["workspaces"])
def get_workspace(
    workspace_id: str, request: Request, registry: RegistryDep, store: StoreDep
) -> Envelope[WorkspaceRecord]:
    """Open a workspace. Validation is recomputed against the current registries on every open."""
    try:
        stored = store.get(_workspace_id(workspace_id))
    except WorkspaceNotFoundError as error:
        raise AppError(404, ErrorCode.WORKSPACE_NOT_FOUND, "The workspace does not exist.") from error
    return Envelope(data=_record(stored, registry), meta=meta(request))


@router.put("/workspaces/{workspace_id}", tags=["workspaces"], openapi_extra=_SPEC_BODY)
async def update_workspace(
    workspace_id: str,
    request: Request,
    registry: RegistryDep,
    store: StoreDep,
    expected_revision: Annotated[int, Query(ge=1, description="Revision the client last read.")],
) -> Envelope[WorkspaceRecord]:
    checked_id = _workspace_id(workspace_id)
    spec = await _valid_spec(request, registry)
    try:
        stored = store.update(checked_id, expected_revision, spec)
    except WorkspaceNotFoundError as error:
        raise AppError(404, ErrorCode.WORKSPACE_NOT_FOUND, "The workspace does not exist.") from error
    except RevisionConflictError as error:
        raise AppError(
            409,
            ErrorCode.REVISION_CONFLICT,
            "The workspace changed since it was opened. Reload it before saving.",
            field_path="query.expected_revision",
        ) from error
    return Envelope(data=_record(stored, registry), meta=meta(request))


@router.delete("/workspaces/{workspace_id}", tags=["workspaces"])
def delete_workspace(workspace_id: str, request: Request, store: StoreDep) -> Envelope[DeletedWorkspace]:
    """Permanently delete a workspace (approved local retention model: kept until explicitly deleted)."""
    try:
        store.delete(_workspace_id(workspace_id))
    except WorkspaceNotFoundError as error:
        raise AppError(404, ErrorCode.WORKSPACE_NOT_FOUND, "The workspace does not exist.") from error
    return Envelope(data=DeletedWorkspace(id=workspace_id, deleted=True), meta=meta(request))
