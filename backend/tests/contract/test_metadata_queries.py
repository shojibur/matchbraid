from __future__ import annotations

from typing import Any

from fastapi.testclient import TestClient


def _success(response: Any, status: int = 200) -> Any:
    assert response.status_code == status, response.text
    body = response.json()
    assert set(body) == {"data", "meta"}
    return body["data"]


def _usage_workspace(client: TestClient) -> dict[str, Any]:
    tools = _success(client.get("/api/v1/predefined-tools"))
    spec = next(tool["spec"] for tool in tools if tool["tool_id"] == "lol-metadata-usage-explorer")
    workspace: dict[str, Any] = _success(client.post("/api/v1/workspaces", json=spec), 201)
    return workspace


def _query(client: TestClient, workspace: dict[str, Any], instance_id: str, filters: dict[str, str]) -> Any:
    return _success(
        client.post(
            "/api/v1/queries",
            json={
                "workspace_id": workspace["id"],
                "revision": workspace["revision"],
                "spec_digest": workspace["content_digest"],
                "instance_id": instance_id,
                "filters": filters,
            },
        )
    )


def test_metadata_usage_metric_reuses_the_workspace_query_path(client: TestClient) -> None:
    workspace = _usage_workspace(client)
    chart = _query(client, workspace, "usage-chart", {})
    table = _query(client, workspace, "usage-table", {})

    assert chart["result"]["kind"] == "lol.metadata.observed-champion-usage"
    assert chart["result"]["series"] == ["observed_game"]
    assert chart["result"]["rows"]
    assert chart["result"]["rows"] == table["result"]["rows"]
    row = chart["result"]["rows"][0]
    assert set(row) == {"team_id", "team_name", "champion_id", "champion_name", "observed_game_count"}
    assert row["observed_game_count"] >= 1
    assert "counted_pick_actions" not in chart["result"]["sample"]
    assert "counted_ban_actions" not in chart["result"]["sample"]
    assert chart["result"]["sample"]["counted_roster_observations"] >= len(chart["result"]["rows"])
    assert chart["evidence_classification"] == "verified_derived_calculation"

    evidence = _success(client.get(f"/api/v1/evidence/{chart['evidence_ref']}"))
    assert evidence["synthetic"] is True
    assert evidence["classification"] == "verified_derived_calculation"
    assert evidence["metric_id"] == "lol.metadata.observed-champion-usage.v1"
    assert evidence["sample"] == chart["result"]["sample"]
    assert "roster assignment" in evidence["calculation_definition"]
    assert "Historical bans and draft order are unavailable." in evidence["limitations"]


def test_metadata_usage_filters_scope_team_and_patch(client: TestClient) -> None:
    workspace = _usage_workspace(client)
    team = _query(client, workspace, "usage-chart", {"opponent": "syn-aurora"})
    assert {row["team_id"] for row in team["result"]["rows"]} == {"syn-aurora"}
    assert team["result"]["sample"]["eligible_game_count"] >= 1

    patch = _query(client, workspace, "usage-chart", {"patch": "syn-1.2"})
    assert {row["team_id"] for row in patch["result"]["rows"]} <= {
        "syn-aurora",
        "syn-basalt",
        "syn-cobalt",
        "syn-dune",
        "syn-ember",
    }
    assert patch["result"]["sample"]["eligible_patches"] == ["syn-1.2"]


def test_metadata_usage_and_draft_metrics_share_one_dataset_binding(client: TestClient) -> None:
    workspace = _usage_workspace(client)
    usage = _query(client, workspace, "usage-chart", {})
    evidence = _success(client.get(f"/api/v1/evidence/{usage['evidence_ref']}"))
    assert evidence["dataset_id"] == "synthetic-lol-draft"
    assert evidence["dataset_version"] == "synthetic-lol-draft-v1"
    assert evidence["dataset_digest"].startswith("sha256:")
    assert all(reference["ref"].startswith("synthetic://") for reference in evidence["source_references"])
    assert usage["result"]["sample"]["eligible_game_count"] > 0
