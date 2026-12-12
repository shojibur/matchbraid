"""Braid Studio HTTP API: status, manifest, and validated candidate generation."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, Query, Request

from matchbraid.api.envelopes import ERROR_RESPONSES, AppError, Envelope, ErrorCode, meta
from matchbraid.studio.contracts import (
    StudioGenerationRequest,
    StudioGenerationResult,
    StudioStatus,
)
from matchbraid.studio.providers import (
    StudioDisabledError,
    StudioError,
    StudioGameMismatchError,
    StudioIntentTooLargeError,
    StudioMalformedOutputError,
    StudioProviderAuthError,
    StudioProviderUnavailableError,
    StudioQuotaExceededError,
    StudioSessionLimitError,
    StudioTimeoutError,
)
from matchbraid.studio.service import StudioService
from matchbraid.workspaces.validation import validate_workspace

router = APIRouter(prefix="/api/v1/studio", tags=["studio"], responses=ERROR_RESPONSES)


def get_studio_service(request: Request) -> StudioService:
    service: StudioService = request.app.state.studio_service
    return service


StudioServiceDep = Annotated[StudioService, Depends(get_studio_service)]


@router.get("/status")
def status(
    request: Request,
    service: StudioServiceDep,
    session_id: Annotated[str | None, Query(pattern=r"^[a-f0-9]{32}$")] = None,
) -> Envelope[StudioStatus]:
    return Envelope(data=service.status(session_id), meta=meta(request))


@router.get("/manifest")
def manifest(request: Request, service: StudioServiceDep) -> Envelope[dict[str, object]]:
    return Envelope(data=service.manifest, meta=meta(request))


@router.post("/generate")
def generate(
    body: StudioGenerationRequest,
    request: Request,
    service: StudioServiceDep,
) -> Envelope[StudioGenerationResult]:
    if body.base_spec is not None:
        base_validation, _ = validate_workspace(
            body.base_spec.model_dump(mode="json"),
            request.app.state.registry,
            data_mode=request.app.state.data_mode,
        )
        if base_validation.status == "invalid" or body.base_spec.workspace.game != body.game:
            raise AppError(
                422,
                ErrorCode.STUDIO_BASE_INVALID,
                "The base workspace is invalid or belongs to a different game.",
                field_path="base_spec",
            )
    try:
        result = service.generate(
            intent=body.intent,
            game=body.game,
            session_id=body.session_id,
            base_spec=body.base_spec,
        )
    except StudioDisabledError as error:
        raise AppError(503, ErrorCode.STUDIO_DISABLED, error.message, retryable=False) from error
    except StudioTimeoutError as error:
        raise AppError(503, ErrorCode.STUDIO_PROVIDER_TIMEOUT, error.message, retryable=True) from error
    except StudioQuotaExceededError as error:
        raise AppError(503, ErrorCode.STUDIO_QUOTA_EXCEEDED, error.message, retryable=True) from error
    except StudioProviderAuthError as error:
        raise AppError(503, ErrorCode.STUDIO_PROVIDER_AUTH_FAILED, error.message) from error
    except StudioProviderUnavailableError as error:
        raise AppError(503, ErrorCode.STUDIO_PROVIDER_UNAVAILABLE, error.message, retryable=True) from error
    except StudioMalformedOutputError as error:
        raise AppError(422, ErrorCode.STUDIO_OUTPUT_INVALID, error.message) from error
    except StudioIntentTooLargeError as error:
        raise AppError(413, ErrorCode.STUDIO_INTENT_TOO_LARGE, error.message) from error
    except StudioSessionLimitError as error:
        raise AppError(429, ErrorCode.STUDIO_SESSION_LIMIT_EXCEEDED, error.message, retryable=True) from error
    except StudioGameMismatchError as error:
        raise AppError(422, ErrorCode.STUDIO_GAME_MISMATCH, error.message) from error
    except StudioError as error:
        raise AppError(503, ErrorCode.STUDIO_PROVIDER_ERROR, error.message, retryable=error.retryable) from error
    return Envelope(data=result, meta=meta(request))
