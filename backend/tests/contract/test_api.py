from __future__ import annotations

import json
from collections.abc import Callable
from typing import Any

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from matchbraid.config import Settings
from matchbraid.main import create_app, openapi_document

Example = Callable[[str], dict[str, Any]]


def assert_success(response: Any, status: int = 200) -> Any:
    assert response.status_code == status, response.text
    body = response.json()
    assert set(body) == {"data", "meta"}
    assert body["meta"]["request_id"] == response.headers["x-request-id"]
    return body["data"]


def assert_error(response: Any, status: int, code: str) -> dict[str, Any]:
    assert response.status_code == status, response.text
    body = response.json()
    assert set(body) == {"error", "meta"}
    assert set(body["error"]) == {"code", "message", "retryable", "field_path", "issues"}
    assert body["error"]["code"] == code
    assert body["meta"]["request_id"] == response.headers["x-request-id"]
    error: dict[str, Any] = body["error"]
    return error


def test_health_readiness_and_system_status(client: TestClient) -> None:
    assert assert_success(client.get("/api/v1/health")) == {"status": "ok"}
    ready = assert_success(client.get("/api/v1/ready"))
    assert ready == {"status": "ready", "database": "ok", "migration_revision": "0004"}

    status = assert_success(client.get("/api/v1/system/status"))
    assert status["data_mode"] == "synthetic"
    assert status["synthetic_mode"]["status"] == "enabled"
    assert status["grid_mode"] == {"status": "disabled", "reason": "real_data_validation_gate_not_passed"}
    assert status["runtime_ai"]["status"] == "disabled"


def test_request_id_is_propagated_only_when_safe(client: TestClient) -> None:
    response = client.get("/api/v1/health", headers={"X-Request-ID": "client-request-0001"})
    assert response.headers["x-request-id"] == "client-request-0001"
    response = client.get("/api/v1/health", headers={"X-Request-ID": "<script>"})
    assert response.headers["x-request-id"] != "<script>"


@pytest.mark.parametrize("host", ["evil.example", "localhost.evil.example", "127.0.0.1.evil.example", "localhost:bad"])
def test_untrusted_or_malformed_host_is_rejected(client: TestClient, host: str) -> None:
    assert_error(client.get("/api/v1/health", headers={"Host": host}), 400, "HOST_NOT_ALLOWED")


@pytest.mark.parametrize("host", ["localhost", "localhost:5173", "127.0.0.1:8000", "[::1]", "[::1]:5173"])
def test_loopback_hosts_are_allowed(client: TestClient, host: str) -> None:
    assert assert_success(client.get("/api/v1/health", headers={"Host": host})) == {"status": "ok"}


def test_unsafe_cross_origin_requests_are_rejected_without_state_changes(client: TestClient, example: Example) -> None:
    assert_error(
        client.post(
            "/api/v1/workspaces",
            json=example("lol_pick_ban_explorer"),
            headers={"Origin": "http://attacker.example"},
        ),
        403,
        "ORIGIN_NOT_ALLOWED",
    )
    assert assert_success(client.get("/api/v1/workspaces"))["items"] == []

    created = assert_success(client.post("/api/v1/workspaces", json=example("lol_pick_ban_explorer")), 201)
    workspace_id = created["id"]
    changed = example("lol_pick_ban_explorer")
    changed["workspace"]["title"] = "Must not be saved"
    assert_error(
        client.put(
            f"/api/v1/workspaces/{workspace_id}",
            params={"expected_revision": 1},
            json=changed,
            headers={"Origin": "http://attacker.example"},
        ),
        403,
        "ORIGIN_NOT_ALLOWED",
    )
    assert_error(
        client.delete(f"/api/v1/workspaces/{workspace_id}", headers={"Origin": "http://attacker.example"}),
        403,
        "ORIGIN_NOT_ALLOWED",
    )
    assert_error(
        client.patch(
            f"/api/v1/workspaces/{workspace_id}",
            json=changed,
            headers={"Origin": "http://attacker.example"},
        ),
        403,
        "ORIGIN_NOT_ALLOWED",
    )
    reopened = assert_success(client.get(f"/api/v1/workspaces/{workspace_id}"))
    assert reopened["spec"]["workspace"]["title"] != "Must not be saved"


