from __future__ import annotations

from typing import Any

from fastapi.testclient import TestClient


def _success(response: Any, status: int = 200) -> Any:
    assert response.status_code == status, response.text
    body = response.json()
    assert set(body) == {"data", "meta"}
    return body["data"]


def _create_session(client: TestClient, **overrides: Any) -> Any:
    body = {
        "game": "lol",
        "our_team": "Synthetic Us",
        "opponent": "Synthetic Opponent",
        "planned_match_date": "2026-12-20",
        "best_of": 3,
        "title": "Synthetic Match Prep",
        "coach_notes": "Coach-authored preparation notes.",
        "historical_period": "Unavailable",
        "tournament_context": "Unavailable",
        "objectives": ["Review opponent draft tendencies"],
    }
    body.update(overrides)
    return _success(client.post("/api/v1/match-preparations", json=body), 201)


def _create_workspace(client: TestClient, tool_id: str, title: str) -> Any:
    tools = _success(client.get("/api/v1/predefined-tools"))
    spec = next(tool["spec"] for tool in tools if tool["tool_id"] == tool_id)
    spec["workspace"]["title"] = title
    return _success(client.post("/api/v1/workspaces", json=spec), 201)


def _link(client: TestClient, session: dict[str, Any], workspace: dict[str, Any], role: str = "scouting") -> Any:
    return _success(
        client.put(
            f"/api/v1/match-preparations/{session['session_id']}/workspaces/{workspace['id']}",
            json={
                "expected_revision": session["revision"],
                "workspace_id": workspace["id"],
                "role": role,
                "scenario_id": None,
            },
        )
    )


def _query_evidence(client: TestClient, workspace: dict[str, Any], instance_id: str) -> Any:
    return _success(
        client.post(
            "/api/v1/queries",
            json={
                "workspace_id": workspace["id"],
                "revision": workspace["revision"],
                "spec_digest": workspace["content_digest"],
                "instance_id": instance_id,
                "filters": {},
            },
        )
    )


def test_create_list_update_and_reopen_preparation(client: TestClient) -> None:
    created = _create_session(client)
    assert created["revision"] == 1
    assert created["status"] == "draft"
    assert created["historical_period"] == "Unavailable"
    assert created["brief"]["section_order"] == [
        "context",
        "findings",
        "comparisons",
        "observations",
        "plans",
        "checklist",
        "questions",
    ]
    listed = _success(client.get("/api/v1/match-preparations"))
    assert [item["session_id"] for item in listed["items"]] == [created["session_id"]]

    updated = _success(
        client.patch(
            f"/api/v1/match-preparations/{created['session_id']}",
            json={
                "expected_revision": 1,
                "title": "Updated Preparation",
                "coach_notes": "Updated notes",
                "status": "ready",
            },
        )
    )
    assert updated["revision"] == 2
    assert updated["title"] == "Updated Preparation"
    assert updated["status"] == "ready"

    reopened = _success(client.get(f"/api/v1/match-preparations/{created['session_id']}"))
    assert reopened["coach_notes"] == "Updated notes"
    assert reopened["brief"] == created["brief"]

    stale = client.patch(
        f"/api/v1/match-preparations/{created['session_id']}",
        json={"expected_revision": 1, "title": "Stale"},
    )
    assert stale.status_code == 409
    assert stale.json()["error"]["code"] == "REVISION_CONFLICT"


def test_workspace_links_and_brief_persist(client: TestClient) -> None:
    session = _create_session(client)
    workspace = _create_workspace(client, "lol-metadata-usage-explorer", "Linked Usage")
    linked = _link(client, session, workspace)
    assert linked["revision"] == 2
    assert linked["workspace_links"][0]["workspace_id"] == workspace["id"]
    assert linked["workspace_links"][0]["stale"] is False

    brief = {
        "title": "Opponent Brief",
        "summary": "Coach-authored summary.",
        "opponent_tendencies": "Coach-authored tendencies.",
        "risks": "Coach-authored risks.",
        "tactical_plans": "Coach-authored tactical plan.",
        "training_priorities": "Coach-authored priorities.",
        "observations": [
            {
                "observation_id": "observation-1",
                "text": "Coach-authored observation.",
                "created_at": "2026-12-12T00:00:00Z",
            }
        ],
        "discussion_points": ["Review level-one setup"],
        "checklist": [{"item_id": "item-1", "label": "Confirm roster", "done": True}],
        "outstanding_questions": [{"question_id": "question-1", "text": "Confirm patch", "resolved": False}],
        "section_order": [
            "context",
            "findings",
            "comparisons",
            "observations",
            "plans",
            "checklist",
            "questions",
        ],
    }
    updated = _success(
        client.put(
            f"/api/v1/match-preparations/{session['session_id']}/brief",
            json={"expected_revision": linked["revision"], "brief": brief},
        )
    )
    assert updated["revision"] == 3
    assert updated["brief"]["checklist"][0]["done"] is True

    reopened = _success(client.get(f"/api/v1/match-preparations/{session['session_id']}/brief"))
    assert reopened["brief"]["discussion_points"] == ["Review level-one setup"]
    assert reopened["brief"]["observations"][0]["text"] == "Coach-authored observation."


