"""Side-effect-free WorkspaceSpec validation against the shared registries.

Order: structure (size, depth, schema version, strict models) -> forbidden executable content ->
registry references and cross-references -> availability in the active data mode. Validation never
executes analytical queries. Issues carry stable codes and field paths, never echoed input values.
"""

from __future__ import annotations

import re
from collections import Counter
from enum import StrEnum
from typing import Any, Literal

from pydantic import BaseModel, ValidationError

from matchbraid.draft_rules.catalog import CATALOG_VERSION
from matchbraid.draft_rules.lol_fearless import SUPPORTED_RULES_PROFILE_ID
from matchbraid.registries import Capability, Component, DataMode, Metric, Registry
from matchbraid.workspaces.spec import (
    MAX_JSON_DEPTH,
    SCHEMA_VERSION,
    WorkspaceSpec,
    json_depth,
    spec_digest,
)

MAX_ISSUES = 50
MAX_LAYOUT_ROWS = 200


class IssueCode(StrEnum):
    SPEC_NOT_OBJECT = "SPEC_NOT_OBJECT"
    SPEC_TOO_DEEP = "SPEC_TOO_DEEP"
    SCHEMA_VERSION_UNSUPPORTED = "SCHEMA_VERSION_UNSUPPORTED"
    UNKNOWN_FIELD = "UNKNOWN_FIELD"
    FIELD_REQUIRED = "FIELD_REQUIRED"
    INVALID_TYPE = "INVALID_TYPE"
    VALUE_NOT_ALLOWED = "VALUE_NOT_ALLOWED"
    INVALID_IDENTIFIER = "INVALID_IDENTIFIER"
    SIZE_LIMIT_EXCEEDED = "SIZE_LIMIT_EXCEEDED"
    INVALID_VALUE = "INVALID_VALUE"
    EXECUTABLE_CONTENT_REJECTED = "EXECUTABLE_CONTENT_REJECTED"
    DUPLICATE_IDENTIFIER = "DUPLICATE_IDENTIFIER"
    ORIGIN_INVALID = "ORIGIN_INVALID"
    LAYOUT_OUT_OF_BOUNDS = "LAYOUT_OUT_OF_BOUNDS"
    LAYOUT_OVERLAP = "LAYOUT_OVERLAP"
    COMPONENT_UNKNOWN = "COMPONENT_UNKNOWN"
    COMPONENT_VERSION_UNSUPPORTED = "COMPONENT_VERSION_UNSUPPORTED"
    COMPONENT_GAME_MISMATCH = "COMPONENT_GAME_MISMATCH"
    METRIC_UNKNOWN = "METRIC_UNKNOWN"
    METRIC_GAME_MISMATCH = "METRIC_GAME_MISMATCH"
    METRIC_REQUIRED = "METRIC_REQUIRED"
    METRIC_NOT_ALLOWED = "METRIC_NOT_ALLOWED"
    METRIC_COMPONENT_INCOMPATIBLE = "METRIC_COMPONENT_INCOMPATIBLE"
    METRIC_NOT_DECLARED = "METRIC_NOT_DECLARED"
    METRIC_CAPABILITY_MISSING = "METRIC_CAPABILITY_MISSING"
    CAPABILITY_UNKNOWN = "CAPABILITY_UNKNOWN"
    CAPABILITY_GAME_MISMATCH = "CAPABILITY_GAME_MISMATCH"
    CAPABILITY_NOT_DECLARED = "CAPABILITY_NOT_DECLARED"
    EVIDENCE_CLASSIFICATION_NOT_ALLOWED = "EVIDENCE_CLASSIFICATION_NOT_ALLOWED"
    EVIDENCE_REFERENCE_UNKNOWN = "EVIDENCE_REFERENCE_UNKNOWN"
    FILTER_KIND_UNKNOWN = "FILTER_KIND_UNKNOWN"
    FILTER_GAME_MISMATCH = "FILTER_GAME_MISMATCH"
    FILTER_DEFAULT_INVALID = "FILTER_DEFAULT_INVALID"
    FILTER_SCOPE_UNKNOWN = "FILTER_SCOPE_UNKNOWN"
    FILTER_NOT_SUPPORTED = "FILTER_NOT_SUPPORTED"
    INTERACTION_UNSUPPORTED = "INTERACTION_UNSUPPORTED"
    INTERACTION_FILTER_UNKNOWN = "INTERACTION_FILTER_UNKNOWN"
    INTERACTION_TARGET_UNKNOWN = "INTERACTION_TARGET_UNKNOWN"
    INTERACTION_TARGET_OUT_OF_SCOPE = "INTERACTION_TARGET_OUT_OF_SCOPE"
    COMPONENT_UNAVAILABLE = "COMPONENT_UNAVAILABLE"
    METRIC_UNAVAILABLE = "METRIC_UNAVAILABLE"
    CAPABILITY_UNAVAILABLE = "CAPABILITY_UNAVAILABLE"
    CAPABILITY_UNSUPPORTED = "CAPABILITY_UNSUPPORTED"