def test_loopback_origins_and_non_browser_requests_are_allowed(client: TestClient, example: Example) -> None:
    same_origin = client.post(
        "/api/v1/workspaces",
        json=example("lol_pick_ban_explorer"),
        headers={"Origin": "http://127.0.0.1"},
    )
    assert_success(same_origin, 201)
    configured_vite_origin = client.post(
        "/api/v1/workspaces",
        json=example("fearless_draft"),
        headers={"Origin": "http://localhost:5173"},
    )
    assert_success(configured_vite_origin, 201)
    assert_success(client.post("/api/v1/workspaces", json=example("valorant_map_performance")), 201)


def test_cross_site_fetch_without_origin_is_rejected(client: TestClient) -> None:
    assert_error(
        client.post("/api/v1/workspaces/validate", json={}, headers={"Sec-Fetch-Site": "cross-site"}),
        403,
        "ORIGIN_NOT_ALLOWED",
    )


def test_foreign_origin_get_is_served_without_cors_permission(client: TestClient) -> None:
    response = client.get("/api/v1/health", headers={"Origin": "http://attacker.example"})
    assert response.status_code == 200
    assert "access-control-allow-origin" not in response.headers


def test_games_and_dataset_status_report_only_the_implemented_synthetic_dataset(client: TestClient) -> None:
    games = assert_success(client.get("/api/v1/games"))
    assert [game["game_id"] for game in games] == ["lol", "valorant"]

    statuses = {item["game"]: item for item in assert_success(client.get("/api/v1/datasets/status"))}
    assert set(statuses) == {"lol", "valorant"}
    for item in statuses.values():
        assert item["data_mode"] == "synthetic"
        assert item["grid_mode"]["status"] == "disabled"
    # Both games have implemented synthetic slices, not complete coverage.
    assert statuses["lol"]["status"] == "partial"
    assert statuses["lol"]["dataset_version"] == "synthetic-lol-draft-v1"
    assert statuses["lol"]["capability_coverage"]["available"] == 18
    assert statuses["valorant"]["status"] == "partial"
    assert statuses["valorant"]["dataset_version"] == "synthetic-valorant-tactical-v1"
    assert statuses["valorant"]["capability_coverage"]["available"] == 11

    lol_only = assert_success(client.get("/api/v1/datasets/status", params={"game": "lol"}))
    assert [item["game"] for item in lol_only] == ["lol"]


def test_catalog_endpoints_do_not_fabricate_availability(client: TestClient) -> None:
    capabilities = assert_success(client.get("/api/v1/capabilities"))
    assert len(capabilities) == 44
    available = {item["capability_id"] for item in capabilities if item["availability"]["synthetic"] == "available"}
    assert available == {
        "CAP-LOL-001",
        "CAP-LOL-002",
        "CAP-LOL-003",
        "CAP-LOL-004",
        "CAP-LOL-006",
        "CAP-LOL-007",
        "CAP-LOL-009",
        "CAP-LOL-010",
        "CAP-LOL-011",
        "CAP-LOL-012",
        "CAP-LOL-013",
        "CAP-LOL-022",
        "CAP-RULE-001",
        "CAP-RULE-002",
        "CAP-RULE-003",
        "CAP-RULE-004",
        "CAP-RULE-005",
        "CAP-RULE-007",
        "CAP-VAL-001",
        "CAP-VAL-002",
        "CAP-VAL-003",
        "CAP-VAL-004",
        "CAP-VAL-005",
        "CAP-VAL-006",
        "CAP-VAL-007",
        "CAP-VAL-008",
        "CAP-VAL-009",
        "CAP-VAL-011",
        "CAP-VAL-013",
    }
    assert all(item["availability"]["grid"] in {"unverified", "unsupported"} for item in capabilities)
    lol = assert_success(client.get("/api/v1/capabilities", params={"game": "lol"}))
    assert all(item["game"] == "lol" for item in lol)

    metrics = assert_success(client.get("/api/v1/metrics"))
    assert {item["metric_id"] for item in metrics} == {
        "lol.draft.observed-counts.v1",
        "lol.metadata.observed-champion-usage.v1",
        "lol.player.champion-pool.v1",
        "lol.team.compositions.v1",
        "lol.opponent.performance.v1",
        "lol.side.performance.v1",
        "lol.patch.intelligence.v1",
        "lol.champion-pool.overlap.v1",
        "val.map.outcome-counts.v1",
        "val.agent.composition.v1",
        "val.round.side-performance.v1",
        "val.opponent.performance.v1",
        "val.round.outcomes.v1",
        "val.first-elimination.v1",
        "val.economy.v1",
        "val.ability-casts.v1",
        "val.operator-events.v1",
    }
    synthetic = {item["metric_id"]: item["availability"]["synthetic"] for item in metrics}
    assert synthetic == {
        "lol.draft.observed-counts.v1": "available",
        "lol.metadata.observed-champion-usage.v1": "available",
        "lol.player.champion-pool.v1": "available",
        "lol.team.compositions.v1": "available",
        "lol.opponent.performance.v1": "available",
        "lol.side.performance.v1": "available",
        "lol.patch.intelligence.v1": "available",
        "lol.champion-pool.overlap.v1": "available",
        "val.map.outcome-counts.v1": "available",
        "val.agent.composition.v1": "available",
        "val.round.side-performance.v1": "available",
        "val.opponent.performance.v1": "available",
        "val.round.outcomes.v1": "available",
        "val.first-elimination.v1": "available",
        "val.economy.v1": "available",
        "val.ability-casts.v1": "available",
        "val.operator-events.v1": "available",
    }
    assert all(item["availability"]["grid"] == "unverified" for item in metrics)

    components = assert_success(client.get("/api/v1/components", params={"game": "valorant"}))
    assert "draft.selection-board" not in {item["component_id"] for item in components}
    assert all(item["parameter_schema"]["type"] == "object" for item in components)

    assert assert_success(client.get("/api/v1/filters", params={"game": "valorant"}))
    assert assert_success(client.get("/api/v1/interactions"))[0]["event"] == "filter.changed"


