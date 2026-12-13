"""Decision Drills, Strategy Playbook, and preparation-link APIs."""

from __future__ import annotations

from typing import Annotated, Literal, NoReturn

from fastapi import APIRouter, Depends, Query, Request

from matchbraid.api.envelopes import ERROR_RESPONSES, AppError, Envelope, ErrorCode, meta
from matchbraid.coaching.models import (
    Drill,
    DrillAttempt,
    DrillAttemptRequest,
    DrillCreateRequest,
    DrillListResponse,
    DrillReveal,
    DrillRevealRequest,
    DrillSourceDetail,
    DrillSourceOption,
    DrillUpdateRequest,
    MapGeometryOption,
    Strategy,
    StrategyCreateRequest,
    StrategyLinkDrillRequest,
    StrategyLinkFindingRequest,
    StrategyLinkWorkspaceRequest,
    StrategyListResponse,
    StrategyUpdateRequest,
)
from matchbraid.coaching.sources import source_detail, source_options
from matchbraid.coaching.store import (
    CoachingConflictError,
    CoachingRevisionConflictError,
    CoachingStore,
    DrillNotFoundError,
    StrategyNotFoundError,
)
from matchbraid.preparation.models import DrillLink, StrategyLink
from matchbraid.preparation.store import PreparationNotFoundError, PreparationStore

drills_router = APIRouter(
    prefix="/api/v1/drills",
    tags=["decision-drills"],
    responses=ERROR_RESPONSES,
)
playbook_router = APIRouter(
    prefix="/api/v1/playbook",
    tags=["strategy-playbook"],
    responses=ERROR_RESPONSES,
)


def get_coaching_store(request: Request) -> CoachingStore:
    store: CoachingStore = request.app.state.coaching_store
    return store


def get_preparation_store(request: Request) -> PreparationStore:
    store: PreparationStore = request.app.state.preparation_store
    return store


CoachingDep = Annotated[CoachingStore, Depends(get_coaching_store)]
PreparationDep = Annotated[PreparationStore, Depends(get_preparation_store)]


def _raise(error: Exception) -> NoReturn:
    if isinstance(error, DrillNotFoundError):
        raise AppError(404, ErrorCode.DRILL_NOT_FOUND, "The decision drill was not found.") from error
    if isinstance(error, StrategyNotFoundError):
        raise AppError(404, ErrorCode.STRATEGY_NOT_FOUND, "The strategy was not found.") from error
    if isinstance(error, PreparationNotFoundError):
        raise AppError(
            404, ErrorCode.MATCH_PREPARATION_NOT_FOUND, "The match preparation session was not found."
        ) from error
    if isinstance(error, CoachingRevisionConflictError):
        raise AppError(
            409,
            ErrorCode.REVISION_CONFLICT,
            "The coaching artifact changed since it was opened. Reload and retry.",
            field_path="expected_revision",
        ) from error
    if isinstance(error, CoachingConflictError):
        if error.code == "attempt_not_found":
            raise AppError(
                409,
                ErrorCode.COACHING_CONFLICT,
                "Record a participant response before revealing the sequence.",
            ) from error
        if error.code == "response_not_found":
            raise AppError(
                422,
                ErrorCode.REQUEST_INVALID,
                "The selected response is not defined for this drill.",
                field_path="selected_response_id",
            ) from error
        raise AppError(
            409,
            ErrorCode.COACHING_CONFLICT,
            f"Coaching conflict: {error.code.replace('_', ' ')}.",
        ) from error
    raise error


def _with_coaching_links(session: object, request: Request) -> object:
    store = get_coaching_store(request)
    drill_links = [DrillLink.model_validate(item) for item in store.drill_links_for_session(session.session_id)]  # type: ignore[attr-defined]
    strategy_links = [
        StrategyLink.model_validate(item)
        for item in store.strategy_links_for_session(session.session_id)  # type: ignore[attr-defined]
    ]
    return session.model_copy(  # type: ignore[attr-defined]
        update={"drill_links": drill_links, "strategy_links": strategy_links}
    )


# --- Decision Drills -------------------------------------------------------------------------


@drills_router.get("")
def list_drills(
    request: Request,
    store: CoachingDep,
    game: Annotated[str | None, Query(pattern=r"^(lol|valorant)$")] = None,
) -> Envelope[DrillListResponse]:
    return Envelope(data=DrillListResponse(items=store.list_drills(game=game)), meta=meta(request))


@drills_router.get("/sources")
def list_drill_sources(
    request: Request,
    store: CoachingDep,
    game: Annotated[Literal["lol", "valorant"], Query()],
) -> Envelope[list[DrillSourceOption]]:
    options = source_options(game=game, workspaces=store._workspaces)
    return Envelope(data=options, meta=meta(request))