ISSUE_MESSAGES: dict[IssueCode, str] = {
    IssueCode.SPEC_NOT_OBJECT: "The workspace specification must be a JSON object.",
    IssueCode.SPEC_TOO_DEEP: "The workspace specification is nested too deeply.",
    IssueCode.SCHEMA_VERSION_UNSUPPORTED: "Only WorkspaceSpec schema_version 1 is supported.",
    IssueCode.UNKNOWN_FIELD: "This field is not part of WorkspaceSpec v1.",
    IssueCode.FIELD_REQUIRED: "This field is required.",
    IssueCode.INVALID_TYPE: "This value has the wrong type.",
    IssueCode.VALUE_NOT_ALLOWED: "This value is not one of the allowed options.",
    IssueCode.INVALID_IDENTIFIER: "This identifier does not match the required format.",
    IssueCode.SIZE_LIMIT_EXCEEDED: "This value or collection is outside its allowed size bounds.",
    IssueCode.INVALID_VALUE: "This value is invalid.",
    IssueCode.EXECUTABLE_CONTENT_REJECTED: "Executable code, expressions, or SQL are not allowed in a workspace.",
    IssueCode.DUPLICATE_IDENTIFIER: "This identifier is used more than once.",
    IssueCode.ORIGIN_INVALID: "Templates require template_id; other origins must not set it.",
    IssueCode.LAYOUT_OUT_OF_BOUNDS: "The component does not fit inside the layout grid.",
    IssueCode.LAYOUT_OVERLAP: "The component overlaps another component.",
    IssueCode.COMPONENT_UNKNOWN: "The component is not registered.",
    IssueCode.COMPONENT_VERSION_UNSUPPORTED: "This component version is not registered.",
    IssueCode.COMPONENT_GAME_MISMATCH: "The component does not support this game.",
    IssueCode.METRIC_UNKNOWN: "The metric is not registered.",
    IssueCode.METRIC_GAME_MISMATCH: "The metric belongs to a different game.",
    IssueCode.METRIC_REQUIRED: "This component requires a registered metric.",
    IssueCode.METRIC_NOT_ALLOWED: "This component does not execute a metric; metric_id must be null.",
    IssueCode.METRIC_COMPONENT_INCOMPATIBLE: "The metric cannot be displayed by this component.",
    IssueCode.METRIC_NOT_DECLARED: "The metric must be listed in data_requirements.metrics.",
    IssueCode.METRIC_CAPABILITY_MISSING: "The component must require every capability its metric needs.",
    IssueCode.CAPABILITY_UNKNOWN: "The capability is not registered.",
    IssueCode.CAPABILITY_GAME_MISMATCH: "The capability belongs to a different game.",
    IssueCode.CAPABILITY_NOT_DECLARED: "The capability must be listed in data_requirements.capabilities.",
    IssueCode.EVIDENCE_CLASSIFICATION_NOT_ALLOWED: "This evidence classification is not allowed for the component.",
    IssueCode.EVIDENCE_REFERENCE_UNKNOWN: "The evidence reference does not resolve to a stored evidence record.",
    IssueCode.FILTER_KIND_UNKNOWN: "The filter kind is not registered.",
    IssueCode.FILTER_GAME_MISMATCH: "The filter kind does not support this game.",
    IssueCode.FILTER_DEFAULT_INVALID: "The filter default is not an allowed value for this filter kind.",
    IssueCode.FILTER_SCOPE_UNKNOWN: "The filter scope refers to an unknown component instance.",
    IssueCode.FILTER_NOT_SUPPORTED: "The scoped component does not accept this filter kind.",
    IssueCode.INTERACTION_UNSUPPORTED: "This interaction event and action pair is not registered.",
    IssueCode.INTERACTION_FILTER_UNKNOWN: "The interaction refers to an unknown shared filter.",
    IssueCode.INTERACTION_TARGET_UNKNOWN: "The interaction targets an unknown component instance.",
    IssueCode.INTERACTION_TARGET_OUT_OF_SCOPE: "The interaction target is outside the filter's component scope.",
    IssueCode.COMPONENT_UNAVAILABLE: "The component is registered but not available in the active data mode.",
    IssueCode.METRIC_UNAVAILABLE: "The metric is registered but not available in the active data mode.",
    IssueCode.CAPABILITY_UNAVAILABLE: "The capability is registered but not available in the active data mode.",
    IssueCode.CAPABILITY_UNSUPPORTED: "The capability is unsupported by the documented source data.",
}

