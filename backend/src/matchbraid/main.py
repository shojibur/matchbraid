"""Application factory and process entry points (composition root)."""

from __future__ import annotations

import json
import sys
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Any

import uvicorn
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from matchbraid import __version__
from matchbraid.api.envelopes import install_error_handlers
from matchbraid.api.middleware import LocalRequestGuardMiddleware, RequestContextMiddleware
from matchbraid.api.routes import router
from matchbraid.config import ConfigError, Settings
from matchbraid.db import create_app_engine, upgrade_to_head
from matchbraid.observability import configure_logging
from matchbraid.registries import Registry, default_registry
from matchbraid.workspaces.predefined import load_predefined_tools
from matchbraid.workspaces.store import WorkspaceStore


def create_app(settings: Settings | None = None, registry: Registry | None = None) -> FastAPI:
    active_settings = settings or Settings.from_env()
    active_registry = registry or default_registry()
    predefined_tools = load_predefined_tools(active_registry)

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        engine = create_app_engine(active_settings.app_db)
        upgrade_to_head(engine)
        app.state.engine = engine
        app.state.store = WorkspaceStore(engine)
        try:
            yield
        finally:
            engine.dispose()

    app = FastAPI(
        title="MatchBraid API",
        version=__version__,
        openapi_url="/api/v1/openapi.json",
        docs_url="/api/docs",
        redoc_url=None,
        lifespan=lifespan,
        separate_input_output_schemas=False,
    )
    app.state.settings = active_settings
    app.state.registry = active_registry
    app.state.predefined_tools = predefined_tools
    install_error_handlers(app)
    app.include_router(router)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=list(active_settings.cors_origins),
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
        allow_headers=["Content-Type", "X-Request-ID"],
        expose_headers=["X-Request-ID"],
    )
    app.add_middleware(LocalRequestGuardMiddleware, allowed_origins=active_settings.cors_origins)
    app.add_middleware(RequestContextMiddleware, max_request_bytes=active_settings.max_request_bytes)
    return app


def openapi_document() -> dict[str, Any]:
    """OpenAPI contract without touching any database."""
    settings = Settings.from_env({"MATCHBRAID_APP_DB": "/nonexistent/openapi-only.sqlite"})
    return create_app(settings).openapi()


def export_openapi() -> None:
    sys.stdout.write(json.dumps(openapi_document(), indent=2, sort_keys=True) + "\n")


def run() -> None:
    try:
        settings = Settings.from_env()
    except ConfigError as error:
        sys.stderr.write(f"matchbraid: configuration rejected: {error}\n")
        raise SystemExit(2) from None
    configure_logging(settings.log_level)
    uvicorn.run(
        create_app(settings),
        host=settings.api_host,
        port=settings.api_port,
        log_config=None,
        access_log=False,
        server_header=False,
    )