@drills_router.get("/sources/{source_type}/{source_id}")
def get_drill_source(
    source_type: Literal["match", "round", "draft_scenario", "manual"],
    source_id: str,
    request: Request,
    store: CoachingDep,
    game: Annotated[Literal["lol", "valorant"], Query()],
) -> Envelope[DrillSourceDetail]:
    if source_type == "manual":
        raise AppError(422, ErrorCode.REQUEST_INVALID, "Unsupported source type.")
    detail = source_detail(
        game=game,
        source_type=source_type,
        source_id=source_id,
        workspaces=store._workspaces,
    )
    if detail is None:
        raise AppError(404, ErrorCode.DRILL_NOT_FOUND, "The drill source was not found.")
    source_kind, resolved_type, resolved_id, label, version, events = detail
    return Envelope(
        data=DrillSourceDetail(
            game=game,
            source_type=resolved_type,
            source_id=resolved_id,
            source_kind=source_kind,
            label=label,
            source_version=version,
            event_count=len(events),
            sequence=events,
        ),
        meta=meta(request),
    )


@drills_router.post("", status_code=201)
def create_drill(body: DrillCreateRequest, request: Request, store: CoachingDep) -> Envelope[Drill]:
    try:
        if body.source_type == "manual":
            events = [
                event.model_copy(update={"sequence": index})
                for index, event in enumerate(sorted(body.manual_events, key=lambda item: item.sequence), start=1)
            ]
            drill = store.create_drill(
                body,
                source_kind="coach_authored",
                source_type="manual",
                source_id="manual",
                source_label="Coach-authored situation",
                source_version="coach-authored-v1",
                events=events,
            )
        else:
            if body.source_id is None:
                raise AppError(422, ErrorCode.REQUEST_INVALID, "A source is required.")
            detail = source_detail(
                game=body.game,
                source_type=body.source_type,
                source_id=body.source_id,
                workspaces=store._workspaces,
            )
            if detail is None:
                raise AppError(404, ErrorCode.DRILL_NOT_FOUND, "The drill source was not found.")
            source_kind, resolved_type, source_id, label, version, events = detail
            drill = store.create_drill(
                body,
                source_kind=source_kind,
                source_type=resolved_type,
                source_id=source_id,
                source_label=label,
                source_version=version,
                events=events,
            )
    except Exception as error:
        _raise(error)
    return Envelope(data=drill, meta=meta(request))


@drills_router.get("/{drill_id}")
def get_drill(drill_id: str, request: Request, store: CoachingDep) -> Envelope[Drill]:
    try:
        drill = store.get_drill(drill_id)
    except Exception as error:
        _raise(error)
    return Envelope(data=drill, meta=meta(request))


@drills_router.get("/{drill_id}/preview")
def preview_drill(drill_id: str, request: Request, store: CoachingDep) -> Envelope[Drill]:
    try:
        drill = store.get_drill(drill_id)
    except Exception as error:
        _raise(error)
    return Envelope(data=drill, meta=meta(request))


@drills_router.patch("/{drill_id}")
def update_drill(drill_id: str, body: DrillUpdateRequest, request: Request, store: CoachingDep) -> Envelope[Drill]:
    try:
        drill = store.update_drill(drill_id, body)
    except Exception as error:
        _raise(error)
    return Envelope(data=drill, meta=meta(request))


@drills_router.post("/{drill_id}/duplicate", status_code=201)
def duplicate_drill(drill_id: str, request: Request, store: CoachingDep) -> Envelope[Drill]:
    try:
        drill = store.duplicate_drill(drill_id)
    except Exception as error:
        _raise(error)
    return Envelope(data=drill, meta=meta(request))


@drills_router.delete("/{drill_id}")
def delete_drill(drill_id: str, request: Request, store: CoachingDep) -> Envelope[dict[str, bool]]:
    try:
        store.delete_drill(drill_id)
    except Exception as error:
        _raise(error)
    return Envelope(data={"deleted": True}, meta=meta(request))


@drills_router.post("/{drill_id}/attempts", status_code=201)
def record_attempt(
    drill_id: str, body: DrillAttemptRequest, request: Request, store: CoachingDep
) -> Envelope[DrillAttempt]:
    try:
        attempt = store.record_attempt(drill_id, body)
    except Exception as error:
        _raise(error)
    return Envelope(data=attempt, meta=meta(request))


@drills_router.post("/{drill_id}/reveal")
def reveal_drill(
    drill_id: str, body: DrillRevealRequest, request: Request, store: CoachingDep
) -> Envelope[DrillReveal]:
    try:
        reveal = store.reveal(drill_id, body.attempt_id)
    except Exception as error:
        _raise(error)
    return Envelope(data=reveal, meta=meta(request))


