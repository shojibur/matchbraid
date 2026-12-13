"""Match preparation, workspace links, saved evidence, and Coach Brief API."""

from __future__ import annotations

from typing import Annotated, NoReturn

from fastapi import APIRouter, Depends, Query, Request

from matchbraid.api.envelopes import ERROR_RESPONSES, AppError, Envelope, ErrorCode, meta
from matchbraid.preparation.models import (
    BriefUpdateRequest,
    DrillLink,
    FindingNoteRequest,
    PreparationCreateRequest,
    PreparationListResponse,
    PreparationSession,
    PreparationSummary,
    PreparationUpdateRequest,
    SaveFindingRequest,
    StrategyLink,
    WorkspaceLinkRequest,
)
from matchbraid.preparation.store import (
    EvidenceSnapshotUnavailableError,
    PreparationConflictError,
    PreparationNotFoundError,
    PreparationRevisionConflictError,
    PreparationStore,
)

router = APIRouter(
    prefix="/api/v1/match-preparations",
    tags=["match-preparation"],
    responses=ERROR_RESPONSES,
)


def get_preparation_store(request: Request) -> PreparationStore:
    store: PreparationStore = request.app.state.preparation_store
    return store


PreparationDep = Annotated[PreparationStore, Depends(get_preparation_store)]


def _coaching_links(session_id: str, request: Request) -> dict[str, object]:
    coaching = request.app.state.coaching_store
    return {
        "drill_links": [DrillLink.model_validate(item) for item in coaching.drill_links_for_session(session_id)],
        "strategy_links": [
            StrategyLink.model_validate(item) for item in coaching.strategy_links_for_session(session_id)
        ],
    }


def _with_coaching(session: PreparationSession, request: Request) -> PreparationSession:
    return session.model_copy(update=_coaching_links(session.session_id, request))


def _with_coaching_summary(session: PreparationSummary, request: Request) -> PreparationSummary:
    return session.model_copy(update=_coaching_links(session.session_id, request))


def _raise(error: Exception) -> NoReturn:
    if isinstance(error, PreparationNotFoundError):
        raise AppError(
            404,
            ErrorCode.MATCH_PREPARATION_NOT_FOUND,
            "The match preparation session was not found.",
        ) from error
    if isinstance(error, PreparationRevisionConflictError):
        raise AppError(
            409,
            ErrorCode.REVISION_CONFLICT,
            "The preparation session changed since it was opened. Reload and retry.",
            field_path="expected_revision",
        ) from error
    if isinstance(error, EvidenceSnapshotUnavailableError):
        raise AppError(
            404,
            ErrorCode.EVIDENCE_NOT_FOUND,
            "The evidence is no longer available. Re-run the query before saving.",
        ) from error
    if isinstance(error, PreparationConflictError):
        if error.code == "finding_not_found":
            raise AppError(
                404,
                ErrorCode.SAVED_FINDING_NOT_FOUND,
                "The saved finding was not found.",
            ) from error
        if error.code == "workspace_not_found":
            raise AppError(
                404,
                ErrorCode.WORKSPACE_NOT_FOUND,
                "The workspace was not found.",
            ) from error
        raise AppError(
            409,
            ErrorCode.PREPARATION_CONFLICT,
            f"Preparation conflict: {error.code.replace('_', ' ')}.",
        ) from error
    raise error


@router.get("")
def list_sessions(
    request: Request,
    store: PreparationDep,
    game: Annotated[str | None, Query(pattern=r"^(lol|valorant)$")] = None,
) -> Envelope[PreparationListResponse]:
    return Envelope(
        data=PreparationListResponse(
            items=[_with_coaching_summary(session, request) for session in store.list(game=game)]
        ),
        meta=meta(request),
    )


@router.post("", status_code=201)
def create_session(
    body: PreparationCreateRequest, request: Request, store: PreparationDep
) -> Envelope[PreparationSession]:
    try:
        session = store.create(body)
    except Exception as error:
        _raise(error)
    return Envelope(data=_with_coaching(session, request), meta=meta(request))


@router.get("/{session_id}")
def get_session(session_id: str, request: Request, store: PreparationDep) -> Envelope[PreparationSession]:
    try:
        session = store.get(session_id)
    except Exception as error:
        _raise(error)
    return Envelope(data=_with_coaching(session, request), meta=meta(request))


