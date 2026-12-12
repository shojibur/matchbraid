from __future__ import annotations

import copy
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
    assert len(catalog["champions"]) == 80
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


def test_evidence_binding_verifies_workspace_revision_and_scenario(client: TestClient) -> None:
    spec = _fearless_spec(client)
    created = _success(client.post("/api/v1/workspaces", json=spec), 201)
    scenario = created["spec"]["scenarios"][0]
    binding = {
        "workspace_id": created["id"],
        "revision": created["revision"],
        "spec_digest": created["content_digest"],
        "instance_id": "draft-board",
    }
    assessed = _success(client.post("/api/v1/draft-rules/assess", json={"scenario": scenario, "binding": binding}))
    evidence = _success(client.get(f"/api/v1/evidence/{assessed['evidence_ref']}"))
    assert evidence["rule_context"]["workspace_binding_verified"] is True
    assert evidence["rule_context"]["scenario_persisted"] is True
    assert evidence["rule_context"]["source_scenario_digest"] == assessed["scenario_digest"]

    stale = {**binding, "revision": 999}
    response = client.post("/api/v1/draft-rules/assess", json={"scenario": scenario, "binding": stale})
    assert response.status_code == 409

    wrong_instance = {**binding, "instance_id": "draft-validation"}
    response = client.post("/api/v1/draft-rules/assess", json={"scenario": scenario, "binding": wrong_instance})
    assert response.status_code == 422

    other_spec = _fearless_spec(client)
    other_spec["scenarios"][0]["name"] = "Unrelated scenario"
    other = _success(client.post("/api/v1/workspaces", json=other_spec), 201)
    unrelated = {
        "workspace_id": other["id"],
        "revision": other["revision"],
        "spec_digest": other["content_digest"],
        "instance_id": "draft-board",
    }
    response = client.post("/api/v1/draft-rules/assess", json={"scenario": scenario, "binding": unrelated})
    assert response.status_code == 409


def test_scenario_comparison_reports_state_differences_and_evidence(client: TestClient) -> None:
    spec = _fearless_spec(client)
    left = copy.deepcopy(spec["scenarios"][0])
    right = copy.deepcopy(spec["scenarios"][0])
    left["name"] = "Baseline"
    right["scenario_id"] = "alternative"
    right["name"] = "Alternative"
    left["games"][0]["selections"] = [
        {
            "selection_id": "game-1:coach-team-a:pick:synthetic-fearless-01:1",
            "team_id": "coach-team-a",
            "action": "pick",
            "champion_id": "synthetic-fearless-01",
            "role": "top",
        }
    ]
    right["games"][0]["selections"] = [
        {
            "selection_id": "game-1:coach-team-a:pick:synthetic-fearless-02:1",
            "team_id": "coach-team-a",
            "action": "pick",
            "champion_id": "synthetic-fearless-02",
            "role": "top",
        }
    ]
    compared = _success(client.post("/api/v1/draft-rules/compare", json={"left": left, "right": right}))
    assert compared["left"]["name"] == "Baseline"
    assert compared["right"]["name"] == "Alternative"
    assert compared["differing_games"] >= 1
    game_two = next(game for game in compared["games"] if game["game_number"] == 2)
    assert "synthetic-fearless-01" in game_two["projected_locks_only_left"]
    assert "synthetic-fearless-02" in game_two["projected_locks_only_right"]
    evidence = _success(client.get(f"/api/v1/evidence/{compared['evidence_ref']}"))
    assert evidence["classification"] == "hypothetical_scenario"
    assert evidence["comparison_context"]["left_name"] == "Baseline"
    assert evidence["comparison_context"]["right_name"] == "Alternative"
    assert evidence["comparison_context"]["differing_games"] == compared["differing_games"]

    spec["scenarios"] = [left, right]
    created = _success(client.post("/api/v1/workspaces", json=spec), 201)
    assert created["validation"]["status"] == "ready"
    reopened = _success(client.get(f"/api/v1/workspaces/{created['id']}"))
    assert [scenario["name"] for scenario in reopened["spec"]["scenarios"]] == [
        "Baseline",
        "Alternative",
    ]


def test_unsaved_derived_scenarios_keep_a_verified_workspace_source(client: TestClient) -> None:
    spec = _fearless_spec(client)
    created = _success(client.post("/api/v1/workspaces", json=spec), 201)
    scenario = created["spec"]["scenarios"][0]
    binding = {
        "workspace_id": created["id"],
        "revision": created["revision"],
        "spec_digest": created["content_digest"],
        "instance_id": "draft-board",
    }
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
                    "champion_id": "synthetic-fearless-01",
                    "role": "top",
                },
                "binding": binding,
            },
        )
    )
    first_evidence = _success(client.get(f"/api/v1/evidence/{first['assessment']['evidence_ref']}"))
    assert first_evidence["rule_context"]["workspace_binding_verified"] is True
    assert first_evidence["rule_context"]["scenario_persisted"] is False
    source_digest = first_evidence["rule_context"]["source_scenario_digest"]
    assert source_digest != first["assessment"]["scenario_digest"]

    chained_binding = {
        **binding,
        "scenario_digest": first["assessment"]["scenario_digest"],
        "source_scenario_digest": source_digest,
    }
    second = _success(
        client.post(
            "/api/v1/draft-rules/apply",
            json={
                "scenario": first["scenario"],
                "command": {
                    "type": "add_selection",
                    "game_id": "game-1",
                    "team_id": "coach-team-b",
                    "action": "ban",
                    "champion_id": "synthetic-fearless-02",
                },
                "binding": chained_binding,
            },
        )
    )
    second_evidence = _success(client.get(f"/api/v1/evidence/{second['assessment']['evidence_ref']}"))
    assert second_evidence["rule_context"]["workspace_binding_verified"] is True
    assert second_evidence["rule_context"]["scenario_persisted"] is False
    assert second_evidence["rule_context"]["source_scenario_digest"] == source_digest

    bad_binding = {**chained_binding, "source_scenario_digest": "sha256:" + "0" * 64}
    response = client.post(
        "/api/v1/draft-rules/apply",
        json={
            "scenario": first["scenario"],
            "command": {"type": "clear_game", "game_id": "game-1"},
            "binding": bad_binding,
        },
    )
    assert response.status_code == 409


def test_unbound_evidence_does_not_claim_a_workspace(client: TestClient) -> None:
    scenario = _fearless_spec(client)["scenarios"][0]
    assessed = _success(client.post("/api/v1/draft-rules/assess", json={"scenario": scenario}))
    evidence = _success(client.get(f"/api/v1/evidence/{assessed['evidence_ref']}"))
    assert evidence["rule_context"]["workspace_binding_verified"] is False
    assert evidence["rule_context"]["scenario_persisted"] is False
    assert evidence["workspace_id"] == "0" * 32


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
