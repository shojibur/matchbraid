from __future__ import annotations

from typing import Any

from fastapi.testclient import TestClient

from matchbraid.registries import default_registry
from matchbraid.studio.providers import DisabledStudioProvider
from matchbraid.studio.service import StudioService
from matchbraid.studio.testing import DeterministicStudioProvider


def _success(response: Any, status: int = 200) -> Any:
    assert response.status_code == status, response.text
    body = response.json()
    assert set(body) == {"data", "meta"}
    return body["data"]


def _install_deterministic(client: TestClient) -> DeterministicStudioProvider:
    provider = DeterministicStudioProvider()
    client.app.state.studio_service = StudioService(  # type: ignore[attr-defined]
        registry=default_registry(), provider=provider
    )
    return provider


def test_studio_is_disabled_by_default_and_exposes_public_manifest(client: TestClient) -> None:
    status = _success(client.get("/api/v1/studio/status"))
    assert status["enabled"] is False
    assert status["provider"] == "disabled"
    assert status["model"] is None
    assert status["limits"]["max_intent_chars"] == 4000
    manifest = _success(client.get("/api/v1/studio/manifest"))
    assert manifest["data_mode"] == "synthetic"
    assert manifest["real_grid_enabled"] is False
    assert {metric["metric_id"] for metric in manifest["metrics"]} >= {
        "lol.draft.observed-counts.v1",
        "lol.metadata.observed-champion-usage.v1",
    }
    error = client.post(
        "/api/v1/studio/generate",
        json={"intent": "Create a champion usage workspace", "game": "lol", "session_id": "a" * 32},
    )
    assert error.status_code == 503
    assert error.json()["error"]["code"] == "STUDIO_DISABLED"


def test_generate_validate_save_and_reopen_with_ai_disabled(client: TestClient) -> None:
    _install_deterministic(client)
    generated = _success(
        client.post(
            "/api/v1/studio/generate",
            json={
                "intent": "Create a champion usage workspace with chart, table and filters",
                "game": "lol",
                "session_id": "a" * 32,
            },
        )
    )
    assert generated["status"] == "candidate"
    assert generated["provider"] == "deterministic-test"
    assert generated["usage"]["total_tokens"] == 200
    assert generated["validation"]["status"] == "ready"
    candidate = generated["candidate"]
    assert candidate["workspace"]["origin"]["kind"] == "ai_generated"
    assert candidate["workspace"]["id"] is None

    created = _success(client.post("/api/v1/workspaces", json=candidate), 201)
    assert created["validation"]["status"] == "ready"
    assert created["spec"]["workspace"]["origin"]["kind"] == "ai_generated"

    client.app.state.studio_service = StudioService(  # type: ignore[attr-defined]
        registry=default_registry(), provider=DisabledStudioProvider()
    )
    reopened = _success(client.get(f"/api/v1/workspaces/{created['id']}"))
    assert reopened["spec"]["workspace"]["title"] == candidate["workspace"]["title"]
    query = _success(
        client.post(
            "/api/v1/queries",
            json={
                "workspace_id": created["id"],
                "revision": created["revision"],
                "spec_digest": created["content_digest"],
                "instance_id": "usage-chart",
                "filters": {},
            },
        )
    )
    assert query["result"]["kind"] == "lol.metadata.observed-champion-usage"
    assert query["result"]["rows"]
    assert query["result"]["sample"]["eligible_game_count"] > 0

    status = _success(client.get("/api/v1/studio/status"))
    assert status["enabled"] is False
    assert status["usage"]["request_count"] == 0


def test_revision_unsupported_and_invalid_candidates_are_distinct(client: TestClient) -> None:
    _install_deterministic(client)
    generated = _success(
        client.post(
            "/api/v1/studio/generate",
            json={"intent": "Create a champion usage workspace", "game": "lol", "session_id": "a" * 32},
        )
    )
    revised = _success(
        client.post(
            "/api/v1/studio/generate",
            json={
                "intent": "Revise the table to ascending order",
                "game": "lol",
                "session_id": "a" * 32,
                "base_spec": generated["candidate"],
            },
        )
    )
    table = next(
        component for component in revised["candidate"]["components"] if component["component_id"] == "table.data"
    )
    assert table["parameters"]["sort"] == "count_asc"
    assert revised["candidate"]["workspace"]["origin"]["kind"] == "ai_generated"

    unsupported = _success(
        client.post(
            "/api/v1/studio/generate",
            json={"intent": "Show historical bans and draft order", "game": "lol", "session_id": "a" * 32},
        )
    )
    assert unsupported["status"] == "unsupported"
    assert unsupported["candidate"] is None
    assert unsupported["unsupported_reasons"][0]["code"] == "historical_bans_unavailable"

    invalid = _success(
        client.post(
            "/api/v1/studio/generate",
            json={"intent": "Produce an invalid candidate", "game": "lol", "session_id": "a" * 32},
        )
    )
    assert invalid["status"] == "invalid"
    assert invalid["validation"]["status"] == "invalid"
    assert invalid["validation"]["issues"]


