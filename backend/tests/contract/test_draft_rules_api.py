from __future__ import annotations

from typing import Any

from fastapi.testclient import TestClient

from matchbraid.draft_rules.catalog import CATALOG_VERSION


def _success(response: Any, status: int = 200) -> Any:
    assert response.status_code == status, response.text
    body = response.json()
    assert set(body) == {"data", "meta"}
    return body["data"]


def _fearless_spec(client: TestClient) -> dict[str, Any]:
    tools = _success(client.get("/api/v1/predefined-tools"))
    return next(tool["spec"] for tool in tools if tool["tool_id"] == "fearless-draft-lab")


def test_profile_and_catalog_are_synthetic_and_source_specific(client: TestClient) -> None:
    profile = _success(client.get("/api/v1/draft-rules/profile"))
    assert profile["profile_id"] == "lol-fst-2025-fearless-v1"
    assert profile["source_url"] == "https://lolesports.com/en-AU/news/fst-2025-primer"
    assert "2025 First Stand Tournament only" in profile["applicability"]
    assert profile["standard_bans_per_team"] == 5
    assert profile["picks_per_team"] == 5

    catalog = _success(client.get("/api/v1/draft-rules/catalog"))
    assert catalog["catalog_version"] == CATALOG_VERSION
    assert catalog["synthetic"] is True
    assert len(catalog["champions"]) == 40
    assert all(champion["name"].endswith("(synthetic)") for champion in catalog["champions"])


def test_assessment_returns_availability_and_hypothetical_evidence(client: TestClient) -> None:
    scenario = _fearless_spec(client)["scenarios"][0]
    assessed = _success(
        client.post(
            "/api/v1/draft-rules/assess",
            json={"scenario": scenario},
        )
    )
    assert assessed["valid"] is True
    assert assessed["evidence_classification"] == "hypothetical_scenario"
    assert len(assessed["games"]) == 3
    assert assessed["rules_profile"]["source_url"].endswith("fst-2025-primer")
    assert assessed["scenario_digest"].startswith("sha256:")

    evidence = _success(client.get(f"/api/v1/evidence/{assessed['evidence_ref']}"))
    assert evidence["classification"] == "hypothetical_scenario"
    assert evidence["synthetic"] is True
    assert evidence["rule_context"]["rules_source_url"].endswith("fst-2025-primer")
    assert evidence["rule_context"]["scenario_digest"] == assessed["scenario_digest"]
    assert evidence["rule_context"]["findings"] == []
    assert evidence["sample"]["eligible_game_count"] == 3
    assert "coach-authored://champion-pools" in {ref["ref"] for ref in evidence["source_references"]}


def test_apply_enforces_fearless_and_projected_restrictions(client: TestClient) -> None:
    scenario = _fearless_spec(client)["scenarios"][0]
    champion = "synthetic-fearless-01"
    first = _success(
        client.post(
            "/api/v1/draft-rules/apply",
            json={
                "scenario": scenario,
                "command": {
                    "type": "add_selection",
                    "game_id": "game-1",
                    "team_id": "coach-team-a",
                    "action": "pick",
                    "champion_id": champion,
                    "role": "top",
                },
            },
        )
    )
    assert first["command_issues"] == []
    assert first["assessment"]["valid"] is True
    assert first["scenario"]["games"][0]["selections"][0]["champion_id"] == champion

    duplicate = _success(
        client.post(
            "/api/v1/draft-rules/apply",
            json={
                "scenario": first["scenario"],
                "command": {
                    "type": "add_selection",
                    "game_id": "game-1",
                    "team_id": "coach-team-b",
                    "action": "pick",
                    "champion_id": champion,
                    "role": "jungle",
                },
            },
        )
    )
    assert duplicate["command_issues"][0]["code"] == "duplicate_champion_in_game"
    assert duplicate["scenario"] == first["scenario"]

    projected = _success(
        client.post(
            "/api/v1/draft-rules/apply",
            json={
                "scenario": first["scenario"],
                "command": {
                    "type": "add_selection",
                    "game_id": "game-2",
                    "team_id": "coach-team-b",
                    "action": "pick",
                    "champion_id": champion,
                    "role": "middle",
                },
            },
        )
    )
    assert projected["command_issues"][0]["code"] == "projected_fearless_champion_unavailable"
    assert projected["command_issues"][0]["projected"] is True
    assert projected["scenario"] == first["scenario"]