@router.get("/{session_id}/brief")
def get_brief(session_id: str, request: Request, store: PreparationDep) -> Envelope[PreparationSession]:
    try:
        session = store.get(session_id)
    except Exception as error:
        _raise(error)
    return Envelope(data=_with_coaching(session, request), meta=meta(request))


@router.patch("/{session_id}")
def update_session(
    session_id: str,
    body: PreparationUpdateRequest,
    request: Request,
    store: PreparationDep,
) -> Envelope[PreparationSession]:
    try:
        session = store.update(session_id, body)
    except Exception as error:
        _raise(error)
    return Envelope(data=_with_coaching(session, request), meta=meta(request))


@router.delete("/{session_id}")
def delete_session(session_id: str, request: Request, store: PreparationDep) -> Envelope[dict[str, bool]]:
    try:
        store.delete(session_id)
    except Exception as error:
        _raise(error)
    return Envelope(data={"deleted": True}, meta=meta(request))


@router.put("/{session_id}/workspaces/{workspace_id}")
def link_workspace(
    session_id: str,
    workspace_id: str,
    body: WorkspaceLinkRequest,
    request: Request,
    store: PreparationDep,
) -> Envelope[PreparationSession]:
    if body.workspace_id != workspace_id:
        raise AppError(
            422,
            ErrorCode.REQUEST_INVALID,
            "The path and body workspace IDs must match.",
            field_path="workspace_id",
        )
    try:
        session = store.add_workspace_link(
            session_id=session_id,
            expected_revision=body.expected_revision,
            workspace_store=request.app.state.store,
            workspace_id=workspace_id,
            role=body.role,
            scenario_id=body.scenario_id,
        )
    except Exception as error:
        _raise(error)
    return Envelope(data=_with_coaching(session, request), meta=meta(request))


@router.delete("/{session_id}/links/{link_id}")
def unlink_workspace(
    session_id: str,
    link_id: str,
    request: Request,
    store: PreparationDep,
    expected_revision: Annotated[int, Query(ge=1)],
) -> Envelope[PreparationSession]:
    try:
        session = store.remove_workspace_link(
            session_id=session_id, link_id=link_id, expected_revision=expected_revision
        )
    except Exception as error:
        _raise(error)
    return Envelope(data=_with_coaching(session, request), meta=meta(request))


@router.put("/{session_id}/brief")
def update_brief(
    session_id: str,
    body: BriefUpdateRequest,
    request: Request,
    store: PreparationDep,
) -> Envelope[PreparationSession]:
    try:
        session = store.update_brief(session_id, body.expected_revision, body.brief)
    except Exception as error:
        _raise(error)
    return Envelope(data=_with_coaching(session, request), meta=meta(request))


@router.post("/{session_id}/findings")
def save_finding(
    session_id: str,
    body: SaveFindingRequest,
    request: Request,
    store: PreparationDep,
) -> Envelope[PreparationSession]:
    try:
        session = store.save_finding(
            session_id=session_id,
            expected_revision=body.expected_revision,
            evidence_ref=body.evidence_ref,
            workspace_id=body.workspace_id,
            instance_id=body.instance_id,
            note=body.note,
            evidence_store=request.app.state.evidence_store,
        )
    except Exception as error:
        _raise(error)
    return Envelope(data=_with_coaching(session, request), meta=meta(request))


@router.patch("/{session_id}/findings/{finding_id}")
def update_finding(
    session_id: str,
    finding_id: str,
    body: FindingNoteRequest,
    request: Request,
    store: PreparationDep,
) -> Envelope[PreparationSession]:
    try:
        session = store.update_finding_note(
            session_id=session_id,
            finding_id=finding_id,
            expected_revision=body.expected_revision,
            note=body.note,
        )
    except Exception as error:
        _raise(error)
    return Envelope(data=_with_coaching(session, request), meta=meta(request))


@router.delete("/{session_id}/findings/{finding_id}")
def delete_finding(
    session_id: str,
    finding_id: str,
    request: Request,
    store: PreparationDep,
    expected_revision: Annotated[int, Query(ge=1)],
) -> Envelope[PreparationSession]:
    try:
        session = store.delete_finding(
            session_id=session_id,
            finding_id=finding_id,
            expected_revision=expected_revision,
        )
    except Exception as error:
        _raise(error)
    return Envelope(data=_with_coaching(session, request), meta=meta(request))


def _request() -> Request:
    raise RuntimeError("request injection is supplied by the route signature")