def test_saved_analytical_finding_keeps_result_snapshot_after_evidence_eviction(
    client: TestClient,
) -> None:
    session = _create_session(client)
    workspace = _create_workspace(client, "lol-metadata-usage-explorer", "Finding Source")
    linked = _link(client, session, workspace)
    query = _query_evidence(client, workspace, "usage-chart")
    assert query["result"]["rows"]

    saved = _success(
        client.post(
            f"/api/v1/match-preparations/{session['session_id']}/findings",
            json={
                "expected_revision": linked["revision"],
                "evidence_ref": query["evidence_ref"],
                "workspace_id": workspace["id"],
                "instance_id": "usage-chart",
                "note": "Review this usage pattern.",
            },
        )
    )
    assert saved["revision"] == 3
    finding = saved["findings"][0]
    assert finding["kind"] == "analytical"
    assert finding["source_instance_id"] == "usage-chart"
    assert finding["presentation_instance_id"] == "usage-chart"
    assert finding["classification"] == "verified_derived_calculation"
    assert finding["note"] == "Review this usage pattern."
    assert finding["snapshot"]["result"]["rows"] == query["result"]["rows"]
    assert finding["snapshot"]["evidence"]["dataset_version"] == "synthetic-lol-draft-v1"

    client.app.state.evidence_store.clear()  # type: ignore[attr-defined]
    missing = client.get(f"/api/v1/evidence/{query['evidence_ref']}")
    assert missing.status_code == 404
    reopened = _success(client.get(f"/api/v1/match-preparations/{session['session_id']}"))
    assert reopened["findings"][0]["snapshot"]["result"]["rows"] == query["result"]["rows"]

    edited = _success(
        client.patch(
            f"/api/v1/match-preparations/{session['session_id']}/findings/{finding['finding_id']}",
            json={"expected_revision": saved["revision"], "note": "Edited note."},
        )
    )
    assert edited["findings"][0]["note"] == "Edited note."
    removed = _success(
        client.delete(
            f"/api/v1/match-preparations/{session['session_id']}/findings/{finding['finding_id']}",
            params={"expected_revision": edited["revision"]},
        )
    )
    assert removed["findings"] == []


def test_saving_finding_requires_link_and_live_evidence(client: TestClient) -> None:
    session = _create_session(client)
    workspace = _create_workspace(client, "lol-metadata-usage-explorer", "Unlinked Source")
    query = _query_evidence(client, workspace, "usage-chart")

    unlinked = client.post(
        f"/api/v1/match-preparations/{session['session_id']}/findings",
        json={
            "expected_revision": session["revision"],
            "evidence_ref": query["evidence_ref"],
            "workspace_id": workspace["id"],
            "instance_id": "usage-chart",
            "note": "",
        },
    )
    assert unlinked.status_code == 409
    assert unlinked.json()["error"]["code"] == "PREPARATION_CONFLICT"

    linked = _link(client, session, workspace)
    client.app.state.evidence_store.clear()  # type: ignore[attr-defined]
    expired = client.post(
        f"/api/v1/match-preparations/{session['session_id']}/findings",
        json={
            "expected_revision": linked["revision"],
            "evidence_ref": query["evidence_ref"],
            "workspace_id": workspace["id"],
            "instance_id": "usage-chart",
            "note": "",
        },
    )
    assert expired.status_code == 404
    assert expired.json()["error"]["code"] == "EVIDENCE_NOT_FOUND"
    unchanged = _success(client.get(f"/api/v1/match-preparations/{session['session_id']}"))
    assert unchanged["revision"] == linked["revision"]
    assert unchanged["findings"] == []