def test_unknown_game_is_a_typed_request_error(client: TestClient) -> None:
    error = assert_error(client.get("/api/v1/capabilities", params={"game": "chess"}), 422, "REQUEST_INVALID")
    assert error["field_path"] == "query.game"


def test_predefined_tools_use_the_shared_contract(client: TestClient) -> None:
    tools = assert_success(client.get("/api/v1/predefined-tools"))
    expected = {
        "lol-opponent-pick-ban-explorer": "ready",
        "fearless-draft-lab": "ready",
        "lol-metadata-usage-explorer": "ready",
        "lol-player-champion-pool": "ready",
        "lol-team-compositions": "ready",
        "lol-opponent-performance": "ready",
        "lol-side-performance": "ready",
        "lol-patch-intelligence": "ready",
        "lol-champion-pool-overlap": "ready",
        "lol-player-pool-overlap": "ready",
        "valorant-map-performance-review": "ready",
        "valorant-agent-composition": "ready",
        "valorant-round-side-performance": "ready",
        "valorant-opponent-performance": "ready",
        "valorant-round-outcomes": "ready",
        "valorant-first-elimination": "ready",
        "valorant-economy-context": "ready",
        "valorant-utility-explorer": "ready",
        "valorant-operator-profiler": "ready",
    }
    assert {tool["tool_id"]: tool["validation_status"] for tool in tools} == expected
    for tool in tools:
        assert tool["spec"]["workspace"]["origin"]["kind"] == "predefined_tool"
        validation = assert_success(client.post("/api/v1/workspaces/validate", json=tool["spec"]))
        assert validation["status"] == expected[tool["tool_id"]]


def test_validate_endpoint_distinguishes_invalid_from_unavailable(client: TestClient, example: Example) -> None:
    valid = assert_success(client.post("/api/v1/workspaces/validate", json=example("fearless_draft")))
    assert valid["status"] == "ready"
    assert valid["spec_digest"].startswith("sha256:")

    broken = example("fearless_draft")
    broken["components"][0]["component_id"] = "draft.unregistered"
    invalid = assert_success(client.post("/api/v1/workspaces/validate", json=broken))
    assert invalid["status"] == "invalid"
    assert invalid["spec_digest"] is None
    assert invalid["issues"][0]["code"] == "COMPONENT_UNKNOWN"
    assert invalid["issues"][0]["field_path"] == "components[0].component_id"


def test_validate_rejects_malformed_and_oversized_bodies(client: TestClient) -> None:
    assert_error(
        client.post("/api/v1/workspaces/validate", content=b"{not json", headers={"content-type": "application/json"}),
        400,
        "REQUEST_INVALID",
    )
    big = json.dumps({"schema_version": 1, "padding": "x" * 70000})
    assert_error(
        client.post("/api/v1/workspaces/validate", content=big, headers={"content-type": "application/json"}),
        413,
        "REQUEST_TOO_LARGE",
    )


def test_validate_does_not_persist(client: TestClient, example: Example) -> None:
    client.post("/api/v1/workspaces/validate", json=example("lol_pick_ban_explorer"))
    assert assert_success(client.get("/api/v1/workspaces"))["items"] == []