@drills_router.put("/{drill_id}/workspaces/{workspace_id}")
def link_drill_workspace(drill_id: str, workspace_id: str, request: Request, store: CoachingDep) -> Envelope[Drill]:
    try:
        drill = store.link_drill_workspace(drill_id, workspace_id)
    except Exception as error:
        _raise(error)
    return Envelope(data=drill, meta=meta(request))


@drills_router.delete("/{drill_id}/workspace-links/{link_id}")
def unlink_drill_workspace(drill_id: str, link_id: str, request: Request, store: CoachingDep) -> Envelope[Drill]:
    try:
        drill = store.unlink_drill_workspace(drill_id, link_id)
    except Exception as error:
        _raise(error)
    return Envelope(data=drill, meta=meta(request))


@drills_router.put("/{drill_id}/preparations/{session_id}")
def link_drill_preparation(
    drill_id: str,
    session_id: str,
    request: Request,
    store: CoachingDep,
    preparations: PreparationDep,
) -> Envelope[Drill]:
    try:
        preparations.get(session_id)
        drill = store.link_drill_preparation(drill_id, session_id)
    except Exception as error:
        _raise(error)
    return Envelope(data=drill, meta=meta(request))


@drills_router.delete("/{drill_id}/preparations/{session_id}")
def unlink_drill_preparation(drill_id: str, session_id: str, request: Request, store: CoachingDep) -> Envelope[Drill]:
    try:
        drill = store.unlink_drill_preparation(drill_id, session_id)
    except Exception as error:
        _raise(error)
    return Envelope(data=drill, meta=meta(request))


# --- Strategy Playbook -----------------------------------------------------------------------


@playbook_router.get("")
def list_strategies(
    request: Request,
    store: CoachingDep,
    game: Annotated[str | None, Query(pattern=r"^(lol|valorant)$")] = None,
    query: Annotated[str | None, Query(max_length=120)] = None,
    tag: Annotated[str | None, Query(max_length=40)] = None,
    category: Annotated[str | None, Query(max_length=80)] = None,
    archived: bool = False,
) -> Envelope[StrategyListResponse]:
    items = store.list_strategies(game=game, query=query, tag=tag, category=category, archived=archived)
    return Envelope(data=StrategyListResponse(items=items), meta=meta(request))


@playbook_router.get("/maps")
def list_map_geometry(
    request: Request,
    game: Annotated[Literal["lol", "valorant"], Query()],
) -> Envelope[list[MapGeometryOption]]:
    if game != "valorant":
        return Envelope(data=[], meta=meta(request))
    from matchbraid.analytics.synthetic_valorant import build_dataset

    dataset = build_dataset()
    return Envelope(
        data=[
            MapGeometryOption(
                map_id=map_.map_id,
                map_name=map_.name,
                width=map_.width,
                height=map_.height,
                regions=[region.model_dump(mode="json") for region in map_.regions],
                callouts=[callout.model_dump(mode="json") for callout in map_.callouts],
                geometry_version=dataset.dataset_version,
            )
            for map_ in dataset.maps
        ],
        meta=meta(request),
    )


@playbook_router.post("", status_code=201)
def create_strategy(body: StrategyCreateRequest, request: Request, store: CoachingDep) -> Envelope[Strategy]:
    try:
        strategy = store.create_strategy(body)
    except Exception as error:
        _raise(error)
    return Envelope(data=strategy, meta=meta(request))


@playbook_router.get("/{strategy_id}")
def get_strategy(strategy_id: str, request: Request, store: CoachingDep) -> Envelope[Strategy]:
    try:
        strategy = store.get_strategy(strategy_id)
    except Exception as error:
        _raise(error)
    return Envelope(data=strategy, meta=meta(request))


@playbook_router.patch("/{strategy_id}")
def update_strategy(
    strategy_id: str, body: StrategyUpdateRequest, request: Request, store: CoachingDep
) -> Envelope[Strategy]:
    try:
        strategy = store.update_strategy(strategy_id, body)
    except Exception as error:
        _raise(error)
    return Envelope(data=strategy, meta=meta(request))


@playbook_router.post("/{strategy_id}/duplicate", status_code=201)
def duplicate_strategy(strategy_id: str, request: Request, store: CoachingDep) -> Envelope[Strategy]:
    try:
        strategy = store.duplicate_strategy(strategy_id)
    except Exception as error:
        _raise(error)
    return Envelope(data=strategy, meta=meta(request))


@playbook_router.post("/{strategy_id}/archive")
def archive_strategy(
    strategy_id: str,
    request: Request,
    store: CoachingDep,
    expected_revision: Annotated[int, Query(ge=1)],
    archived: bool = True,
) -> Envelope[Strategy]:
    try:
        strategy = store.archive_strategy(strategy_id, expected_revision, archived)
    except Exception as error:
        _raise(error)
    return Envelope(data=strategy, meta=meta(request))