ValidationStatus = Literal["ready", "partial", "unavailable", "invalid"]
DatasetStatus = Literal["not_configured", "not_authorized", "processing", "partial", "ready", "error"]


class ValidationIssue(BaseModel):
    code: IssueCode
    severity: Literal["error", "unavailable"]
    field_path: str | None
    reference_id: str | None
    message: str


class ComponentState(BaseModel):
    instance_id: str
    status: Literal["available", "unavailable", "invalid"]
    executable: bool


class WorkspaceValidation(BaseModel):
    status: ValidationStatus
    spec_digest: str | None
    schema_version: int | None
    registry_version: str
    data_mode: DataMode
    dataset_status: DatasetStatus
    dataset_version: str | None
    issues: list[ValidationIssue]
    components: list[ComponentState]


def executable_instance_ids(validation: WorkspaceValidation) -> frozenset[str]:
    """Return authorized component IDs from a fresh backend validation result.

    Query endpoints must recompute validation for the persisted spec and current registry/data
    state, then use this helper; client-supplied validation is never authorization.
    """
    if validation.status not in {"ready", "partial"}:
        return frozenset()
    return frozenset(
        component.instance_id
        for component in validation.components
        if component.status == "available" and component.executable
    )


_PYDANTIC_CODES: dict[str, IssueCode] = {
    "extra_forbidden": IssueCode.UNKNOWN_FIELD,
    "missing": IssueCode.FIELD_REQUIRED,
    "literal_error": IssueCode.VALUE_NOT_ALLOWED,
    "enum": IssueCode.VALUE_NOT_ALLOWED,
    "string_pattern_mismatch": IssueCode.INVALID_IDENTIFIER,
    "too_long": IssueCode.SIZE_LIMIT_EXCEEDED,
    "too_short": IssueCode.SIZE_LIMIT_EXCEEDED,
    "string_too_long": IssueCode.SIZE_LIMIT_EXCEEDED,
    "string_too_short": IssueCode.SIZE_LIMIT_EXCEEDED,
    "greater_than_equal": IssueCode.INVALID_VALUE,
    "less_than_equal": IssueCode.INVALID_VALUE,
}