def test_save_finding_verifies_source_and_presentation_instances(client: TestClient) -> None:
    session = _create_session(client)
    workspace = _create_workspace(client, "lol-metadata-usage-explorer", "Instance Contract")
    linked = _link(client, session, workspace)
    query = _query_evidence(client, workspace, "usage-chart")

    mismatched = client.post(
        f"/api/v1/match-preparations/{session['session_id']}/findings",
        json={
            "expected_revision": linked["revision"],
            "evidence_ref": query["evidence_ref"],
            "workspace_id": workspace["id"],
            "instance_id": "usage-table",
            "note": "",
        },
    )
    assert mismatched.status_code == 409
    assert "presentation instance" in mismatched.json()["error"]["message"]

    unknown = client.post(
        f"/api/v1/match-preparations/{session['session_id']}/findings",
        json={
            "expected_revision": linked["revision"],
            "evidence_ref": query["evidence_ref"],
            "workspace_id": workspace["id"],
            "instance_id": "not-a-component",
            "note": "",
        },
    )
    assert unknown.status_code == 409

    saved = _success(
        client.post(
            f"/api/v1/match-preparations/{session['session_id']}/findings",
            json={
                "expected_revision": linked["revision"],
                "evidence_ref": query["evidence_ref"],
                "workspace_id": workspace["id"],
                "note": "",
            },
        )
    )
    finding = saved["findings"][0]
    assert finding["source_instance_id"] == "usage-chart"
    assert finding["presentation_instance_id"] == "usage-chart"


def test_saved_scenario_comparison_keeps_comparison_context(client: TestClient) -> None:
    session = _create_session(client)
    workspace = _create_workspace(client, "fearless-draft-lab", "Draft Source")
    linked = _link(client, session, workspace, role="draft")
    scenario = workspace["spec"]["scenarios"][0]
    comparison = _success(
        client.post(
            "/api/v1/draft-rules/compare",
            json={
                "left": scenario,
                "right": scenario,
                "binding": {
                    "workspace_id": workspace["id"],
                    "revision": workspace["revision"],
                    "spec_digest": workspace["content_digest"],
                    "instance_id": "draft-board",
                },
            },
        )
    )
    assert comparison["evidence_ref"]
    assert comparison["workspace_binding_verified"] is True
    assert comparison["scenario_persisted"] is True
    saved = _success(
        client.post(
            f"/api/v1/match-preparations/{session['session_id']}/findings",
            json={
                "expected_revision": linked["revision"],
                "evidence_ref": comparison["evidence_ref"],
                "workspace_id": workspace["id"],
                "instance_id": "draft-board",
                "note": "Comparison for review.",
            },
        )
    )
    finding = saved["findings"][0]
    assert finding["kind"] == "scenario_comparison"
    assert finding["source_instance_id"] == "draft-board"
    assert finding["presentation_instance_id"] == "draft-board"
    assert finding["classification"] == "hypothetical_scenario"
    assert finding["snapshot"]["evidence"]["comparison_context"]["left_name"] == scenario["name"]
    assert finding["snapshot"]["result"]["left"]["scenario_id"] == scenario["scenario_id"]


def test_rule_validation_finding_keeps_rule_context(client: TestClient) -> None:
    session = _create_session(client)
    workspace = _create_workspace(client, "fearless-draft-lab", "Rule Source")
    linked = _link(client, session, workspace, role="draft")
    scenario = workspace["spec"]["scenarios"][0]
    assessed = _success(
        client.post(
            "/api/v1/draft-rules/assess",
            json={
                "scenario": scenario,
                "binding": {
                    "workspace_id": workspace["id"],
                    "revision": workspace["revision"],
                    "spec_digest": workspace["content_digest"],
                    "instance_id": "draft-board",
                },
            },
        )
    )
    saved = _success(
        client.post(
            f"/api/v1/match-preparations/{session['session_id']}/findings",
            json={
                "expected_revision": linked["revision"],
                "evidence_ref": assessed["evidence_ref"],
                "workspace_id": workspace["id"],
                "instance_id": "draft-validation",
                "note": "Rule validation for the brief.",
            },
        )
    )
    finding = saved["findings"][0]
    assert finding["classification"] == "hypothetical_scenario"
    assert finding["source_instance_id"] == "draft-board"
    assert finding["presentation_instance_id"] == "draft-validation"
    assert finding["snapshot"]["evidence"]["classification"] == "hypothetical_scenario"
    assert finding["snapshot"]["evidence"]["rule_context"]["rules_profile_id"] == "lol-fst-2025-fearless-v1"
    assert finding["snapshot"]["result"]["valid"] is True