@playbook_router.delete("/{strategy_id}")
def delete_strategy(strategy_id: str, request: Request, store: CoachingDep) -> Envelope[dict[str, bool]]:
    try:
        store.delete_strategy(strategy_id)
    except Exception as error:
        _raise(error)
    return Envelope(data={"deleted": True}, meta=meta(request))


@playbook_router.put("/{strategy_id}/workspaces/{workspace_id}")
def link_strategy_workspace(
    strategy_id: str,
    workspace_id: str,
    body: StrategyLinkWorkspaceRequest,
    request: Request,
    store: CoachingDep,
) -> Envelope[Strategy]:
    if body.workspace_id != workspace_id:
        raise AppError(422, ErrorCode.REQUEST_INVALID, "The path and body workspace IDs must match.")
    try:
        strategy = store.link_strategy_workspace(strategy_id, workspace_id, body.scenario_id)
    except Exception as error:
        _raise(error)
    return Envelope(data=strategy, meta=meta(request))


@playbook_router.delete("/{strategy_id}/workspace-links/{link_id}")
def unlink_strategy_workspace(
    strategy_id: str, link_id: str, request: Request, store: CoachingDep
) -> Envelope[Strategy]:
    try:
        strategy = store.unlink_strategy_workspace(strategy_id, link_id)
    except Exception as error:
        _raise(error)
    return Envelope(data=strategy, meta=meta(request))


@playbook_router.put("/{strategy_id}/findings/{finding_id}")
def link_strategy_finding(
    strategy_id: str,
    finding_id: str,
    body: StrategyLinkFindingRequest,
    request: Request,
    store: CoachingDep,
    preparations: PreparationDep,
) -> Envelope[Strategy]:
    if body.finding_id != finding_id:
        raise AppError(422, ErrorCode.REQUEST_INVALID, "The path and body finding IDs must match.")
    try:
        session = preparations.get(body.session_id)
        finding = next((item for item in session.findings if item.finding_id == finding_id), None)
        if finding is None:
            raise CoachingConflictError("finding_not_found")
        strategy = store.link_strategy_finding(strategy_id, finding, session.session_id)
    except Exception as error:
        _raise(error)
    return Envelope(data=strategy, meta=meta(request))


@playbook_router.delete("/{strategy_id}/findings/{finding_id}")
def unlink_strategy_finding(
    strategy_id: str, finding_id: str, request: Request, store: CoachingDep
) -> Envelope[Strategy]:
    try:
        strategy = store.unlink_strategy_finding(strategy_id, finding_id)
    except Exception as error:
        _raise(error)
    return Envelope(data=strategy, meta=meta(request))


@playbook_router.put("/{strategy_id}/drills/{drill_id}")
def link_strategy_drill(
    strategy_id: str,
    drill_id: str,
    body: StrategyLinkDrillRequest,
    request: Request,
    store: CoachingDep,
) -> Envelope[Strategy]:
    if body.drill_id != drill_id:
        raise AppError(422, ErrorCode.REQUEST_INVALID, "The path and body drill IDs must match.")
    try:
        drill = store.get_drill(drill_id)
        strategy = store.link_strategy_drill(strategy_id, drill)
    except Exception as error:
        _raise(error)
    return Envelope(data=strategy, meta=meta(request))


@playbook_router.delete("/{strategy_id}/drills/{drill_id}")
def unlink_strategy_drill(strategy_id: str, drill_id: str, request: Request, store: CoachingDep) -> Envelope[Strategy]:
    try:
        strategy = store.unlink_strategy_drill(strategy_id, drill_id)
    except Exception as error:
        _raise(error)
    return Envelope(data=strategy, meta=meta(request))


@playbook_router.put("/{strategy_id}/preparations/{session_id}")
def link_strategy_preparation(
    strategy_id: str,
    session_id: str,
    request: Request,
    store: CoachingDep,
    preparations: PreparationDep,
) -> Envelope[Strategy]:
    try:
        preparations.get(session_id)
        strategy = store.link_strategy_preparation(strategy_id, session_id)
    except Exception as error:
        _raise(error)
    return Envelope(data=strategy, meta=meta(request))


@playbook_router.delete("/{strategy_id}/preparations/{session_id}")
def unlink_strategy_preparation(
    strategy_id: str, session_id: str, request: Request, store: CoachingDep
) -> Envelope[Strategy]:
    try:
        strategy = store.unlink_strategy_preparation(strategy_id, session_id)
    except Exception as error:
        _raise(error)
    return Envelope(data=strategy, meta=meta(request))
