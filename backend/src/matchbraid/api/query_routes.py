"""Analytical query execution, filter options, and Evidence DNA routes.

A query names a persisted workspace, the revision and digest the client rendered, a component
instance, and filter values. The server reloads the persisted spec, revalidates it against the
current registry and dataset, enforces `executable_instance_ids`, checks every filter value against
the registered options, and only then runs the registered metric. Nothing in the request is SQL,
code, a file path, or a source identifier, and client-side validation results are never trusted.
"""

from __future__ import annotations

from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Path, Request
from pydantic import BaseModel, ConfigDict, Field, ValidationError

from matchbraid.analytics.evidence import AppliedFilter, EvidenceRecord, EvidenceStore, evidence_ref
from matchbraid.analytics.lol_draft import FilterOption, MetricResult
from matchbraid.analytics.metrics import MetricImplementation, MetricRequest
from matchbraid.api.envelopes import ERROR_RESPONSES, AppError, Envelope, ErrorCode, meta
from matchbraid.api.routes import GameQuery, RegistryDep, StoreDep
from matchbraid.registries import DatasetState, EvidenceClassification, GameId
from matchbraid.workspaces.spec import LocalId, WorkspaceId
from matchbraid.workspaces.store import WorkspaceNotFoundError
from matchbraid.workspaces.validation import executable_instance_ids, validate_workspace

router = APIRouter(prefix="/api/v1", responses=ERROR_RESPONSES)

FilterValue = Annotated[str, Field(pattern=r"^[A-Za-z0-9][A-Za-z0-9._:-]{0,63}$")]


def get_metric_implementations(request: Request) -> dict[str, MetricImplementation]:
    implementations: dict[str, MetricImplementation] = request.app.state.metric_implementations
    return implementations


def get_evidence_store(request: Request) -> EvidenceStore:
    store: EvidenceStore = request.app.state.evidence_store
    return store


ImplementationsDep = Annotated[dict[str, MetricImplementation], Depends(get_metric_implementations)]
EvidenceDep = Annotated[EvidenceStore, Depends(get_evidence_store)]


class QueryRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    workspace_id: WorkspaceId
    revision: Annotated[int, Field(ge=1, le=1_000_000)]
    spec_digest: Annotated[str, Field(pattern=r"^sha256:[a-f0-9]{64}$")]
    instance_id: LocalId
    filters: Annotated[
        dict[LocalId, FilterValue | None],
        Field(
            default_factory=dict,
            max_length=16,
            description="Shared filter values by filter_id; omitted = spec default.",
        ),
    ]


class QueryResult(BaseModel):
    status: Literal["ok", "no_eligible_games"]
    data_mode: Literal["synthetic", "grid_metadata"]
    synthetic: bool
    workspace_id: str
    revision: int
    spec_digest: str
    instance_id: str
    component_id: str
    metric_id: str
    metric_version: int
    calculation_version: str
    dataset_version: str
    applied_filters: list[AppliedFilter]
    result: MetricResult
    evidence_ref: str
    evidence_classification: EvidenceClassification


class FilterOptions(BaseModel):
    game: GameId
    dataset_status: DatasetState
    dataset_version: str | None
    data_mode: Literal["synthetic", "grid_metadata"]
    synthetic: bool
    options: dict[str, list[FilterOption]]


@router.get("/filter-options", tags=["analytics"])
def filter_options(
    request: Request, registry: RegistryDep, implementations: ImplementationsDep, game: GameQuery = None
) -> Envelope[list[FilterOptions]]:
    """Valid shared-filter values for each game, read from the loaded dataset (never hardcoded)."""
    entries = []
    for game_id, entry in registry.games.items():
        if game is not None and game_id != game:
            continue
        options: dict[str, list[FilterOption]] = {}
        game_implementations = [
            implementation
            for implementation in implementations.values()
            if registry.metrics[implementation.metric_id].game == game_id
        ]
        for implementation in game_implementations:
            for kind, values in implementation.filter_options().items():
                options.setdefault(kind, values)
        data_mode = request.app.state.data_mode
        descriptor = registry.dataset(game_id, data_mode)
        synthetic = data_mode == "synthetic"
        entries.append(
            FilterOptions(
                game=entry.game_id,
                dataset_status=descriptor.status,
                dataset_version=descriptor.dataset_version,
                data_mode=data_mode,
                synthetic=synthetic,
                options=options,
            )
        )
    return Envelope(data=entries, meta=meta(request))


