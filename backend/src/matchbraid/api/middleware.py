"""ASGI middleware: request identifiers, structured access logs, and request-size limits."""

from __future__ import annotations

import json
import logging
import re
import time
import uuid
from collections.abc import Sequence

from starlette.types import ASGIApp, Message, Receive, Scope, Send

logger = logging.getLogger("matchbraid.http")
_SAFE_REQUEST_ID = re.compile(r"^[A-Za-z0-9-]{8,64}$")
_LOOPBACK_AUTHORITY = re.compile(r"^(?:(localhost|127\.0\.0\.1)(?::([0-9]{1,5}))?|\[::1\](?::([0-9]{1,5}))?)$", re.I)
_LOOPBACK_ORIGIN = re.compile(r"^http://(localhost|127\.0\.0\.1|\[::1\])(?::([0-9]{1,5}))?/?$", re.I)
_UNSAFE_METHODS = frozenset({"POST", "PUT", "PATCH", "DELETE"})


class RequestContextMiddleware:
    """Assigns a request ID, enforces the body-size limit, and logs one safe line per request.

    Logged fields are method, matched route template, status, and duration. Query strings,
    bodies, and headers are never logged.
    """

    def __init__(self, app: ASGIApp, max_request_bytes: int) -> None:
        self.app = app
        self.max_request_bytes = max_request_bytes

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        supplied = dict(scope.get("headers", [])).get(b"x-request-id", b"").decode("latin-1")
        request_id = supplied if _SAFE_REQUEST_ID.fullmatch(supplied) else uuid.uuid4().hex
        scope.setdefault("state", {})["request_id"] = request_id
        started = time.perf_counter()
        status_code = 500

        async def send_with_id(message: Message) -> None:
            nonlocal status_code
            if message["type"] == "http.response.start":
                status_code = message["status"]
                headers = [(k, v) for k, v in message.get("headers", []) if k.lower() != b"x-request-id"]
                headers.append((b"x-request-id", request_id.encode("latin-1")))
                message["headers"] = headers
            await send(message)

        try:
            declared = dict(scope.get("headers", [])).get(b"content-length")
            if declared is not None and (not declared.isdigit() or int(declared) > self.max_request_bytes):
                status_code = 413
                await _error_response(
                    send_with_id,
                    request_id,
                    413,
                    "REQUEST_TOO_LARGE",
                    "The request body exceeds the configured size limit.",
                )
                return

            received = 0

            async def limited_receive() -> Message:
                nonlocal received
                message = await receive()
                if message["type"] == "http.request":
                    received += len(message.get("body", b""))
                    if received > self.max_request_bytes:
                        raise _BodyTooLargeError
                return message

            try:
                await self.app(scope, limited_receive, send_with_id)
            except _BodyTooLargeError:
                status_code = 413
                await _error_response(
                    send_with_id,
                    request_id,
                    413,
                    "REQUEST_TOO_LARGE",
                    "The request body exceeds the configured size limit.",
                )
        finally:
            route = scope.get("route")
            logger.info(
                "http_request",
                extra={
                    "request_id": request_id,
                    "method": scope.get("method"),
                    "route": getattr(route, "path", "unmatched"),
                    "status": status_code,
                    "duration_ms": round((time.perf_counter() - started) * 1000, 2),
                },
            )


class LocalRequestGuardMiddleware:
    """Reject non-loopback hosts and unauthorized browser-originated state changes."""

    def __init__(self, app: ASGIApp, allowed_origins: Sequence[str]) -> None:
        self.app = app
        self.allowed_origins = frozenset(
            origin_key for origin in allowed_origins if (origin_key := _origin_key(origin)) is not None
        )

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        headers = scope.get("headers", [])
        host_values = [value for key, value in headers if key.lower() == b"host"]
        try:
            host = host_values[0].decode("ascii") if len(host_values) == 1 else ""
        except UnicodeDecodeError:
            host = ""
        host_key = _loopback_authority(host)
        request_id = str(scope.get("state", {}).get("request_id", "unavailable"))
        if host_key is None:
            await _error_response(
                send,
                request_id,
                400,
                "HOST_NOT_ALLOWED",
                "The Host header must identify a loopback address.",
            )
            return

        method = str(scope.get("method", "GET")).upper()
        if method in _UNSAFE_METHODS:
            origin_values = [value for key, value in headers if key.lower() == b"origin"]
            try:
                origin = origin_values[0].decode("ascii") if len(origin_values) == 1 else ""
            except UnicodeDecodeError:
                origin = ""
            origin_key = _origin_key(origin)
            allowed = origin_key is not None and (origin_key == host_key or origin_key in self.allowed_origins)
            if origin_values and not allowed:
                await _error_response(
                    send,
                    request_id,
                    403,
                    "ORIGIN_NOT_ALLOWED",
                    "The request origin is not allowed to change local application state.",
                )
                return
            if not origin_values and any(
                key.lower() == b"sec-fetch-site" and value.lower() == b"cross-site" for key, value in headers
            ):
                await _error_response(
                    send,
                    request_id,
                    403,
                    "ORIGIN_NOT_ALLOWED",
                    "Cross-site requests cannot change local application state.",
                )
                return

        await self.app(scope, receive, send)


def _loopback_authority(value: str) -> tuple[str, int] | None:
    match = _LOOPBACK_AUTHORITY.fullmatch(value)
    if match is None:
        return None
    host = match.group(1).lower() if match.group(1) else "::1"
    port_text = match.group(2) or match.group(3)
    port = _valid_port(port_text)
    return (host, port) if port is not None else None


def _origin_key(value: str) -> tuple[str, int] | None:
    match = _LOOPBACK_ORIGIN.fullmatch(value)
    if match is None:
        return None
    raw_host = match.group(1).lower()
    host = "::1" if raw_host == "[::1]" else raw_host
    port = _valid_port(match.group(2))
    return (host, port) if port is not None else None


def _valid_port(value: str | None) -> int | None:
    if value is None:
        return 80
    port = int(value)
    return port if 1 <= port <= 65535 else None


class _BodyTooLargeError(Exception):
    pass


async def _error_response(send: Send, request_id: str, status: int, code: str, message: str) -> None:
    body = json.dumps(
        {
            "error": {
                "code": code,
                "message": message,
                "retryable": False,
                "field_path": None,
                "issues": [],
            },
            "meta": {"request_id": request_id},
        }
    ).encode("utf-8")
    await send(
        {
            "type": "http.response.start",
            "status": status,
            "headers": [(b"content-type", b"application/json"), (b"content-length", str(len(body)).encode())],
        }
    )
    await send({"type": "http.response.body", "body": body})