def test_incomplete_games_cannot_be_completed(client: TestClient) -> None:
    scenario = _fearless_spec(client)["scenarios"][0]
    scenario["games"][0]["selections"] = [
        {
            "selection_id": "game-1:coach-team-a:pick:synthetic-fearless-01:1",
            "team_id": "coach-team-a",
            "action": "pick",
            "champion_id": "synthetic-fearless-01",
            "role": "top",
        }
    ]
    response = _success(
        client.post(
            "/api/v1/draft-rules/apply",
            json={
                "scenario": scenario,
                "command": {"type": "mark_completed", "game_id": "game-1"},
            },
        )
    )
    assert response["command_issues"][0]["code"] == "completed_game_incomplete"
    assert response["scenario"]["games"][0]["status"] == "hypothetical"


def test_illegal_hypothetical_scenarios_remain_saveable_and_detectable(client: TestClient) -> None:
    spec = _fearless_spec(client)
    champion = "synthetic-fearless-01"
    spec["scenarios"][0]["games"][0]["selections"] = [
        {
            "selection_id": "game-1:coach-team-a:pick:synthetic-fearless-01:1",
            "team_id": "coach-team-a",
            "action": "pick",
            "champion_id": champion,
            "role": "top",
        }
    ]
    spec["scenarios"][0]["games"][1]["selections"] = [
        {
            "selection_id": "game-2:coach-team-b:pick:synthetic-fearless-01:1",
            "team_id": "coach-team-b",
            "action": "pick",
            "champion_id": champion,
            "role": "middle",
        }
    ]
    created = _success(client.post("/api/v1/workspaces", json=spec), 201)
    assert created["validation"]["status"] == "ready"
    assessed = _success(
        client.post(
            "/api/v1/draft-rules/assess",
            json={"scenario": created["spec"]["scenarios"][0]},
        )
    )
    assert assessed["valid"] is False
    assert any(issue["code"] == "projected_fearless_champion_unavailable" for issue in assessed["issues"])


def test_scenario_saves_and_reopens_with_the_workspace(client: TestClient) -> None:
    spec = _fearless_spec(client)
    created = _success(client.post("/api/v1/workspaces", json=spec), 201)
    workspace_id = created["id"]
    scenario = created["spec"]["scenarios"][0]

    applied = _success(
        client.post(
            "/api/v1/draft-rules/apply",
            json={
                "scenario": scenario,
                "command": {
                    "type": "add_selection",
                    "game_id": "game-1",
                    "team_id": "coach-team-a",
                    "action": "ban",
                    "champion_id": "synthetic-fearless-02",
                },
                "binding": {
                    "workspace_id": workspace_id,
                    "revision": created["revision"],
                    "spec_digest": created["content_digest"],
                    "instance_id": "draft-board",
                },
            },
        )
    )
    saved_spec = created["spec"]
    saved_spec["scenarios"] = [applied["scenario"]]
    updated = _success(
        client.put(
            f"/api/v1/workspaces/{workspace_id}",
            params={"expected_revision": 1},
            json=saved_spec,
        )
    )
    assert updated["revision"] == 2
    assert updated["validation"]["status"] == "ready"

    reopened = _success(client.get(f"/api/v1/workspaces/{workspace_id}"))
    assert reopened["spec"]["scenarios"][0] == applied["scenario"]
    assert reopened["spec"]["scenarios"][0]["games"][0]["selections"][0]["champion_id"] == "synthetic-fearless-02"