def test_unbound_comparison_evidence_cannot_be_saved(client: TestClient) -> None:
    session = _create_session(client)
    workspace = _create_workspace(client, "fearless-draft-lab", "Unbound Comparison")
    linked = _link(client, session, workspace, role="draft")
    scenario = workspace["spec"]["scenarios"][0]
    comparison = _success(
        client.post(
            "/api/v1/draft-rules/compare",
            json={"left": scenario, "right": scenario},
        )
    )
    assert comparison["workspace_binding_verified"] is False
    response = client.post(
        f"/api/v1/match-preparations/{session['session_id']}/findings",
        json={
            "expected_revision": linked["revision"],
            "evidence_ref": comparison["evidence_ref"],
            "workspace_id": workspace["id"],
            "instance_id": "draft-board",
            "note": "Unbound comparison",
        },
    )
    assert response.status_code == 409
    assert "evidence workspace unverified" in response.json()["error"]["message"]
    unchanged = _success(client.get(f"/api/v1/match-preparations/{session['session_id']}"))
    assert unchanged["findings"] == []


def test_evidence_from_another_workspace_cannot_be_attributed(client: TestClient) -> None:
    session = _create_session(client)
    source = _create_workspace(client, "lol-metadata-usage-explorer", "Source Workspace")
    other = _create_workspace(client, "lol-metadata-usage-explorer", "Other Workspace")
    linked = _link(client, session, source)
    linked = _link(client, linked, other)
    query = _query_evidence(client, source, "usage-chart")
    response = client.post(
        f"/api/v1/match-preparations/{session['session_id']}/findings",
        json={
            "expected_revision": linked["revision"],
            "evidence_ref": query["evidence_ref"],
            "workspace_id": other["id"],
            "instance_id": "usage-chart",
            "note": "Cross-workspace attribution attempt",
        },
    )
    assert response.status_code == 409
    assert "evidence workspace mismatch" in response.json()["error"]["message"]
    unchanged = _success(client.get(f"/api/v1/match-preparations/{session['session_id']}"))
    assert unchanged["findings"] == []


def test_stale_workspace_evidence_is_rejected(client: TestClient) -> None:
    session = _create_session(client)
    workspace = _create_workspace(client, "lol-metadata-usage-explorer", "Changing Source")
    linked = _link(client, session, workspace)
    query = _query_evidence(client, workspace, "usage-chart")
    updated_spec = dict(workspace["spec"])
    updated_spec["workspace"] = {**updated_spec["workspace"], "title": "Changed Source"}
    updated = _success(
        client.put(
            f"/api/v1/workspaces/{workspace['id']}",
            params={"expected_revision": workspace["revision"]},
            json=updated_spec,
        )
    )
    assert updated["revision"] == 2
    response = client.post(
        f"/api/v1/match-preparations/{session['session_id']}/findings",
        json={
            "expected_revision": linked["revision"],
            "evidence_ref": query["evidence_ref"],
            "workspace_id": workspace["id"],
            "instance_id": "usage-chart",
            "note": "Stale evidence",
        },
    )
    assert response.status_code == 409
    assert "workspace link stale" in response.json()["error"]["message"]
    unchanged = _success(client.get(f"/api/v1/match-preparations/{session['session_id']}"))
    assert unchanged["findings"] == []


def test_workspace_deletion_cascades_links_but_not_saved_findings(client: TestClient) -> None:
    session = _create_session(client)
    workspace = _create_workspace(client, "lol-metadata-usage-explorer", "Disposable Source")
    linked = _link(client, session, workspace)
    query = _query_evidence(client, workspace, "usage-chart")
    saved = _success(
        client.post(
            f"/api/v1/match-preparations/{session['session_id']}/findings",
            json={
                "expected_revision": linked["revision"],
                "evidence_ref": query["evidence_ref"],
                "workspace_id": workspace["id"],
                "instance_id": "usage-chart",
                "note": "Keep after source deletion.",
            },
        )
    )
    assert saved["findings"]
    deleted = _success(client.delete(f"/api/v1/workspaces/{workspace['id']}"))
    assert deleted["deleted"] is True
    reopened = _success(client.get(f"/api/v1/match-preparations/{session['session_id']}"))
    assert reopened["workspace_links"] == []
    assert reopened["findings"][0]["snapshot"]["result"]["rows"]