def test_workspace_crud_with_optimistic_revisions(client: TestClient, example: Example) -> None:
    created = assert_success(client.post("/api/v1/workspaces", json=example("lol_pick_ban_explorer")), 201)
    workspace_id = created["id"]
    assert created["revision"] == 1
    assert created["spec"]["workspace"]["id"] == workspace_id
    assert created["validation"]["status"] == "ready"
    assert created["content_digest"] == created["validation"]["spec_digest"]

    opened = assert_success(client.get(f"/api/v1/workspaces/{workspace_id}"))
    assert opened["spec"] == created["spec"]

    unchanged = assert_success(
        client.put(f"/api/v1/workspaces/{workspace_id}", params={"expected_revision": 1}, json=opened["spec"])
    )
    assert unchanged["revision"] == 1

    edited = opened["spec"]
    edited["workspace"]["title"] = "Synthetic Opponent Review"
    updated = assert_success(
        client.put(f"/api/v1/workspaces/{workspace_id}", params={"expected_revision": 1}, json=edited)
    )
    assert updated["revision"] == 2
    assert updated["spec"]["workspace"]["revision"] == 2

    stale = client.put(f"/api/v1/workspaces/{workspace_id}", params={"expected_revision": 1}, json=edited)
    assert_error(stale, 409, "REVISION_CONFLICT")

    listing = assert_success(client.get("/api/v1/workspaces", params={"q": "opponent review"}))
    assert [item["id"] for item in listing["items"]] == [workspace_id]
    assert listing["items"][0]["validation_status"] == "ready"

    deleted = assert_success(client.delete(f"/api/v1/workspaces/{workspace_id}"))
    assert deleted == {"id": workspace_id, "deleted": True}
    assert_error(client.get(f"/api/v1/workspaces/{workspace_id}"), 404, "WORKSPACE_NOT_FOUND")
    assert_error(client.delete(f"/api/v1/workspaces/{workspace_id}"), 404, "WORKSPACE_NOT_FOUND")


def test_invalid_specs_are_not_saved(client: TestClient, example: Example) -> None:
    spec = example("lol_pick_ban_explorer")
    spec["layout"]["columns"] = 4
    error = assert_error(client.post("/api/v1/workspaces", json=spec), 422, "WORKSPACE_SPEC_INVALID")
    assert {issue["code"] for issue in error["issues"]} == {"LAYOUT_OUT_OF_BOUNDS"}
    assert assert_success(client.get("/api/v1/workspaces"))["items"] == []


def test_workspace_list_pagination_and_filters(client: TestClient, example: Example) -> None:
    for name in ("lol_pick_ban_explorer", "fearless_draft", "valorant_map_performance"):
        assert_success(client.post("/api/v1/workspaces", json=example(name)), 201)
    first = assert_success(client.get("/api/v1/workspaces", params={"page_size": 2}))
    assert len(first["items"]) == 2 and first["next_cursor"]
    second = assert_success(client.get("/api/v1/workspaces", params={"page_size": 2, "cursor": first["next_cursor"]}))
    assert len(second["items"]) == 1 and second["next_cursor"] is None
    all_ids = {item["id"] for item in first["items"] + second["items"]}
    assert len(all_ids) == 3

    valorant = assert_success(client.get("/api/v1/workspaces", params={"game": "valorant"}))
    assert [item["game"] for item in valorant["items"]] == ["valorant"]
    assert_error(client.get("/api/v1/workspaces", params={"cursor": "%%%"}), 422, "CURSOR_INVALID")
    assert_error(client.get("/api/v1/workspaces", params={"page_size": 500}), 422, "REQUEST_INVALID")


def test_like_wildcards_in_search_are_literal(client: TestClient, example: Example) -> None:
    assert_success(client.post("/api/v1/workspaces", json=example("lol_pick_ban_explorer")), 201)
    assert assert_success(client.get("/api/v1/workspaces", params={"q": "%"}))["items"] == []


def test_unknown_routes_and_malformed_ids_use_error_envelopes(client: TestClient) -> None:
    assert_error(client.get("/api/v1/raw-events"), 404, "NOT_FOUND")
    assert_error(client.get("/api/v1/workspaces/../../etc"), 404, "NOT_FOUND")
    assert_error(client.get("/api/v1/workspaces/not-a-workspace-id"), 404, "WORKSPACE_NOT_FOUND")
    assert_error(client.patch("/api/v1/workspaces/validate"), 405, "METHOD_NOT_ALLOWED")


