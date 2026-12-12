from __future__ import annotations

import io
import json
from typing import Any
from unittest.mock import patch

import pytest

from matchbraid.registries import default_registry
from matchbraid.studio.providers import (
    OPENAI_CHAT_COMPLETIONS,
    OpenAIProvider,
    ProviderRequest,
    StudioGameMismatchError,
    StudioIntentTooLargeError,
    StudioMalformedOutputError,
    StudioProviderUnavailableError,
    StudioQuotaExceededError,
    StudioSessionLimitError,
    StudioTimeoutError,
)
from matchbraid.studio.service import StudioService
from matchbraid.studio.testing import DeterministicStudioProvider
from matchbraid.workspaces.predefined import load_predefined_tools
from matchbraid.workspaces.spec import DraftScenario, ScenarioGame


def _service() -> tuple[StudioService, DeterministicStudioProvider]:
    provider = DeterministicStudioProvider()
    return StudioService(registry=default_registry(), provider=provider), provider


def test_manifest_is_public_registry_data_only() -> None:
    service, _ = _service()
    manifest = service.manifest
    metric_ids = {metric["metric_id"] for metric in manifest["metrics"]}
    assert "lol.metadata.observed-champion-usage.v1" in metric_ids
    assert manifest["data_mode"] == "synthetic"
    assert manifest["real_grid_enabled"] is False
    serialized = json.dumps(manifest, sort_keys=True)
    assert "syn-aurora" not in serialized
    assert "synthetic://" not in serialized
    assert service.manifest_version.startswith("sha256:")
    assert service.manifest_version == service.manifest_version


def test_generation_produces_a_validated_usage_workspace() -> None:
    service, _ = _service()
    result = service.generate(
        intent="Create a champion usage workspace with chart, table and filters",
        game="lol",
        session_id="a" * 32,
        base_spec=None,
    )
    assert result.status == "candidate"
    assert result.validation is not None
    assert result.validation.status == "ready"
    assert result.candidate is not None
    assert result.candidate.workspace.origin.kind == "ai_generated"
    assert {component.component_id for component in result.candidate.components} == {
        "chart.distribution",
        "table.data",
    }
    assert {filter_.kind for filter_ in result.candidate.shared_filters} == {"team", "patch"}
    assert result.usage.total_tokens == 200
    assert result.game == "lol"
    assert service.status().usage.request_count == 1
    assert service.status().usage.prompt_tokens == 120


def test_revision_uses_base_configuration_and_changes_requested_parameter() -> None:
    service, _ = _service()
    base = load_predefined_tools(default_registry())["lol-metadata-usage-explorer"].spec
    result = service.generate(
        intent="Revise the table to ascending order",
        game="lol",
        session_id="a" * 32,
        base_spec=base,
    )
    assert result.status == "candidate"
    assert result.candidate is not None
    table = next(item for item in result.candidate.components if item.component_id == "table.data")
    assert table.parameters["sort"] == "count_asc"
    assert result.candidate.workspace.origin.kind == "ai_generated"


def test_unsupported_and_failure_modes_are_explicit() -> None:
    service, _ = _service()
    unsupported = service.generate(
        intent="Show historical bans and draft order",
        game="lol",
        session_id="a" * 32,
        base_spec=None,
    )
    assert unsupported.status == "unsupported"
    assert unsupported.candidate is None
    assert unsupported.unsupported_reasons[0].code == "historical_bans_unavailable"

    for intent, error_type in (
        ("malformed output please", StudioMalformedOutputError),
        ("provider failure please", StudioProviderUnavailableError),
        ("timeout please", StudioTimeoutError),
        ("quota please", StudioQuotaExceededError),
    ):
        with pytest.raises(error_type):
            service.generate(intent=intent, game="lol", session_id="a" * 32, base_spec=None)


def test_configured_intent_limit_is_enforced() -> None:
    service = StudioService(
        registry=default_registry(),
        provider=DeterministicStudioProvider(),
        max_intent_chars=12,
    )
    with pytest.raises(StudioIntentTooLargeError):
        service.generate(
            intent="This request is longer than twelve characters",
            game="lol",
            session_id="a" * 32,
            base_spec=None,
        )