# Strong-signal patterns only. The contract has no field that is ever executed; this check keeps
# code, expressions, and SQL out of persisted specs (and therefore out of any future AI context).
_EXECUTABLE_PATTERNS = tuple(
    re.compile(pattern, re.IGNORECASE)
    for pattern in (
        r"<\s*script",
        r"javascript\s*:",
        r"\bon[a-z]+\s*=",
        r"\$\{",
        r"\{\{",
        r"=>",
        r"\bfunction\s*\(",
        r"\b(eval|exec|__import__)\s*\(",
        r"\bimport\s+[a-z_][a-z0-9_.]*",
        r"\bselect\b[^;]*\bfrom\b[^;]*\b(where|join|group\s+by|order\s+by|limit)\b",
        r"\bselect\s+\*",
        r"\bunion\s+(all\s+)?select\b",
        r"\binsert\s+into\b",
        r"\bdelete\s+from\b",
        r"\bupdate\s+[a-z_][a-z0-9_]*\s+set\b",
        r"\b(drop|alter|truncate|create)\s+(table|database|schema|view|index)\b",
        r"\battach\s+database\b",
        r"\b(read_csv|read_parquet|read_json)\w*\s*\(",
        r";\s*--",
    )
)


def _path(location: tuple[int | str, ...]) -> str:
    parts: list[str] = []
    for item in location:
        if isinstance(item, int):
            parts.append(f"[{item}]")
        else:
            parts.append(f".{item}" if parts else item)
    return "".join(parts)


class _Collector:
    def __init__(self) -> None:
        self.issues: list[ValidationIssue] = []

    def add(
        self,
        code: IssueCode,
        field_path: str | None,
        reference_id: str | None = None,
        severity: Literal["error", "unavailable"] = "error",
    ) -> None:
        if len(self.issues) >= MAX_ISSUES:
            return
        issue = ValidationIssue(
            code=code,
            severity=severity,
            field_path=field_path,
            reference_id=reference_id,
            message=ISSUE_MESSAGES[code],
        )
        if issue not in self.issues:
            self.issues.append(issue)

    def add_pydantic(self, error: ValidationError, prefix: str = "") -> None:
        for item in error.errors(include_input=False, include_url=False, include_context=False):
            location = tuple(part for part in item["loc"] if not str(part).startswith("function-"))
            # Drop union-branch labels such as "str" or "list[...]" from the location.
            location = tuple(part for part in location if not (isinstance(part, str) and ("[" in part)))
            code = _PYDANTIC_CODES.get(item["type"])
            if code is None:
                code = IssueCode.INVALID_TYPE if item["type"].endswith("_type") else IssueCode.INVALID_VALUE
            path = _path(location)
            self.add(code, f"{prefix}.{path}" if prefix and path else (prefix or path or None))

    @property
    def has_errors(self) -> bool:
        return any(issue.severity == "error" for issue in self.issues)


def _invalid(
    collector: _Collector, registry: Registry, schema_version: int | None, data_mode: DataMode
) -> WorkspaceValidation:
    return WorkspaceValidation(
        status="invalid",
        spec_digest=None,
        schema_version=schema_version,
        registry_version=registry.version,
        data_mode=data_mode,
        dataset_status="not_configured",
        dataset_version=None,
        issues=collector.issues,
        components=[],
    )


def _scan_strings(value: Any, location: tuple[int | str, ...], collector: _Collector) -> None:
    if isinstance(value, str):
        if any(pattern.search(value) for pattern in _EXECUTABLE_PATTERNS):
            collector.add(IssueCode.EXECUTABLE_CONTENT_REJECTED, _path(location))
    elif isinstance(value, dict):
        for key, item in value.items():
            _scan_strings(item, (*location, str(key)), collector)
    elif isinstance(value, list):
        for index, item in enumerate(value):
            _scan_strings(item, (*location, index), collector)


def _duplicates(values: list[str]) -> set[str]:
    return {value for value, count in Counter(values).items() if count > 1}