@router.post("/queries", tags=["analytics"])
def run_query(
    body: QueryRequest,
    request: Request,
    registry: RegistryDep,
    store: StoreDep,
    implementations: ImplementationsDep,
    evidence: EvidenceDep,
) -> Envelope[QueryResult]:
    try:
        stored = store.get(body.workspace_id)
    except WorkspaceNotFoundError as error:
        raise AppError(404, ErrorCode.WORKSPACE_NOT_FOUND, "The workspace does not exist.") from error
    if stored.revision != body.revision or stored.content_digest != body.spec_digest:
        raise AppError(
            409,
            ErrorCode.WORKSPACE_STALE,
            "The workspace changed since it was rendered. Reload it before querying.",
            field_path="body.revision",
        )

    data_mode = request.app.state.data_mode
    validation, spec = validate_workspace(stored.spec.model_dump(mode="json"), registry, data_mode=data_mode)
    if spec is None or validation.status == "invalid" or validation.spec_digest != stored.content_digest:
        raise AppError(
            422,
            ErrorCode.COMPONENT_NOT_EXECUTABLE,
            "The saved workspace is not valid under the current registry.",
            issues=validation.issues,
        )
    instance = next((item for item in spec.components if item.instance_id == body.instance_id), None)
    if instance is None:
        raise AppError(
            404, ErrorCode.COMPONENT_NOT_FOUND, "The workspace has no such component.", field_path="body.instance_id"
        )
    if body.instance_id not in executable_instance_ids(validation):
        raise AppError(
            422,
            ErrorCode.COMPONENT_NOT_EXECUTABLE,
            "This component is not authorized to execute under the workspace's current validation.",
            field_path="body.instance_id",
            issues=validation.issues,
        )
    implementation = implementations.get(instance.metric_id or "")
    if implementation is None:
        raise AppError(
            422, ErrorCode.METRIC_NOT_IMPLEMENTED, "The component's metric has no registered implementation."
        )
    metric = registry.metrics[implementation.metric_id]
    component = registry.components[instance.component_id]

    scoped = [item for item in spec.shared_filters if instance.instance_id in item.component_scope]
    scoped_ids = {item.filter_id for item in scoped}
    for filter_id in sorted(body.filters):
        if filter_id not in scoped_ids:
            raise AppError(
                422, ErrorCode.FILTER_INVALID, "The filter does not apply to this component.", field_path="body.filters"
            )
    options = implementation.filter_options()
    effective: dict[str, str | None] = {}
    applied: list[AppliedFilter] = []
    for shared in scoped:
        value = body.filters.get(shared.filter_id, shared.default)  # an explicit null clears the default
        if shared.kind not in metric.filter_kinds or shared.kind in effective:
            raise AppError(
                422, ErrorCode.FILTER_INVALID, "The filter is not supported by this metric.", field_path="body.filters"
            )
        allowed = {option.value: option.label for option in options.get(shared.kind, [])}
        if value is not None and value not in allowed:
            raise AppError(
                422,
                ErrorCode.FILTER_INVALID,
                "The filter value is not an available option for this dataset.",
                field_path=f"body.filters.{shared.filter_id}",
            )
        effective[shared.kind] = value
        applied.append(
            AppliedFilter(
                filter_id=shared.filter_id,
                kind=shared.kind,
                label=shared.label,
                value=value,
                value_label=None if value is None else allowed[value],
            )
        )

    try:
        parameters = component.parameters_model.model_validate(instance.parameters, strict=True)
    except ValidationError as error:  # validation already checked this; never run on bad parameters
        raise AppError(422, ErrorCode.COMPONENT_NOT_EXECUTABLE, "The component parameters are invalid.") from error
    try:
        output = implementation.execute(
            MetricRequest(component_id=component.component_id, parameters=parameters, filters=effective)
        )
    except ValueError as error:
        raise AppError(
            422,
            ErrorCode.COMPONENT_NOT_EXECUTABLE,
            "The component parameters are not valid for this metric.",
            field_path="body.instance_id",
        ) from error
    if output.classification not in instance.evidence_policy.allowed_classifications:
        raise AppError(
            422,
            ErrorCode.EVIDENCE_POLICY_UNSATISFIED,
            "The result's evidence classification is not allowed by this component's evidence policy.",
        )

    dataset = implementation.dataset
    parameter_values = parameters.model_dump(mode="json")
    reference = evidence_ref(
        {
            "workspace_id": stored.id,
            "revision": stored.revision,
            "spec_digest": stored.content_digest,
            "instance_id": instance.instance_id,
            "metric_id": metric.metric_id,
            "calculation_version": implementation.calculation_version,
            "dataset_version": dataset.dataset_version,
            "dataset_digest": dataset.dataset_digest,
            "registry_version": registry.version,
            "filters": [item.model_dump(mode="json") for item in applied],
            "parameters": parameter_values,
        }
    )
    evidence.put_with_result(
        EvidenceRecord(
            evidence_ref=reference,
            classification=output.classification,
            data_mode="synthetic" if dataset.synthetic else "grid_metadata",
            synthetic=dataset.synthetic,
            metric_id=metric.metric_id,
            metric_name=metric.name,
            metric_version=metric.version,
            calculation_version=implementation.calculation_version,
            calculation_definition=implementation.calculation_definition,
            unit_of_analysis=implementation.unit_of_analysis,
            eligibility_policy=list(implementation.eligibility_policy),
            dataset_id=dataset.dataset_id,
            dataset_version=dataset.dataset_version,
            dataset_digest=dataset.dataset_digest,
            registry_version=registry.version,
            workspace_id=stored.id,
            workspace_revision=stored.revision,
            spec_digest=stored.content_digest,
            instance_id=instance.instance_id,
            component_id=component.component_id,
            applied_filters=applied,
            parameters=parameter_values,
            sample=output.result.sample,
            source_references=list(output.source_references),
            source_references_truncated=output.source_references_truncated,
            limitations=list(implementation.limitations),
        ),
        output.result.model_dump(mode="json"),
    )
    return Envelope(
        data=QueryResult(
            status="ok" if output.result.sample.eligible_game_count > 0 else "no_eligible_games",
            data_mode="synthetic" if dataset.synthetic else "grid_metadata",
            synthetic=dataset.synthetic,
            workspace_id=stored.id,
            revision=stored.revision,
            spec_digest=stored.content_digest,
            instance_id=instance.instance_id,
            component_id=component.component_id,
            metric_id=metric.metric_id,
            metric_version=metric.version,
            calculation_version=implementation.calculation_version,
            dataset_version=dataset.dataset_version,
            applied_filters=applied,
            result=output.result,
            evidence_ref=reference,
            evidence_classification=output.classification,
        ),
        meta=meta(request),
    )


@router.get("/evidence/{evidence_ref}", tags=["analytics"])
def get_evidence(
    request: Request, evidence: EvidenceDep, evidence_ref: Annotated[str, Path(max_length=64)]
) -> Envelope[EvidenceRecord]:
    record = evidence.get(evidence_ref)
    if record is None:
        raise AppError(
            404,
            ErrorCode.EVIDENCE_NOT_FOUND,
            "The evidence record does not exist or has expired. Re-run the query to regenerate it.",
        )
    return Envelope(data=record, meta=meta(request))
