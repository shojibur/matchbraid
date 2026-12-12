"""Studio orchestration: manifest -> provider -> typed candidate -> server validation."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Literal

from matchbraid.registries import DataMode, EvidenceClassification, GameId, Registry
from matchbraid.studio.contracts import (
    PRIVACY_NOTICE,
    StudioComponent,
    StudioComponentParameters,
    StudioGenerationResult,
    StudioLimits,
    StudioModelResponse,
    StudioStatus,
    StudioUnsupportedReason,
    StudioUsageTotals,
    StudioWorkspaceDraft,
)
from matchbraid.studio.manifest import build_manifest, manifest_json, manifest_version
from matchbraid.studio.providers import (
    DisabledStudioProvider,
    OpenAIProvider,
    ProviderRequest,
    StudioGameMismatchError,
    StudioIntentTooLargeError,
    StudioMalformedOutputError,
    StudioProvider,
    StudioSessionLimitError,
)
from matchbraid.workspaces.spec import (
    ComponentInstance,
    DataRequirements,
    EvidencePolicy,
    InteractionSpec,
    Layout,
    Origin,
    SharedFilter,
    WorkspaceMeta,
    WorkspaceSpec,
)
from matchbraid.workspaces.validation import validate_workspace

_MAX_INTENT_CHARS = 4000
_MAX_OUTPUT_BYTES = 262144
_MAX_OUTPUT_TOKENS = 4096
_TIMEOUT_SECONDS = 20.0


@dataclass
class _UsageTotals:
    request_count: int = 0
    prompt_tokens: int = 0
    completion_tokens: int = 0


def _strict_schema(value: Any, *, properties_map: bool = False) -> Any:
    """Convert Pydantic JSON Schema to the OpenAI Structured Outputs subset.

    OpenAI requires every object property to be required and `additionalProperties: false`.
    Pydantic's `title` and `default` annotations are removed, but properties literally named
    `title` or `default` must survive. Single-value `const` schemas are expressed as one-item
    `enum`s because the Structured Outputs subset does not list `const` as supported.
    """
    if isinstance(value, dict):
        cleaned: dict[str, Any] = {}
        for key, item in value.items():
            if not properties_map:
                if key == "title" and isinstance(item, str):
                    continue
                if key == "default":
                    continue
                if key == "const" and not isinstance(item, dict | list):
                    cleaned["enum"] = [item]
                    continue
            cleaned[key] = _strict_schema(item, properties_map=key == "properties")
        if "properties" in cleaned and isinstance(cleaned["properties"], dict):
            cleaned["required"] = list(cleaned["properties"])
            cleaned["additionalProperties"] = False
        return cleaned
    if isinstance(value, list):
        return [_strict_schema(item, properties_map=properties_map) for item in value]
    return value


def _component_capabilities(component: StudioComponent, registry: Registry) -> list[str]:
    if component.required_capabilities:
        return list(component.required_capabilities)
    if component.metric_id and component.metric_id in registry.metrics:
        return list(registry.metrics[component.metric_id].required_capabilities)
    if component.component_id == "draft.selection-board":
        return [
            "CAP-RULE-001",
            "CAP-RULE-002",
            "CAP-RULE-003",
            "CAP-RULE-004",
            "CAP-RULE-005",
            "CAP-RULE-007",
        ]
    if component.component_id == "draft.validation-summary":
        return ["CAP-RULE-001", "CAP-RULE-003", "CAP-RULE-004", "CAP-RULE-007"]
    return []


def build_candidate(workspace: StudioWorkspaceDraft, registry: Registry) -> WorkspaceSpec:
    components: list[ComponentInstance] = []
    capabilities: set[str] = set()
    metric_ids: set[str] = set()
    for component in workspace.components:
        required = _component_capabilities(component, registry)
        capabilities.update(required)
        if component.metric_id:
            metric_ids.add(component.metric_id)
        parameters = {
            key: value for key, value in component.parameters.model_dump(mode="json", exclude_none=True).items()
        }
        registered = registry.components.get(component.component_id)
        allowed: list[EvidenceClassification] = (
            list(registered.evidence_classifications)
            if registered and registered.evidence_classifications
            else ["insufficient_evidence"]
        )
        policy = component.evidence_policy or EvidencePolicy(
            required=True,
            allowed_classifications=allowed,
        )
        components.append(
            ComponentInstance(
                instance_id=component.instance_id,
                component_id=component.component_id,
                component_version=component.component_version,
                metric_id=component.metric_id,
                parameters=parameters,
                position=component.position,
                required_capabilities=required,
                evidence_policy=policy,
            )
        )
    filters = [
        SharedFilter(
            filter_id=filter_.filter_id,
            kind=filter_.kind,
            label=filter_.label,
            default=filter_.default,
            component_scope=list(filter_.component_scope),
        )
        for filter_ in workspace.shared_filters
    ]
    interactions = [
        InteractionSpec(
            interaction_id=f"{filter_.filter_id}-requery",
            source_filter_id=filter_.filter_id,
            event="filter.changed",
            targets=list(filter_.component_scope),
            action="requery",
        )
        for filter_ in workspace.shared_filters
    ]
    return WorkspaceSpec(
        schema_version=1,
        workspace=WorkspaceMeta(
            id=None,
            title=workspace.title,
            description=workspace.description,
            game=workspace.game,
            revision=1,
            origin=Origin(kind="ai_generated", template_id=None),
        ),
        data_requirements=DataRequirements(
            capabilities=sorted(capabilities),
            metrics=sorted(metric_ids),
            coverage_policy="require_all",
        ),
        layout=Layout(columns=12, row_height=24, gap=16),
        components=components,
        shared_filters=filters,
        interactions=interactions,
        evidence_references=[],
        scenarios=[],
    )


def sanitize_base_workspace(spec: WorkspaceSpec) -> dict[str, Any]:
    """Only approved analytical configuration leaves the server for revision.

    Titles, descriptions, instance IDs, layout, evidence policies, scenarios, filter defaults,
    and labels are intentionally excluded. The model receives only registered component/metric
    identifiers, bounded parameter values, and filter kinds/scopes.
    """
    allowed_parameters = set(StudioComponentParameters.model_fields)
    components = []
    for component in spec.components:
        parameters = {
            key: value
            for key, value in component.parameters.items()
            if key in allowed_parameters and isinstance(value, str | int | bool | list)
        }
        components.append(
            {
                "component_id": component.component_id,
                "component_version": component.component_version,
                "metric_id": component.metric_id,
                "parameters": parameters,
            }
        )
    filters = [
        {
            "kind": filter_.kind,
            "component_scope": list(filter_.component_scope),
        }
        for filter_ in spec.shared_filters
    ]
    return {"game": spec.workspace.game, "components": components, "shared_filters": filters}


class StudioService:
    def __init__(
        self,
        *,
        registry: Registry,
        provider: StudioProvider,
        data_mode: DataMode = "synthetic",
        max_intent_chars: int = _MAX_INTENT_CHARS,
        max_output_bytes: int = _MAX_OUTPUT_BYTES,
        max_output_tokens: int = _MAX_OUTPUT_TOKENS,
        timeout_seconds: float = _TIMEOUT_SECONDS,
        max_requests_per_session: int = 20,
        max_tokens_per_session: int = 50000,
    ) -> None:
        self.registry = registry
        self.provider = provider
        self.data_mode = data_mode
        self.max_intent_chars = max_intent_chars
        self.max_output_bytes = max_output_bytes
        self.max_output_tokens = max_output_tokens
        self.timeout_seconds = timeout_seconds
        self.max_requests_per_session = max_requests_per_session
        self.max_tokens_per_session = max_tokens_per_session
        self.manifest = build_manifest(registry, data_mode)
        self.manifest_version = manifest_version(self.manifest)
        self._manifest_json = manifest_json(self.manifest)
        self._usage = _UsageTotals()
        self._sessions: dict[str, _UsageTotals] = {}

    @classmethod
    def from_settings(cls, settings: Any, registry: Registry) -> StudioService:
        provider: Any
        if settings.ai_provider == "disabled":
            provider = DisabledStudioProvider()
        elif settings.ai_provider == "test":
            from matchbraid.studio.testing import DeterministicStudioProvider

            provider = DeterministicStudioProvider()
        elif settings.ai_provider == "openai":
            provider = OpenAIProvider(
                api_key=settings.ai_api_key.get_secret_value(),
                model=settings.ai_model,
                timeout_seconds=settings.ai_timeout_seconds,
                max_output_tokens=settings.ai_max_output_tokens,
                max_output_bytes=settings.ai_max_output_bytes,
            )
        else:
            provider = DisabledStudioProvider()
        return cls(
            registry=registry,
            provider=provider,
            data_mode=settings.data_mode,
            max_intent_chars=settings.ai_max_intent_chars,
            max_output_bytes=settings.ai_max_output_bytes,
            max_output_tokens=settings.ai_max_output_tokens,
            timeout_seconds=settings.ai_timeout_seconds,
            max_requests_per_session=settings.ai_session_max_requests,
            max_tokens_per_session=settings.ai_session_max_tokens,
        )

    def status(self, session_id: str | None = None) -> StudioStatus:
        provider_type: Literal["disabled", "simulation", "live"] = (
            "disabled"
            if not self.provider.enabled
            else "simulation"
            if self.provider.name == "deterministic-test"
            else "live"
        )
        session = self._sessions.get(session_id) if session_id else None
        return StudioStatus(
            enabled=self.provider.enabled,
            provider=self.provider.name,
            provider_type=provider_type,
            model=self.provider.model,
            reason=(
                "simulation_test_provider"
                if provider_type == "simulation"
                else "configured"
                if self.provider.enabled
                else "runtime_ai_disabled_by_default"
            ),
            manifest_version=self.manifest_version,
            limits=StudioLimits(
                max_intent_chars=self.max_intent_chars,
                max_output_bytes=self.max_output_bytes,
                timeout_seconds=self.timeout_seconds,
                max_output_tokens=self.max_output_tokens,
                max_requests_per_session=self.max_requests_per_session,
                max_tokens_per_session=self.max_tokens_per_session,
            ),
            usage=StudioUsageTotals(
                request_count=self._usage.request_count,
                prompt_tokens=self._usage.prompt_tokens,
                completion_tokens=self._usage.completion_tokens,
            ),
            session_usage=(
                StudioUsageTotals(
                    request_count=session.request_count,
                    prompt_tokens=session.prompt_tokens,
                    completion_tokens=session.completion_tokens,
                )
                if session
                else None
            ),
            privacy_notice=PRIVACY_NOTICE,
        )

    def generate(
        self,
        *,
        intent: str,
        game: GameId,
        session_id: str,
        base_spec: WorkspaceSpec | None,
    ) -> StudioGenerationResult:
        if not self.provider.enabled:
            from matchbraid.studio.providers import StudioDisabledError

            raise StudioDisabledError()
        if len(intent) > self.max_intent_chars:
            raise StudioIntentTooLargeError()
        session = self._sessions.get(session_id)
        if session is None:
            if len(self._sessions) >= 256:
                self._sessions.pop(next(iter(self._sessions)))
            session = _UsageTotals()
            self._sessions[session_id] = session
        if (
            session.request_count >= self.max_requests_per_session
            or session.prompt_tokens + session.completion_tokens >= self.max_tokens_per_session
        ):
            raise StudioSessionLimitError()
        session.request_count += 1
        base_workspace = sanitize_base_workspace(base_spec) if base_spec is not None else None
        if base_workspace is not None:
            base_workspace["game"] = game
        request = ProviderRequest(
            intent=intent,
            game=game,
            manifest=self.manifest,
            base_workspace=base_workspace,
            response_schema=_strict_schema(StudioModelResponse.model_json_schema()),
        )
        result = self.provider.generate(request)
        self._usage.request_count += 1
        self._usage.prompt_tokens += result.usage.prompt_tokens or 0
        self._usage.completion_tokens += result.usage.completion_tokens or 0
        session.prompt_tokens += result.usage.prompt_tokens or 0
        session.completion_tokens += result.usage.completion_tokens or 0
        response = result.response
        if response.status == "unsupported":
            return StudioGenerationResult(
                status="unsupported",
                candidate=None,
                validation=None,
                unsupported_reasons=response.unsupported_reasons,
                provider=result.provider,
                model=result.model,
                game=game,
                manifest_version=self.manifest_version,
                usage=result.usage,
                warnings=[],
                privacy_notice=PRIVACY_NOTICE,
            )
        if response.workspace is None:
            raise StudioMalformedOutputError()
        candidate = build_candidate(response.workspace, self.registry)
        if candidate.workspace.game != game:
            raise StudioGameMismatchError()
        validation, parsed = validate_workspace(
            candidate.model_dump(mode="json"), self.registry, data_mode=self.data_mode
        )
        if parsed is not None:
            candidate = parsed
        status: Literal["candidate", "invalid", "unsupported"]
        if validation.status == "invalid":
            status = "invalid"
            reasons = []
        elif validation.status == "unavailable":
            status = "unsupported"
            reasons = [
                StudioUnsupportedReason(
                    code="capability_unavailable",
                    message=issue.message[:240],
                    missing_capability=(
                        issue.reference_id if issue.reference_id and issue.reference_id.startswith("CAP-") else None
                    ),
                )
                for issue in validation.issues
            ] or [
                StudioUnsupportedReason(
                    code="capability_unavailable",
                    message="The requested capability is not available in the active data mode.",
                )
            ]
        else:
            status = "candidate"
            reasons = []
        return StudioGenerationResult(
            status=status,
            candidate=candidate,
            validation=validation,
            unsupported_reasons=reasons,
            provider=result.provider,
            model=result.model,
            game=game,
            manifest_version=self.manifest_version,
            usage=result.usage,
            warnings=["Save the candidate through the normal workspace flow to run queries."],
            privacy_notice=PRIVACY_NOTICE,
        )