def validate_workspace(
    raw: object, registry: Registry, *, data_mode: DataMode = "synthetic"
) -> tuple[WorkspaceValidation, WorkspaceSpec | None]:
    """Validate a decoded JSON value. Returns the validation and the parsed spec when structurally valid."""
    collector = _Collector()
    if not isinstance(raw, dict):
        collector.add(IssueCode.SPEC_NOT_OBJECT, None)
        return _invalid(collector, registry, None, data_mode), None
    if json_depth(raw) > MAX_JSON_DEPTH:
        collector.add(IssueCode.SPEC_TOO_DEEP, None)
        return _invalid(collector, registry, None, data_mode), None

    version = raw.get("schema_version")
    if "schema_version" not in raw:
        collector.add(IssueCode.FIELD_REQUIRED, "schema_version")
        return _invalid(collector, registry, None, data_mode), None
    if type(version) is not int or version != SCHEMA_VERSION:
        collector.add(IssueCode.SCHEMA_VERSION_UNSUPPORTED, "schema_version")
        return _invalid(collector, registry, version if type(version) is int else None, data_mode), None

    _scan_strings(raw, (), collector)
    try:
        spec = WorkspaceSpec.model_validate(raw, strict=True)
    except ValidationError as error:
        collector.add_pydantic(error)
        return _invalid(collector, registry, SCHEMA_VERSION, data_mode), None
    if collector.has_errors:
        return _invalid(collector, registry, SCHEMA_VERSION, data_mode), None

    _check_references(spec, registry, collector)
    _check_scenarios(spec, collector)
    if collector.has_errors:
        return _invalid(collector, registry, SCHEMA_VERSION, data_mode), spec

    status, components = _availability(spec, registry, collector, data_mode)
    dataset = registry.dataset(spec.workspace.game, data_mode)
    return (
        WorkspaceValidation(
            status=status,
            spec_digest=spec_digest(spec),
            schema_version=SCHEMA_VERSION,
            registry_version=registry.version,
            data_mode=data_mode,
            dataset_status=dataset.status,
            dataset_version=dataset.dataset_version,
            issues=collector.issues,
            components=components,
        ),
        spec,
    )


