"""Metric implementations bound to registry metric definitions.

The registry `Metric` already owns the identifier, version, game, supported filter kinds, required
capabilities, and compatible components; component parameter contracts live on registry
components. An implementation adds only what is needed to execute and explain the metric, and it is
checked against its registry definition at startup so the two can never silently diverge.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass

from pydantic import BaseModel

from matchbraid.analytics.lol_draft import (
    EXCLUSION_DESCRIPTIONS,
    ActionType,
    FilterOption,
    LolDraftAnalytics,
    MetricResult,
    MetricSourceReference,
    SortOrder,
)
from matchbraid.analytics.lol_usage import USAGE_EXCLUSION_DESCRIPTIONS, LolChampionUsageAnalytics
from matchbraid.registries import DataMode, EvidenceClassification, Metric, Registry


def _available_for_mode(metric: Metric, data_mode: DataMode) -> bool:
    value = metric.availability.metadata if data_mode == "grid_metadata" else metric.availability.synthetic
    return value == "available"


@dataclass(frozen=True)
class MetricRequest:
    component_id: str
    parameters: BaseModel  # validated against the registry component's parameter model
    filters: Mapping[str, str | None]  # effective value per registered filter kind


@dataclass(frozen=True)
class MetricOutput:
    result: MetricResult
    classification: EvidenceClassification
    source_references: Sequence[MetricSourceReference]
    source_references_truncated: bool


@dataclass(frozen=True)
class DatasetIdentity:
    dataset_id: str
    dataset_version: str
    dataset_digest: str
    synthetic: bool


@dataclass(frozen=True)
class MetricImplementation:
    metric_id: str
    version: int
    calculation_version: str
    calculation_definition: str
    unit_of_analysis: str
    eligibility_policy: tuple[str, ...]
    limitations: tuple[str, ...]
    dataset: DatasetIdentity
    filter_options: Callable[[], dict[str, list[FilterOption]]]
    execute: Callable[[MetricRequest], MetricOutput]


class MetricBindingError(RuntimeError):
    pass


def lol_draft_observed_counts(analytics: LolDraftAnalytics) -> MetricImplementation:
    def execute(request: MetricRequest) -> MetricOutput:
        parameters = request.parameters
        split = getattr(parameters, "split_by", None)
        series: tuple[ActionType, ...] = tuple(split) if split else ("pick", "ban")
        sort: SortOrder = getattr(parameters, "sort", None) or "count_desc"
        run = analytics.observed_counts(
            team=request.filters.get("team"), patch=request.filters.get("patch"), series=series, sort=sort
        )
        classification: EvidenceClassification = (
            "verified_derived_calculation" if run.result.sample.eligible_game_count > 0 else "insufficient_evidence"
        )
        return MetricOutput(
            result=run.result,
            classification=classification,
            source_references=run.source_references,
            source_references_truncated=run.source_references_truncated,
        )

    return MetricImplementation(
        metric_id="lol.draft.observed-counts.v1",
        version=1,
        calculation_version="lol.draft.observed-counts/1.0.0",
        calculation_definition=(
            "For each champion, count the pick actions and, separately, the ban actions recorded in eligible games "
            "within the selected patch. With an opponent selected, only games that team played are in scope and "
            "only that team's own picks and bans are counted; otherwise every participating team's actions count."
        ),
        unit_of_analysis="One draft action (pick or ban) by a participating team in an eligible game.",
        eligibility_policy=(
            *(EXCLUSION_DESCRIPTIONS[reason] + " Such games are excluded." for reason in EXCLUSION_DESCRIPTIONS),
            "Identical repeated action records are collapsed and counted once.",
        ),
        limitations=(
            "Synthetic, independently authored records only; says nothing about real teams or GRID data.",
            "Counts describe observed selections, not champion proficiency, priority, or likelihood of future picks.",
            "No rates, win probabilities, or recommendations are calculated.",
            "Draft order and role attribution are not considered.",
            "Evidence records are held in memory and expire on restart or when the bounded store is full.",
        ),
        dataset=DatasetIdentity(
            dataset_id=analytics.dataset_id,
            dataset_version=analytics.dataset_version,
            dataset_digest=analytics.dataset_digest,
            synthetic=analytics.synthetic,
        ),
        filter_options=analytics.filter_options,
        execute=execute,
    )


def lol_metadata_observed_usage(analytics: LolChampionUsageAnalytics) -> MetricImplementation:
    def execute(request: MetricRequest) -> MetricOutput:
        parameters = request.parameters
        split = getattr(parameters, "split_by", None)
        series = tuple(split) if split else ("observed_game",)
        if series != ("observed_game",):
            raise ValueError("invalid_usage_parameters")
        sort: SortOrder = getattr(parameters, "sort", None) or "count_desc"
        run = analytics.observed_usage(team=request.filters.get("team"), patch=request.filters.get("patch"), sort=sort)
        classification: EvidenceClassification = (
            "verified_derived_calculation" if run.result.sample.eligible_game_count > 0 else "insufficient_evidence"
        )
        return MetricOutput(
            result=run.result,
            classification=classification,
            source_references=run.source_references,
            source_references_truncated=run.source_references_truncated,
        )

    return MetricImplementation(
        metric_id="lol.metadata.observed-champion-usage.v1",
        version=1,
        calculation_version="lol.metadata.observed-champion-usage/1.0.0",
        calculation_definition=(
            "For each team and champion, count distinct eligible completed games with a validated active roster "
            "assignment for that champion. Duplicate roster rows do not increase the count; roster rows are not "
            "interpreted as draft pick events."
        ),
        unit_of_analysis="One team-champion assignment in an eligible completed game.",
        eligibility_policy=(
            *(
                USAGE_EXCLUSION_DESCRIPTIONS[reason] + " Such games are excluded."
                for reason in USAGE_EXCLUSION_DESCRIPTIONS
            ),
            "Identical repeated roster rows are collapsed and counted once.",
        ),
        limitations=(
            (
                "Synthetic, independently authored records only; says nothing about real teams or GRID data."
                if analytics.synthetic
                else "Owner-attested GRID metadata only; no event feeds or reconstructed draft actions are read."
            ),
            "Counts metadata-observed champion assignments, not draft picks, bans, proficiency, or future priority.",
            "Historical bans and draft order are unavailable.",
            "No rates, win probabilities, role attribution, or recommendations are calculated.",
            "Evidence records are held in memory and expire on restart or when the bounded store is full.",
        ),
        dataset=DatasetIdentity(
            dataset_id=analytics.dataset_id,
            dataset_version=analytics.dataset_version,
            dataset_digest=analytics.dataset_digest,
            synthetic=analytics.synthetic,
        ),
        filter_options=analytics.filter_options,
        execute=execute,
    )


def bind_implementations(
    registry: Registry,
    implementations: list[MetricImplementation],
    *,
    data_mode: DataMode = "synthetic",
) -> dict[str, MetricImplementation]:
    """Check each implementation against its registry definition and the game's dataset descriptor.

    Implementations of metrics the registry does not mark available in the active mode are not bound,
    so they can never execute; every available metric must have an implementation. A metadata-mode
    binding must use the validated non-synthetic metadata dataset and may not bind draft metrics.
    """
    bound: dict[str, MetricImplementation] = {}
    for implementation in implementations:
        metric = registry.metrics.get(implementation.metric_id)
        if metric is None or metric.version != implementation.version:
            raise MetricBindingError("metric_implementation_not_registered")
        if not _available_for_mode(metric, data_mode):
            continue
        descriptor = registry.dataset(metric.game, data_mode)
        if (descriptor.dataset_id, descriptor.dataset_version) != (
            implementation.dataset.dataset_id,
            implementation.dataset.dataset_version,
        ):
            raise MetricBindingError("metric_dataset_does_not_match_registry")
        if data_mode == "synthetic" and not implementation.dataset.synthetic:
            raise MetricBindingError("non_synthetic_dataset_rejected")
        if data_mode == "grid_metadata":
            if implementation.dataset.synthetic:
                raise MetricBindingError("synthetic_dataset_rejected_in_metadata_mode")
            if implementation.metric_id != "lol.metadata.observed-champion-usage.v1":
                raise MetricBindingError("metric_not_authorized_for_metadata_mode")
        if not set(implementation.filter_options()) <= set(metric.filter_kinds):
            raise MetricBindingError("filter_options_for_unsupported_kind")
        bound[implementation.metric_id] = implementation
    for metric in registry.metrics.values():
        if _available_for_mode(metric, data_mode) and metric.metric_id not in bound:
            raise MetricBindingError("available_metric_without_implementation")
    identities: dict[str, set[tuple[bool, str, str]]] = {}
    for implementation in bound.values():
        game = registry.metrics[implementation.metric_id].game
        identities.setdefault(game, set()).add(
            (
                implementation.dataset.synthetic,
                implementation.dataset.dataset_id,
                implementation.dataset.dataset_version,
            )
        )
    for values in identities.values():
        if len({value[0] for value in values}) > 1:
            raise MetricBindingError("mixed_data_modes")
        if len({(value[1], value[2]) for value in values}) > 1:
            raise MetricBindingError("mixed_dataset_identities")
    if data_mode == "grid_metadata" and set(bound) != {"lol.metadata.observed-champion-usage.v1"}:
        raise MetricBindingError("metadata_mode_requires_exactly_one_metric")
    return bound
