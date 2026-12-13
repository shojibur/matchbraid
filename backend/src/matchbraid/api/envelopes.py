"""Typed success/error envelopes and safe error handling."""

from __future__ import annotations

import logging
from enum import StrEnum

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from starlette.exceptions import HTTPException as StarletteHTTPException

from matchbraid.workspaces.validation import ValidationIssue

logger = logging.getLogger("matchbraid.api")


class Meta(BaseModel):
    request_id: str


class Envelope[T](BaseModel):
    data: T
    meta: Meta


class ErrorCode(StrEnum):
    REQUEST_INVALID = "REQUEST_INVALID"
    REQUEST_TOO_LARGE = "REQUEST_TOO_LARGE"
    HOST_NOT_ALLOWED = "HOST_NOT_ALLOWED"
    ORIGIN_NOT_ALLOWED = "ORIGIN_NOT_ALLOWED"
    NOT_FOUND = "NOT_FOUND"
    METHOD_NOT_ALLOWED = "METHOD_NOT_ALLOWED"
    WORKSPACE_NOT_FOUND = "WORKSPACE_NOT_FOUND"
    WORKSPACE_SPEC_INVALID = "WORKSPACE_SPEC_INVALID"
    REVISION_CONFLICT = "REVISION_CONFLICT"
    CURSOR_INVALID = "CURSOR_INVALID"
    PREDEFINED_TOOL_NOT_FOUND = "PREDEFINED_TOOL_NOT_FOUND"
    WORKSPACE_STALE = "WORKSPACE_STALE"
    MATCH_PREPARATION_NOT_FOUND = "MATCH_PREPARATION_NOT_FOUND"
    DRILL_NOT_FOUND = "DRILL_NOT_FOUND"
    STRATEGY_NOT_FOUND = "STRATEGY_NOT_FOUND"
    COACHING_CONFLICT = "COACHING_CONFLICT"
    SAVED_FINDING_NOT_FOUND = "SAVED_FINDING_NOT_FOUND"
    PREPARATION_CONFLICT = "PREPARATION_CONFLICT"
    COMPONENT_NOT_FOUND = "COMPONENT_NOT_FOUND"
    COMPONENT_NOT_EXECUTABLE = "COMPONENT_NOT_EXECUTABLE"
    METRIC_NOT_IMPLEMENTED = "METRIC_NOT_IMPLEMENTED"
    FILTER_INVALID = "FILTER_INVALID"
    EVIDENCE_POLICY_UNSATISFIED = "EVIDENCE_POLICY_UNSATISFIED"
    EVIDENCE_NOT_FOUND = "EVIDENCE_NOT_FOUND"
    SERVICE_NOT_READY = "SERVICE_NOT_READY"
    STUDIO_DISABLED = "STUDIO_DISABLED"
    STUDIO_PROVIDER_TIMEOUT = "STUDIO_PROVIDER_TIMEOUT"
    STUDIO_QUOTA_EXCEEDED = "STUDIO_QUOTA_EXCEEDED"
    STUDIO_PROVIDER_AUTH_FAILED = "STUDIO_PROVIDER_AUTH_FAILED"
    STUDIO_PROVIDER_UNAVAILABLE = "STUDIO_PROVIDER_UNAVAILABLE"
    STUDIO_PROVIDER_ERROR = "STUDIO_PROVIDER_ERROR"
    STUDIO_OUTPUT_INVALID = "STUDIO_OUTPUT_INVALID"
    STUDIO_BASE_INVALID = "STUDIO_BASE_INVALID"
    STUDIO_INTENT_TOO_LARGE = "STUDIO_INTENT_TOO_LARGE"
    STUDIO_SESSION_LIMIT_EXCEEDED = "STUDIO_SESSION_LIMIT_EXCEEDED"
    STUDIO_GAME_MISMATCH = "STUDIO_GAME_MISMATCH"
    INTERNAL_ERROR = "INTERNAL_ERROR"


class ErrorBody(BaseModel):
    code: ErrorCode
    message: str
    retryable: bool
    field_path: str | None
    issues: list[ValidationIssue]


class ErrorEnvelope(BaseModel):
    error: ErrorBody
    meta: Meta


class AppError(Exception):
    def __init__(
        self,
        status_code: int,
        code: ErrorCode,
        message: str,
        *,
        retryable: bool = False,
        field_path: str | None = None,
        issues: list[ValidationIssue] | None = None,
    ) -> None:
        super().__init__(code.value)
        self.status_code = status_code
        self.code = code
        self.message = message
        self.retryable = retryable
        self.field_path = field_path
        self.issues = issues or []


def request_id_of(request: Request) -> str:
    return str(request.scope.get("state", {}).get("request_id", "unavailable"))


def meta(request: Request) -> Meta:
    return Meta(request_id=request_id_of(request))


def error_response(
    request: Request,
    status_code: int,
    code: ErrorCode,
    message: str,
    *,
    retryable: bool = False,
    field_path: str | None = None,
    issues: list[ValidationIssue] | None = None,
) -> JSONResponse:
    body = ErrorEnvelope(
        error=ErrorBody(code=code, message=message, retryable=retryable, field_path=field_path, issues=issues or []),
        meta=meta(request),
    )
    return JSONResponse(
        status_code=status_code,
        content=body.model_dump(mode="json"),
        headers={"X-Request-ID": request_id_of(request)},
    )


ERROR_RESPONSES: dict[int | str, dict[str, object]] = {
    status: {"model": ErrorEnvelope} for status in (400, 403, 404, 409, 413, 422, 429, 500, 502, 503, 504)
}


def install_error_handlers(app: FastAPI) -> None:
    @app.exception_handler(AppError)
    async def _app_error(request: Request, error: AppError) -> JSONResponse:
        return error_response(
            request,
            error.status_code,
            error.code,
            error.message,
            retryable=error.retryable,
            field_path=error.field_path,
            issues=error.issues,
        )

    @app.exception_handler(RequestValidationError)
    async def _request_invalid(request: Request, error: RequestValidationError) -> JSONResponse:
        first = error.errors()[0] if error.errors() else {}
        location = ".".join(str(part) for part in first.get("loc", ()))
        return error_response(
            request,
            422,
            ErrorCode.REQUEST_INVALID,
            "The request parameters are invalid.",
            field_path=location or None,
        )

    @app.exception_handler(StarletteHTTPException)
    async def _http_error(request: Request, error: StarletteHTTPException) -> JSONResponse:
        if error.status_code == 404:
            return error_response(request, 404, ErrorCode.NOT_FOUND, "The requested resource does not exist.")
        if error.status_code == 405:
            return error_response(request, 405, ErrorCode.METHOD_NOT_ALLOWED, "This method is not allowed here.")
        return error_response(request, error.status_code, ErrorCode.REQUEST_INVALID, "The request was rejected.")

    @app.exception_handler(Exception)
    async def _unexpected(request: Request, error: Exception) -> JSONResponse:
        # Log the exception type only: messages may contain request content.
        logger.error(
            "unhandled_exception",
            extra={"request_id": request_id_of(request), "exception_type": type(error).__name__},
        )
        return error_response(
            request,
            500,
            ErrorCode.INTERNAL_ERROR,
            "An internal error occurred. Quote the request ID when reporting it.",
        )