def _check_references(spec: WorkspaceSpec, registry: Registry, collector: _Collector) -> None:
    game = spec.workspace.game
    origin = spec.workspace.origin
    if (origin.kind == "template") != (origin.template_id is not None):
        collector.add(IssueCode.ORIGIN_INVALID, "workspace.origin.template_id")

    declared_capabilities = set(spec.data_requirements.capabilities)
    declared_metrics = set(spec.data_requirements.metrics)
    for index, capability_id in enumerate(spec.data_requirements.capabilities):
        capability = registry.capabilities.get(capability_id)
        path = f"data_requirements.capabilities[{index}]"
        if capability is None:
            collector.add(IssueCode.CAPABILITY_UNKNOWN, path, capability_id)
        elif capability.game != game:
            collector.add(IssueCode.CAPABILITY_GAME_MISMATCH, path, capability_id)
    for index, metric_id in enumerate(spec.data_requirements.metrics):
        metric = registry.metrics.get(metric_id)
        path = f"data_requirements.metrics[{index}]"
        if metric is None:
            collector.add(IssueCode.METRIC_UNKNOWN, path, metric_id)
        elif metric.game != game:
            collector.add(IssueCode.METRIC_GAME_MISMATCH, path, metric_id)
    for label, values in (
        ("data_requirements.capabilities", spec.data_requirements.capabilities),
        ("data_requirements.metrics", spec.data_requirements.metrics),
    ):
        for duplicate in sorted(_duplicates(values)):
            collector.add(IssueCode.DUPLICATE_IDENTIFIER, label, duplicate)

    instance_ids = [component.instance_id for component in spec.components]
    for duplicate in sorted(_duplicates(instance_ids)):
        collector.add(IssueCode.DUPLICATE_IDENTIFIER, "components", duplicate)

    columns = spec.layout.columns
    placed: list[tuple[int, int, int, int, int]] = []
    for index, instance in enumerate(spec.components):
        base = f"components[{index}]"
        position = instance.position
        if position.x + position.w > columns or position.y + position.h > MAX_LAYOUT_ROWS:
            collector.add(IssueCode.LAYOUT_OUT_OF_BOUNDS, f"{base}.position")
        for other_index, x, y, w, h in placed:
            if (
                position.x < x + w
                and x < position.x + position.w
                and position.y < y + h
                and y < position.y + position.h
            ):
                collector.add(IssueCode.LAYOUT_OVERLAP, f"{base}.position", spec.components[other_index].instance_id)
        placed.append((index, position.x, position.y, position.w, position.h))

        for cap_index, capability_id in enumerate(instance.required_capabilities):
            path = f"{base}.required_capabilities[{cap_index}]"
            if capability_id not in registry.capabilities:
                collector.add(IssueCode.CAPABILITY_UNKNOWN, path, capability_id)
            elif capability_id not in declared_capabilities:
                collector.add(IssueCode.CAPABILITY_NOT_DECLARED, path, capability_id)

        component = registry.components.get(instance.component_id)
        if component is None:
            collector.add(IssueCode.COMPONENT_UNKNOWN, f"{base}.component_id", instance.component_id)
            continue
        if instance.component_version != component.version:
            collector.add(IssueCode.COMPONENT_VERSION_UNSUPPORTED, f"{base}.component_version", component.component_id)
        if game not in component.games:
            collector.add(IssueCode.COMPONENT_GAME_MISMATCH, f"{base}.component_id", component.component_id)

        try:
            component.parameters_model.model_validate(instance.parameters, strict=True)
        except ValidationError as error:
            collector.add_pydantic(error, prefix=f"{base}.parameters")

        for class_index, classification in enumerate(instance.evidence_policy.allowed_classifications):
            if classification not in component.evidence_classifications:
                collector.add(
                    IssueCode.EVIDENCE_CLASSIFICATION_NOT_ALLOWED,
                    f"{base}.evidence_policy.allowed_classifications[{class_index}]",
                )

        if component.metric_mode == "none":
            if instance.metric_id is not None:
                collector.add(IssueCode.METRIC_NOT_ALLOWED, f"{base}.metric_id")
            continue
        if instance.metric_id is None:
            collector.add(IssueCode.METRIC_REQUIRED, f"{base}.metric_id", component.component_id)
            continue
        metric = registry.metrics.get(instance.metric_id)
        if metric is None:
            collector.add(IssueCode.METRIC_UNKNOWN, f"{base}.metric_id", instance.metric_id)
            continue
        if metric.game != game:
            collector.add(IssueCode.METRIC_GAME_MISMATCH, f"{base}.metric_id", metric.metric_id)
        if component.component_id not in metric.component_ids:
            collector.add(IssueCode.METRIC_COMPONENT_INCOMPATIBLE, f"{base}.metric_id", metric.metric_id)
        if metric.metric_id not in declared_metrics:
            collector.add(IssueCode.METRIC_NOT_DECLARED, f"{base}.metric_id", metric.metric_id)
        for capability_id in metric.required_capabilities:
            if capability_id not in instance.required_capabilities:
                collector.add(IssueCode.METRIC_CAPABILITY_MISSING, f"{base}.required_capabilities", capability_id)
        if instance.component_id == "chart.distribution":
            split = instance.parameters.get("split_by")
            if metric.metric_id == "lol.metadata.observed-champion-usage.v1" and split != ["observed_game"]:
                collector.add(IssueCode.VALUE_NOT_ALLOWED, f"{base}.parameters.split_by", "observed_game")
            if (
                metric.metric_id == "lol.draft.observed-counts.v1"
                and isinstance(split, list)
                and "observed_game" in split
            ):
                collector.add(IssueCode.VALUE_NOT_ALLOWED, f"{base}.parameters.split_by", "observed_game")

    instances = {instance.instance_id: instance for instance in spec.components}
    filter_ids = [shared_filter.filter_id for shared_filter in spec.shared_filters]
    for duplicate in sorted(_duplicates(filter_ids)):
        collector.add(IssueCode.DUPLICATE_IDENTIFIER, "shared_filters", duplicate)
    for index, shared_filter in enumerate(spec.shared_filters):
        base = f"shared_filters[{index}]"
        kind = registry.filter_kinds.get(shared_filter.kind)
        if kind is None:
            collector.add(IssueCode.FILTER_KIND_UNKNOWN, f"{base}.kind", shared_filter.kind)
            continue
        if game not in kind.games:
            collector.add(IssueCode.FILTER_GAME_MISMATCH, f"{base}.kind", kind.kind)
        if kind.allowed_defaults is not None and shared_filter.default not in (None, *kind.allowed_defaults):
            collector.add(IssueCode.FILTER_DEFAULT_INVALID, f"{base}.default", kind.kind)
        for scope_index, instance_id in enumerate(shared_filter.component_scope):
            path = f"{base}.component_scope[{scope_index}]"
            target = instances.get(instance_id)
            if target is None:
                collector.add(IssueCode.FILTER_SCOPE_UNKNOWN, path, instance_id)
                continue
            accepted = _accepted_filter_kinds(target.component_id, target.metric_id, registry)
            if accepted is not None and kind.kind not in accepted:
                collector.add(IssueCode.FILTER_NOT_SUPPORTED, path, instance_id)

    filters = {shared_filter.filter_id: shared_filter for shared_filter in spec.shared_filters}
    interaction_ids = [interaction.interaction_id for interaction in spec.interactions]
    for duplicate in sorted(_duplicates(interaction_ids)):
        collector.add(IssueCode.DUPLICATE_IDENTIFIER, "interactions", duplicate)
    for index, interaction in enumerate(spec.interactions):
        base = f"interactions[{index}]"
        if (interaction.event, interaction.action) not in registry.interactions:
            collector.add(IssueCode.INTERACTION_UNSUPPORTED, f"{base}.event")
        source = filters.get(interaction.source_filter_id)
        if source is None:
            collector.add(IssueCode.INTERACTION_FILTER_UNKNOWN, f"{base}.source_filter_id")
        for target_index, target_id in enumerate(interaction.targets):
            path = f"{base}.targets[{target_index}]"
            if target_id not in instances:
                collector.add(IssueCode.INTERACTION_TARGET_UNKNOWN, path, target_id)
            elif source is not None and target_id not in source.component_scope:
                collector.add(IssueCode.INTERACTION_TARGET_OUT_OF_SCOPE, path, target_id)

    # Evidence records are short-lived query outputs, not persisted workspace content, so a spec
    # cannot reference one yet. Validation also never reads the evidence store.
    for index, _reference in enumerate(spec.evidence_references):
        collector.add(IssueCode.EVIDENCE_REFERENCE_UNKNOWN, f"evidence_references[{index}]")


