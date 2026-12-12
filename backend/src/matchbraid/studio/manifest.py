"""Compact, public capability manifest for Studio prompts.

The manifest is derived only from the static registry and the synthetic rules profile. It never
contains workspace records, query results, source identifiers, or restricted data.
"""

from __future__ import annotations

import hashlib
import json
from typing import Any

from pydantic import BaseModel

from matchbraid.draft_rules.catalog import CATALOG_VERSION
from matchbraid.draft_rules.lol_fearless import (
    PICK_COUNT_PER_TEAM,
    RULES_SOURCE_TITLE,
    RULES_SOURCE_URL,
    STANDARD_BANS_PER_TEAM,
    SUPPORTED_BEST_OF,
    SUPPORTED_RULES_PROFILE_ID,
)
from matchbraid.registries import Capability, Component, DataMode, Metric, Registry


def _parameter_schema(model: type[BaseModel]) -> dict[str, Any]:
    schema = model.model_json_schema()
    schema.pop("title", None)
    return dict(schema)


def build_manifest(registry: Registry, data_mode: DataMode = "synthetic") -> dict[str, Any]:
    def available(value: Capability | Component | Metric) -> str:
        return value.availability.metadata if data_mode == "grid_metadata" else value.availability.synthetic

    metrics = [
        {
            "metric_id": metric.metric_id,
            "version": metric.version,
            "game": metric.game,
            "name": metric.name,
            "description": metric.description,
            "required_capabilities": list(metric.required_capabilities),
            "filter_kinds": list(metric.filter_kinds),
            "component_ids": list(metric.component_ids),
            "availability": available(metric),
        }
        for metric in sorted(registry.metrics.values(), key=lambda item: item.metric_id)
    ]
    components = [
        {
            "component_id": component.component_id,
            "version": component.version,
            "name": component.name,
            "games": list(component.games),
            "metric_mode": component.metric_mode,
            "filter_kinds": list(component.filter_kinds),
            "evidence_classifications": list(component.evidence_classifications),
            "availability": available(component),
            "parameters": _parameter_schema(component.parameters_model),
        }
        for component in sorted(registry.components.values(), key=lambda item: item.component_id)
    ]
    unavailable_capabilities = [
        {
            "capability_id": capability.capability_id,
            "game": capability.game,
            "name": capability.name,
            "availability": available(capability),
        }
        for capability in sorted(registry.capabilities.values(), key=lambda item: item.capability_id)
        if available(capability) != "available"
    ]
    filters = [
        {
            "kind": kind.kind,
            "games": list(kind.games),
            "allowed_defaults": list(kind.allowed_defaults) if kind.allowed_defaults else None,
        }
        for kind in sorted(registry.filter_kinds.values(), key=lambda item: item.kind)
    ]
    return {
        "data_mode": data_mode,
        "synthetic_only": data_mode == "synthetic",
        "real_grid_enabled": False,
        "games": [
            {"game_id": game.game_id, "name": game.name, "priority": game.priority}
            for game in sorted(registry.games.values(), key=lambda item: item.game_id)
        ],
        "metrics": metrics,
        "components": components,
        "filters": filters,
        "unavailable_capabilities": unavailable_capabilities,
        "rules_profiles": [
            {
                "profile_id": SUPPORTED_RULES_PROFILE_ID,
                "name": RULES_SOURCE_TITLE,
                "source_url": RULES_SOURCE_URL,
                "applicability": "2025 First Stand only; not universal or 2026 rules",
                "best_of": list(SUPPORTED_BEST_OF),
                "picks_per_team": PICK_COUNT_PER_TEAM,
                "standard_bans_per_team": STANDARD_BANS_PER_TEAM,
                "catalog_version": CATALOG_VERSION,
            }
        ]
        if data_mode == "synthetic"
        else [],
        "limits": {
            "max_workspace_bytes": 65536,
            "max_components": 24,
            "max_filters": 16,
        },
    }


def manifest_version(manifest: dict[str, Any]) -> str:
    content = json.dumps(manifest, sort_keys=True, separators=(",", ":"))
    return "sha256:" + hashlib.sha256(content.encode("utf-8")).hexdigest()


def manifest_json(manifest: dict[str, Any]) -> str:
    return json.dumps(manifest, sort_keys=True, separators=(",", ":"))