def test_invalid_candidate_is_returned_for_server_side_findings() -> None:
    service, _ = _service()
    result = service.generate(
        intent="Produce an invalid candidate",
        game="lol",
        session_id="a" * 32,
        base_spec=None,
    )
    assert result.status == "invalid"
    assert result.validation is not None
    assert result.validation.status == "invalid"
    assert result.validation.issues


def test_provider_request_excludes_scenarios_and_restricted_sentinels() -> None:
    service, provider = _service()
    base = load_predefined_tools(default_registry())["lol-metadata-usage-explorer"].spec
    sentinel = "PRIVATE-COACH-SCENARIO-SENTINEL"
    scenario = DraftScenario(
        scenario_id="baseline",
        name=sentinel,
        rules_profile_id="lol-fst-2025-fearless-v1",
        champion_catalog_version="synthetic-fearless-champions-v1",
        best_of=1,
        team_ids=["coach-team-a", "coach-team-b"],
        games=[
            ScenarioGame(
                game_id="game-1",
                game_number=1,
                status="hypothetical",
                blue_team_id="coach-team-a",
                red_team_id="coach-team-b",
                selections=[],
            )
        ],
        pools=[],
    )
    base = base.model_copy(update={"scenarios": [scenario]})
    service.generate(intent="Revise the workspace", game="lol", session_id="a" * 32, base_spec=base)
    request = provider.last_request
    assert request is not None
    serialized = json.dumps(request.base_workspace, sort_keys=True)
    assert sentinel not in serialized
    assert "scenarios" not in (request.base_workspace or {})
    assert "syn-aurora" not in json.dumps(request.manifest, sort_keys=True)


def test_session_request_limit_is_enforced_per_session() -> None:
    service = StudioService(
        registry=default_registry(),
        provider=DeterministicStudioProvider(),
        max_requests_per_session=1,
        max_tokens_per_session=1000,
    )
    service.generate(
        intent="Create a champion usage workspace",
        game="lol",
        session_id="b" * 32,
        base_spec=None,
    )
    with pytest.raises(StudioSessionLimitError):
        service.generate(
            intent="Create another champion usage workspace",
            game="lol",
            session_id="b" * 32,
            base_spec=None,
        )
    other = service.generate(
        intent="Create a champion usage workspace",
        game="lol",
        session_id="c" * 32,
        base_spec=None,
    )
    assert other.status == "candidate"


def test_candidate_game_must_match_selected_game() -> None:
    service, _ = _service()
    with pytest.raises(StudioGameMismatchError):
        service.generate(
            intent="wrong game candidate",
            game="lol",
            session_id="d" * 32,
            base_spec=None,
        )


def test_openai_provider_uses_structured_output_and_keeps_key_out_of_payload() -> None:
    captured: dict[str, Any] = {}
    response_body = json.dumps(
        {
            "choices": [
                {
                    "message": {
                        "content": json.dumps({"status": "unsupported", "unsupported_reasons": [], "workspace": None})
                    }
                }
            ],
            "usage": {"prompt_tokens": 11, "completion_tokens": 7, "total_tokens": 18},
        }
    ).encode("utf-8")

    class FakeResponse(io.BytesIO):
        def __enter__(self) -> FakeResponse:
            return self

        def __exit__(self, *args: object) -> None:
            self.close()

    def fake_urlopen(request: Any, timeout: float) -> FakeResponse:
        captured["url"] = request.full_url
        captured["headers"] = dict(request.header_items())
        captured["body"] = request.data
        captured["timeout"] = timeout
        return FakeResponse(response_body)

    provider = OpenAIProvider(
        api_key="sk-test-secret-key",
        model="gpt-4o-mini",
        timeout_seconds=12,
        max_output_tokens=512,
        max_output_bytes=65536,
    )
    request = ProviderRequest(
        intent="Create a usage workspace",
        game="lol",
        manifest={"metrics": []},
        base_workspace=None,
        response_schema={"type": "object", "properties": {}},
    )
    with patch("matchbraid.studio.providers.urlopen", fake_urlopen):
        result = provider.generate(request)
    assert captured["url"] == OPENAI_CHAT_COMPLETIONS
    assert captured["headers"]["Authorization"] == "Bearer sk-test-secret-key"
    assert b"sk-test-secret-key" not in captured["body"]
    payload = json.loads(captured["body"])
    assert payload["response_format"]["type"] == "json_schema"
    user_content = json.loads(payload["messages"][1]["content"])
    assert user_content["game"] == "lol"
    assert result.usage.total_tokens == 18
