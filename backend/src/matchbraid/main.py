"""Application factory and process entry points (composition root)."""

from __future__ import annotations

import json
import sys
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

import uvicorn
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from matchbraid import __version__
from matchbraid.analytics import synthetic_lol_draft
from matchbraid.analytics.evidence import EvidenceStore
from matchbraid.analytics.grid_metadata_activation import (
    MetadataActivationError,
    load_metadata_activation,
)
from matchbraid.analytics.lol_draft import LolDraftAnalytics
from matchbraid.analytics.lol_usage import LolChampionUsageAnalytics
from matchbraid.analytics.metrics import (
    bind_implementations,
    lol_champion_pool_overlap,
    lol_draft_observed_counts,
    lol_metadata_observed_usage,
    lol_opponent_performance,
    lol_patch_intelligence,
    lol_player_champion_pool,
    lol_side_performance,
    lol_team_compositions,
    val_ability_casts,
    val_agent_composition,
    val_economy,
    val_first_eliminations,
    val_map_performance,
    val_operator_events,
    val_opponent_performance,
    val_round_outcomes,
    val_round_side_performance,
)
from matchbraid.analytics.store import AnalyticsStore
from matchbraid.analytics.synthetic_valorant import build_dataset as build_valorant_dataset
from matchbraid.analytics.valorant import ValorantAnalytics
from matchbraid.api.coaching_routes import drills_router, playbook_router
from matchbraid.api.draft_routes import router as draft_router
from matchbraid.api.envelopes import install_error_handlers
from matchbraid.api.middleware import LocalRequestGuardMiddleware, RequestContextMiddleware
from matchbraid.api.preparation_routes import router as preparation_router
from matchbraid.api.query_routes import router as query_router
from matchbraid.api.routes import router
from matchbraid.api.studio_routes import router as studio_router
from matchbraid.coaching.store import CoachingStore
from matchbraid.config import ConfigError, Settings
from matchbraid.db import create_app_engine, upgrade_to_head
from matchbraid.observability import configure_logging
from matchbraid.preparation.store import PreparationStore
from matchbraid.registries import Registry, activate_metadata_dataset, default_registry
from matchbraid.studio.service import StudioService
from matchbraid.workspaces.predefined import load_predefined_tools
from matchbraid.workspaces.store import WorkspaceStore


def create_app(settings: Settings | None = None, registry: Registry | None = None) -> FastAPI:
    active_settings = settings or Settings.from_env()
    active_mode = active_settings.data_mode
    active_registry = registry or default_registry()
    metadata_activation = None
    if active_mode == "grid_metadata":
        if active_settings.metadata_export is None or active_settings.metadata_attestation is None:
            raise ConfigError(
                "METADATA_ACTIVATION_REQUIRED",
                "Metadata mode requires the external normalized export and owner attestation.",
            )
        try:
            metadata_activation = load_metadata_activation(
                active_settings.metadata_export,
                active_settings.metadata_attestation,
                project_root=Path(__file__).resolve().parents[3],
            )
        except MetadataActivationError as error:
            raise ConfigError(
                "METADATA_ACTIVATION_INVALID",
                "The metadata activation export or owner attestation is invalid for this dataset.",
            ) from error
        active_registry = activate_metadata_dataset(
            active_registry,
            game="lol",
            dataset_id=metadata_activation.dataset.dataset_id,
            dataset_version=metadata_activation.dataset.dataset_version,
            coverage_status=metadata_activation.coverage_status,
        )
        analytics_store = AnalyticsStore()
        metadata_analytics = LolChampionUsageAnalytics(metadata_activation.dataset, store=analytics_store)
        metric_implementations = bind_implementations(
            active_registry,
            [
                lol_metadata_observed_usage(metadata_analytics),
                lol_side_performance(metadata_analytics),
            ],
            data_mode="grid_metadata",
        )
    else:
        # Synthetic mode only: the analytical store is in memory and loaded from independently
        # authored fixtures. Metadata activation never loads these fixtures.
        synthetic_dataset = synthetic_lol_draft.load()
        analytics_store = AnalyticsStore()
        lol_draft = LolDraftAnalytics(synthetic_dataset, store=analytics_store)
        lol_usage = LolChampionUsageAnalytics(synthetic_dataset, store=analytics_store)
        valorant = ValorantAnalytics(build_valorant_dataset(), store=analytics_store)
        metric_implementations = bind_implementations(
            active_registry,
            [
                lol_draft_observed_counts(lol_draft),
                lol_metadata_observed_usage(lol_usage),
                lol_player_champion_pool(lol_usage),
                lol_team_compositions(lol_usage),
                lol_opponent_performance(lol_usage),
                lol_side_performance(lol_usage),
                lol_patch_intelligence(lol_usage),
                lol_champion_pool_overlap(lol_usage),
                val_map_performance(valorant),
                val_agent_composition(valorant),
                val_round_side_performance(valorant),
                val_opponent_performance(valorant),
                val_round_outcomes(valorant),
                val_first_eliminations(valorant),
                val_economy(valorant),
                val_ability_casts(valorant),
                val_operator_events(valorant),
            ],
        )
    predefined_tools = load_predefined_tools(active_registry)

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        engine = create_app_engine(active_settings.app_db)
        upgrade_to_head(engine)
        app.state.engine = engine
        app.state.store = WorkspaceStore(engine, data_mode=active_mode)
        app.state.preparation_store = PreparationStore(engine, app.state.store, data_mode=active_mode)
        app.state.coaching_store = CoachingStore(engine, app.state.store, data_mode=active_mode)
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
    app.state.data_mode = active_mode
    app.state.metadata_activation = metadata_activation
    app.state.registry = active_registry
    app.state.predefined_tools = predefined_tools
    app.state.metric_implementations = metric_implementations
    app.state.evidence_store = EvidenceStore()
    app.state.studio_service = StudioService.from_settings(active_settings, active_registry)
    install_error_handlers(app)
    app.include_router(router)
    app.include_router(query_router)
    if active_mode == "synthetic":
        app.include_router(draft_router)
    app.include_router(studio_router)
    app.include_router(preparation_router)
    app.include_router(drills_router)
    app.include_router(playbook_router)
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
    settings = Settings.from_env(
        {
            "MATCHBRAID_APP_DB": "/nonexistent/openapi-only.sqlite",
            "MATCHBRAID_DATA_MODE": "synthetic",
            "MATCHBRAID_METADATA_EXPORT": "",
            "MATCHBRAID_METADATA_ATTESTATION": "",
        }
    )
    return create_app(settings).openapi()


def export_openapi() -> None:
    sys.stdout.write(json.dumps(openapi_document(), indent=2, sort_keys=True) + "\n")


def run() -> None:
    try:
        settings = Settings.from_env()
        app = create_app(settings)
    except ConfigError as error:
        sys.stderr.write(f"matchbraid: configuration rejected: {error}\n")
        raise SystemExit(2) from None
    configure_logging(settings.log_level)
    uvicorn.run(
        app,
        host=settings.api_host,
        port=settings.api_port,
        log_config=None,
        access_log=False,
        server_header=False,
    )