def _accepted_filter_kinds(component_id: str, metric_id: str | None, registry: Registry) -> tuple[str, ...] | None:
    component = registry.components.get(component_id)
    if component is None:
        return None
    if metric_id is None:
        return component.filter_kinds
    metric = registry.metrics.get(metric_id)
    return None if metric is None else metric.filter_kinds


def _check_scenarios(spec: WorkspaceSpec, collector: _Collector) -> None:
    scenario_ids = [scenario.scenario_id for scenario in spec.scenarios]
    for duplicate in sorted(_duplicates(scenario_ids)):
        collector.add(IssueCode.DUPLICATE_IDENTIFIER, "scenarios", duplicate)
    for index, scenario in enumerate(spec.scenarios):
        base = f"scenarios[{index}]"
        if len(scenario.games) != scenario.best_of:
            collector.add(IssueCode.INVALID_VALUE, f"{base}.games")
        if [game.game_number for game in scenario.games] != list(range(1, scenario.best_of + 1)):
            collector.add(IssueCode.INVALID_VALUE, f"{base}.games")
        if len(set(scenario.team_ids)) != 2:
            collector.add(IssueCode.INVALID_VALUE, f"{base}.team_ids")
        if scenario.rules_profile_id != SUPPORTED_RULES_PROFILE_ID:
            collector.add(IssueCode.VALUE_NOT_ALLOWED, f"{base}.rules_profile_id", scenario.rules_profile_id)
        if scenario.champion_catalog_version != CATALOG_VERSION:
            collector.add(
                IssueCode.VALUE_NOT_ALLOWED,
                f"{base}.champion_catalog_version",
                scenario.champion_catalog_version,
            )
        game_ids = [game.game_id for game in scenario.games]
        for duplicate in sorted(_duplicates(game_ids)):
            collector.add(IssueCode.DUPLICATE_IDENTIFIER, f"{base}.games", duplicate)
        for game_index, game in enumerate(scenario.games):
            game_base = f"{base}.games[{game_index}]"
            if (
                game.blue_team_id == game.red_team_id
                or game.blue_team_id not in scenario.team_ids
                or game.red_team_id not in scenario.team_ids
            ):
                collector.add(IssueCode.INVALID_VALUE, f"{game_base}.blue_team_id")
            selection_ids = [selection.selection_id for selection in game.selections]
            for duplicate in sorted(_duplicates(selection_ids)):
                collector.add(IssueCode.DUPLICATE_IDENTIFIER, f"{game_base}.selections", duplicate)
            for selection_index, selection in enumerate(game.selections):
                selection_base = f"{game_base}.selections[{selection_index}]"
                if selection.team_id not in scenario.team_ids:
                    collector.add(IssueCode.INVALID_VALUE, f"{selection_base}.team_id")
                if selection.action == "ban" and selection.role is not None:
                    collector.add(IssueCode.INVALID_VALUE, f"{selection_base}.role")
        for pool_index, pool in enumerate(scenario.pools):
            if pool.team_id not in scenario.team_ids:
                collector.add(IssueCode.INVALID_VALUE, f"{base}.pools[{pool_index}].team_id")
    for index, instance in enumerate(spec.components):
        if instance.component_id != "draft.selection-board" or not spec.scenarios:
            continue
        parameters = instance.parameters
        matched = any(
            scenario.best_of == parameters.get("best_of")
            and scenario.rules_profile_id == parameters.get("rules_profile_id")
            and scenario.champion_catalog_version == parameters.get("champion_catalog_version")
            for scenario in spec.scenarios
        )
        if not matched:
            collector.add(IssueCode.INVALID_VALUE, f"components[{index}].parameters")