def test_unhandled_errors_do_not_leak_details(settings: Settings) -> None:
    app: FastAPI = create_app(settings)

    @app.get("/api/v1/explode")
    def explode() -> None:
        raise RuntimeError("synthetic-secret-detail /private/path")

    with TestClient(app, base_url="http://127.0.0.1", raise_server_exceptions=False) as client:
        response = client.get("/api/v1/explode")
    assert_error(response, 500, "INTERNAL_ERROR")
    assert "synthetic-secret-detail" not in response.text
    assert "/private/path" not in response.text


def test_cors_allows_only_configured_loopback_origins(client: TestClient) -> None:
    allowed = client.get("/api/v1/health", headers={"Origin": "http://127.0.0.1:5173"})
    assert allowed.headers["access-control-allow-origin"] == "http://127.0.0.1:5173"
    denied = client.get("/api/v1/health", headers={"Origin": "https://example.com"})
    assert "access-control-allow-origin" not in denied.headers


def test_openapi_contract_exposes_only_registered_operations() -> None:
    document = openapi_document()
    paths = set(document["paths"])
    assert paths == {
        "/api/v1/health",
        "/api/v1/ready",
        "/api/v1/system/status",
        "/api/v1/games",
        "/api/v1/datasets/status",
        "/api/v1/capabilities",
        "/api/v1/metrics",
        "/api/v1/components",
        "/api/v1/filters",
        "/api/v1/interactions",
        "/api/v1/predefined-tools",
        "/api/v1/workspaces",
        "/api/v1/workspaces/validate",
        "/api/v1/workspaces/{workspace_id}",
        "/api/v1/filter-options",
        "/api/v1/queries",
        "/api/v1/evidence/{evidence_ref}",
        "/api/v1/draft-rules/profile",
        "/api/v1/draft-rules/catalog",
        "/api/v1/draft-rules/assess",
        "/api/v1/draft-rules/apply",
        "/api/v1/draft-rules/compare",
        "/api/v1/studio/status",
        "/api/v1/studio/manifest",
        "/api/v1/studio/generate",
        "/api/v1/match-preparations",
        "/api/v1/match-preparations/{session_id}",
        "/api/v1/match-preparations/{session_id}/brief",
        "/api/v1/match-preparations/{session_id}/findings",
        "/api/v1/match-preparations/{session_id}/findings/{finding_id}",
        "/api/v1/match-preparations/{session_id}/links/{link_id}",
        "/api/v1/match-preparations/{session_id}/workspaces/{workspace_id}",
        "/api/v1/drills",
        "/api/v1/drills/sources",
        "/api/v1/drills/sources/{source_type}/{source_id}",
        "/api/v1/drills/{drill_id}",
        "/api/v1/drills/{drill_id}/preview",
        "/api/v1/drills/{drill_id}/duplicate",
        "/api/v1/drills/{drill_id}/attempts",
        "/api/v1/drills/{drill_id}/reveal",
        "/api/v1/drills/{drill_id}/workspaces/{workspace_id}",
        "/api/v1/drills/{drill_id}/workspace-links/{link_id}",
        "/api/v1/drills/{drill_id}/preparations/{session_id}",
        "/api/v1/playbook",
        "/api/v1/playbook/maps",
        "/api/v1/playbook/{strategy_id}",
        "/api/v1/playbook/{strategy_id}/duplicate",
        "/api/v1/playbook/{strategy_id}/archive",
        "/api/v1/playbook/{strategy_id}/workspaces/{workspace_id}",
        "/api/v1/playbook/{strategy_id}/workspace-links/{link_id}",
        "/api/v1/playbook/{strategy_id}/findings/{finding_id}",
        "/api/v1/playbook/{strategy_id}/drills/{drill_id}",
        "/api/v1/playbook/{strategy_id}/preparations/{session_id}",
    }
    for path in ("/api/v1/workspaces", "/api/v1/workspaces/validate"):
        body = document["paths"][path]["post"]["requestBody"]["content"]["application/json"]["schema"]
        assert body == {"$ref": "#/components/schemas/WorkspaceSpec"}
    assert "WorkspaceSpec" in document["components"]["schemas"]
    assert "ErrorEnvelope" in document["components"]["schemas"]
    rendered = json.dumps(document).lower()
    assert "sql" not in rendered.replace("sqlite", "")


@pytest.mark.parametrize("method", ["post", "put"])
def test_write_endpoints_require_valid_specs(client: TestClient, method: str) -> None:
    url = "/api/v1/workspaces" if method == "post" else f"/api/v1/workspaces/{'a' * 32}?expected_revision=1"
    response = getattr(client, method)(url, json={"schema_version": 1})
    assert_error(response, 422, "WORKSPACE_SPEC_INVALID")
