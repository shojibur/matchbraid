"""Deterministic Studio provider for tests and offline UI development.

It is not selectable through production configuration and never performs network calls.
"""

from __future__ import annotations

from typing import Any, Literal

from matchbraid.studio.contracts import (
    StudioComponent,
    StudioComponentParameters,
    StudioFilter,
    StudioModelResponse,
    StudioUnsupportedReason,
    StudioUsage,
    StudioWorkspaceDraft,
)
from matchbraid.studio.providers import (
    ProviderRequest,
    ProviderResult,
    StudioMalformedOutputError,
    StudioProviderUnavailableError,
    StudioQuotaExceededError,
    StudioTimeoutError,
)
from matchbraid.workspaces.spec import Position

_USAGE = StudioUsage(prompt_tokens=120, completion_tokens=80, total_tokens=200)


def _workspace_from_base(base: dict[str, Any], *, ascending: bool) -> StudioWorkspaceDraft:
    components = []
    for index, component in enumerate(base.get("components", [])):
        parameters = dict(component.get("parameters", {}))
        if ascending and component["component_id"] == "table.data":
            parameters["sort"] = "count_asc"
        if ascending and component["component_id"] == "chart.distribution":
            parameters["split_by"] = ["observed_game"]
        components.append(
            StudioComponent(
                instance_id=f"component-{index + 1}",
                component_id=component["component_id"],
                component_version=component["component_version"],
                metric_id=component.get("metric_id"),
                parameters=StudioComponentParameters.model_validate(parameters),
                position=Position(x=0 if index == 0 else 8, y=0, w=8 if index == 0 else 4, h=10),
                required_capabilities=[],
            )
        )
    instance_ids = [component.instance_id for component in components]
    filters = []
    for filter_ in base.get("shared_filters", []):
        kind = filter_["kind"]
        filters.append(
            StudioFilter(
                filter_id=f"{kind}-filter",
                kind=kind,
                label=kind.title(),
                default=None,
                component_scope=instance_ids,
            )
        )
    return StudioWorkspaceDraft(
        title="Revised workspace",
        description="Revised coach-authored workspace using registered capabilities.",
        game=base.get("game", "lol"),
        components=components,
        shared_filters=filters,
    )


def _candidate(intent: str) -> StudioWorkspaceDraft:
    title = "Champion Usage"
    if "fearless" in intent:
        title = "Fearless Draft Plan"
    return StudioWorkspaceDraft(
        title=title,
        description="Observed champion usage in eligible completed synthetic games, grouped by team and champion.",
        game="lol",
        components=[
            StudioComponent(
                instance_id="usage-chart",
                component_id="chart.distribution",
                component_version=1,
                metric_id="lol.metadata.observed-champion-usage.v1",
                parameters=StudioComponentParameters(measure="count", split_by=["observed_game"]),
                position=Position(x=0, y=0, w=8, h=10),
                required_capabilities=["CAP-LOL-001", "CAP-LOL-022"],
            ),
            StudioComponent(
                instance_id="usage-table",
                component_id="table.data",
                component_version=1,
                metric_id="lol.metadata.observed-champion-usage.v1",
                parameters=StudioComponentParameters(sort="count_desc", show_sample_status=True),
                position=Position(x=8, y=0, w=4, h=10),
                required_capabilities=["CAP-LOL-001", "CAP-LOL-022"],
            ),
        ],
        shared_filters=[
            StudioFilter(
                filter_id="opponent",
                kind="team",
                label="Team",
                default=None,
                component_scope=["usage-chart", "usage-table"],
            ),
            StudioFilter(
                filter_id="patch",
                kind="patch",
                label="Patch",
                default=None,
                component_scope=["usage-chart", "usage-table"],
            ),
        ],
    )


class DeterministicStudioProvider:
    name = "deterministic-test"
    model: str | None = "deterministic-test-v1"
    enabled = True

    def __init__(self) -> None:
        self.requests: list[ProviderRequest] = []

    @property
    def last_request(self) -> ProviderRequest | None:
        return self.requests[-1] if self.requests else None

    def generate(self, request: ProviderRequest) -> ProviderResult:
        self.requests.append(request)
        intent = request.intent.lower()
        if "timeout" in intent:
            raise StudioTimeoutError()
        if "quota" in intent:
            raise StudioQuotaExceededError()
        if "provider failure" in intent or "provider_failure" in intent:
            raise StudioProviderUnavailableError()
        if "malformed" in intent:
            raise StudioMalformedOutputError()
        if "historical ban" in intent or "draft order" in intent:
            return ProviderResult(
                response=StudioModelResponse(
                    status="unsupported",
                    unsupported_reasons=[
                        StudioUnsupportedReason(
                            code="historical_bans_unavailable",
                            message="Historical bans and draft order are not validated for real data.",
                            missing_capability="CAP-LOL-006",
                        )
                    ],
                    workspace=None,
                ),
                usage=_USAGE,
                provider=self.name,
                model=self.model,
            )
        if "real grid" in intent or "valorant" in intent:
            code: Literal["real_data_disabled", "game_unavailable"] = (
                "real_data_disabled" if "real grid" in intent else "game_unavailable"
            )
            message = (
                "Real GRID mode is disabled; only independently authored synthetic data is available."
                if code == "real_data_disabled"
                else "VALORANT is registered but unavailable in this synthetic workspace."
            )
            return ProviderResult(
                response=StudioModelResponse(
                    status="unsupported",
                    unsupported_reasons=[StudioUnsupportedReason(code=code, message=message, missing_capability=None)],
                    workspace=None,
                ),
                usage=_USAGE,
                provider=self.name,
                model=self.model,
            )
        if "ambiguous" in intent:
            return ProviderResult(
                response=StudioModelResponse(
                    status="unsupported",
                    unsupported_reasons=[
                        StudioUnsupportedReason(
                            code="ambiguous_request",
                            message="Please specify the metric, game, and comparison you want.",
                        )
                    ],
                    workspace=None,
                ),
                usage=_USAGE,
                provider=self.name,
                model=self.model,
            )
        workspace = (
            _workspace_from_base(request.base_workspace, ascending="ascending" in intent)
            if request.base_workspace is not None
            else _candidate(intent)
        )
        if "invalid candidate" in intent:
            workspace.components[0].component_id = "unknown.component"
        if "wrong game" in intent:
            workspace.game = "valorant"
        return ProviderResult(
            response=StudioModelResponse(
                status="candidate",
                unsupported_reasons=[],
                workspace=workspace,
            ),
            usage=_USAGE,
            provider=self.name,
            model=self.model,
        )