def _availability(
    spec: WorkspaceSpec, registry: Registry, collector: _Collector, data_mode: DataMode
) -> tuple[ValidationStatus, list[ComponentState]]:
    """Classify a structurally valid spec against the active data mode."""

    def availability(value: Capability | Component | Metric) -> str:
        return value.availability.metadata if data_mode == "grid_metadata" else value.availability.synthetic

    def capability_ok(capability_id: str, path: str) -> bool:
        capability = registry.capabilities[capability_id]
        state = availability(capability)
        if state == "available":
            return True
        code = IssueCode.CAPABILITY_UNSUPPORTED if state == "unsupported" else IssueCode.CAPABILITY_UNAVAILABLE
        collector.add(code, path, capability_id, severity="unavailable")
        return False

    requirements_ok = all(
        [
            capability_ok(capability_id, f"data_requirements.capabilities[{index}]")
            for index, capability_id in enumerate(spec.data_requirements.capabilities)
        ]
    )
    for index, metric_id in enumerate(spec.data_requirements.metrics):
        if availability(registry.metrics[metric_id]) != "available":
            collector.add(
                IssueCode.METRIC_UNAVAILABLE,
                f"data_requirements.metrics[{index}]",
                metric_id,
                severity="unavailable",
            )
            requirements_ok = False

    component_availability: list[tuple[str, bool]] = []
    for index, instance in enumerate(spec.components):
        base = f"components[{index}]"
        available = True
        if availability(registry.components[instance.component_id]) != "available":
            collector.add(IssueCode.COMPONENT_UNAVAILABLE, f"{base}.component_id", instance.component_id, "unavailable")
            available = False
        if instance.metric_id is not None and availability(registry.metrics[instance.metric_id]) != "available":
            available = False
        for capability_id in instance.required_capabilities:
            if availability(registry.capabilities[capability_id]) != "available":
                available = False
        component_availability.append((instance.instance_id, available))

    available_count = sum(available for _, available in component_availability)
    status: ValidationStatus
    if requirements_ok and available_count == len(component_availability):
        status = "ready"
    elif spec.data_requirements.coverage_policy == "allow_partial" and available_count > 0:
        status = "partial"
    else:
        status = "unavailable"
    execution_allowed = status in {"ready", "partial"}
    states = [
        ComponentState(
            instance_id=instance_id,
            status="available" if available else "unavailable",
            executable=execution_allowed and available,
        )
        for instance_id, available in component_availability
    ]
    return status, states
