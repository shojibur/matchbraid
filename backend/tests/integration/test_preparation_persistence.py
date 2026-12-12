from __future__ import annotations

import sqlite3
from pathlib import Path
from typing import Any

from fastapi.testclient import TestClient

from matchbraid.config import Settings
from matchbraid.main import create_app


def _success(response: Any, status: int = 200) -> Any:
    assert response.status_code == status, response.text
    return response.json()["data"]


def _create_session(client: TestClient) -> Any:
    return _success(
        client.post(
            "/api/v1/match-preparations",
            json={
                "game": "lol",
                "our_team": "Synthetic Us",
                "opponent": "Synthetic Opponent",
                "planned_match_date": "2026-12-20",
                "best_of": 5,
                "title": "Persistent Prep",
                "coach_notes": "Notes",
                "historical_period": "Unavailable",
                "tournament_context": "Unavailable",
                "objectives": ["Persist findings"],
            },
        ),
        201,
    )


def _create_workspace(client: TestClient) -> Any:
    tools = _success(client.get("/api/v1/predefined-tools"))
    spec = next(tool["spec"] for tool in tools if tool["tool_id"] == "lol-metadata-usage-explorer")
    return _success(client.post("/api/v1/workspaces", json=spec), 201)


def _link(client: TestClient, session: dict[str, Any], workspace: dict[str, Any]) -> Any:
    return _success(
        client.put(
            f"/api/v1/match-preparations/{session['session_id']}/workspaces/{workspace['id']}",
            json={
                "expected_revision": session["revision"],
                "workspace_id": workspace["id"],
                "role": "scouting",
                "scenario_id": None,
            },
        )
    )


def _query(client: TestClient, workspace: dict[str, Any]) -> Any:
    return _success(
        client.post(
            "/api/v1/queries",
            json={
                "workspace_id": workspace["id"],
                "revision": workspace["revision"],
                "spec_digest": workspace["content_digest"],
                "instance_id": "usage-chart",
                "filters": {},
            },
        )
    )


def test_preparation_survives_restart_and_evidence_eviction(tmp_path: Path) -> None:
    settings = Settings.from_env({"MATCHBRAID_APP_DB": str(tmp_path / "prep.sqlite")})
    with TestClient(create_app(settings), base_url="http://127.0.0.1") as first:
        session = _create_session(first)
        workspace = _create_workspace(first)
        linked = _link(first, session, workspace)
        query = _query(first, workspace)
        saved = _success(
            first.post(
                f"/api/v1/match-preparations/{session['session_id']}/findings",
                json={
                    "expected_revision": linked["revision"],
                    "evidence_ref": query["evidence_ref"],
                    "workspace_id": workspace["id"],
                    "instance_id": "usage-chart",
                    "note": "Persistent snapshot",
                },
            )
        )
        assert saved["findings"][0]["snapshot"]["result"]["rows"]
        session_id = session["session_id"]
        workspace_id = workspace["id"]

    with TestClient(create_app(settings), base_url="http://127.0.0.1") as second:
        reopened = _success(second.get(f"/api/v1/match-preparations/{session_id}"))
        assert reopened["title"] == "Persistent Prep"
        assert reopened["workspace_links"][0]["workspace_id"] == workspace_id
        assert reopened["findings"][0]["note"] == "Persistent snapshot"
        assert reopened["findings"][0]["snapshot"]["result"]["rows"]
        assert second.get(f"/api/v1/evidence/{query['evidence_ref']}").status_code == 404

        assert _success(second.delete(f"/api/v1/workspaces/{workspace_id}"))["deleted"] is True
        after_delete = _success(second.get(f"/api/v1/match-preparations/{session_id}"))
        assert after_delete["workspace_links"] == []
        assert after_delete["findings"][0]["snapshot"]["result"]["rows"]

    with sqlite3.connect(tmp_path / "prep.sqlite") as connection:
        assert connection.execute("SELECT count(*) FROM saved_findings").fetchone()[0] == 1
        assert connection.execute("SELECT count(*) FROM match_preparation_workspace_links").fetchone()[0] == 0
        assert connection.execute("SELECT snapshot_digest FROM saved_findings").fetchone()[0].startswith("sha256:")


def test_session_delete_cascades_links_and_findings(tmp_path: Path) -> None:
    settings = Settings.from_env({"MATCHBRAID_APP_DB": str(tmp_path / "cascade.sqlite")})
    with TestClient(create_app(settings), base_url="http://127.0.0.1") as client:
        session = _create_session(client)
        workspace = _create_workspace(client)
        linked = _link(client, session, workspace)
        query = _query(client, workspace)
        _success(
            client.post(
                f"/api/v1/match-preparations/{session['session_id']}/findings",
                json={
                    "expected_revision": linked["revision"],
                    "evidence_ref": query["evidence_ref"],
                    "workspace_id": workspace["id"],
                    "instance_id": "usage-chart",
                    "note": "",
                },
            )
        )
        assert _success(client.delete(f"/api/v1/match-preparations/{session['session_id']}")) == {"deleted": True}

    with sqlite3.connect(tmp_path / "cascade.sqlite") as connection:
        assert connection.execute("SELECT count(*) FROM match_preparation_sessions").fetchone()[0] == 0
        assert connection.execute("SELECT count(*) FROM match_preparation_workspace_links").fetchone()[0] == 0
        assert connection.execute("SELECT count(*) FROM saved_findings").fetchone()[0] == 0
        assert connection.execute("SELECT count(*) FROM workspaces").fetchone()[0] == 1