def test_session_limits_and_game_mismatch_are_enforced(client: TestClient) -> None:
    provider = DeterministicStudioProvider()
    client.app.state.studio_service = StudioService(  # type: ignore[attr-defined]
        registry=default_registry(),
        provider=provider,
        max_requests_per_session=1,
        max_tokens_per_session=1000,
    )
    first = _success(
        client.post(
            "/api/v1/studio/generate",
            json={
                "intent": "Create a champion usage workspace",
                "game": "lol",
                "session_id": "a" * 32,
            },
        )
    )
    assert first["status"] == "candidate"
    limited = client.post(
        "/api/v1/studio/generate",
        json={
            "intent": "Create another champion usage workspace",
            "game": "lol",
            "session_id": "a" * 32,
        },
    )
    assert limited.status_code == 429
    assert limited.json()["error"]["code"] == "STUDIO_SESSION_LIMIT_EXCEEDED"
    other = _success(
        client.post(
            "/api/v1/studio/generate",
            json={
                "intent": "Create another champion usage workspace",
                "game": "lol",
                "session_id": "b" * 32,
            },
        )
    )
    assert other["status"] == "candidate"

    mismatch = client.post(
        "/api/v1/studio/generate",
        json={
            "intent": "wrong game candidate",
            "game": "lol",
            "session_id": "c" * 32,
        },
    )
    assert mismatch.status_code == 422
    assert mismatch.json()["error"]["code"] == "STUDIO_GAME_MISMATCH"


def test_status_reports_simulation_label_and_session_usage(client: TestClient) -> None:
    _install_deterministic(client)
    status = _success(client.get("/api/v1/studio/status", params={"session_id": "d" * 32}))
    assert status["provider_type"] == "simulation"
    assert status["privacy_notice"]
    assert status["session_usage"] is None
    _success(
        client.post(
            "/api/v1/studio/generate",
            json={
                "intent": "Create a champion usage workspace",
                "game": "lol",
                "session_id": "d" * 32,
            },
        )
    )
    status = _success(client.get("/api/v1/studio/status", params={"session_id": "d" * 32}))
    assert status["session_usage"]["request_count"] == 1
    assert status["session_usage"]["prompt_tokens"] == 120


def test_provider_failures_have_distinct_safe_errors(client: TestClient) -> None:
    _install_deterministic(client)
    cases = {
        "malformed output please": "STUDIO_OUTPUT_INVALID",
        "provider failure please": "STUDIO_PROVIDER_UNAVAILABLE",
        "timeout please": "STUDIO_PROVIDER_TIMEOUT",
        "quota please": "STUDIO_QUOTA_EXCEEDED",
    }
    for intent, code in cases.items():
        response = client.post(
            "/api/v1/studio/generate", json={"intent": intent, "game": "lol", "session_id": "a" * 32}
        )
        assert response.status_code in {422, 503}
        body = response.json()
        assert body["error"]["code"] == code
        assert "prompt" not in body["error"]["message"].lower()


def test_invalid_base_workspace_is_rejected(client: TestClient) -> None:
    _install_deterministic(client)
    generated = _success(
        client.post(
            "/api/v1/studio/generate",
            json={"intent": "Create a champion usage workspace", "game": "lol", "session_id": "a" * 32},
        )
    )
    base = generated["candidate"]
    base["components"][0]["metric_id"] = "lol.unknown.metric.v1"
    response = client.post(
        "/api/v1/studio/generate",
        json={
            "intent": "Revise the workspace",
            "game": "lol",
            "session_id": "a" * 32,
            "base_spec": base,
        },
    )
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "STUDIO_BASE_INVALID"
