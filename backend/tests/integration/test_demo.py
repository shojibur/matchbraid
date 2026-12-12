from __future__ import annotations

import io
import json
import os
from contextlib import redirect_stdout
from pathlib import Path
from typing import Any
from unittest.mock import patch

from fastapi.testclient import TestClient

from matchbraid.config import Settings
from matchbraid.demo import (
    DRAFT_TITLE,
    SESSION_TITLE,
    STUDIO_TITLE,
    USAGE_TITLE,
    initialize_demo,
)
from matchbraid.demo import main as demo_main
from matchbraid.main import create_app


def _success(response: Any, status: int = 200) -> Any:
    assert response.status_code == status, response.text
    return response.json()["data"]


def test_demo_initialization_is_repeatable_and_non_destructive(tmp_path: Path) -> None:
    settings = Settings.from_env({"MATCHBRAID_APP_DB": str(tmp_path / "demo.sqlite")})
    first = initialize_demo(settings)
    assert first.created is True

    with TestClient(create_app(settings), base_url="http://127.0.0.1") as client:
        user_spec = _success(client.get("/api/v1/predefined-tools"))
        usage_tool = next(tool["spec"] for tool in user_spec if tool["tool_id"] == "lol-metadata-usage-explorer")
        usage_tool["workspace"]["title"] = "User Work"
        user_workspace = _success(client.post("/api/v1/workspaces", json=usage_tool), 201)

    second = initialize_demo(settings)
    assert second.created is False
    assert second.session_id == first.session_id

    with TestClient(create_app(settings), base_url="http://127.0.0.1") as client:
        session = _success(client.get(f"/api/v1/match-preparations/{first.session_id}"))
        assert session["title"] == SESSION_TITLE
        assert session["status"] == "ready"
        assert len(session["workspace_links"]) == 4
        assert len(session["findings"]) == 2
        assert {finding["kind"] for finding in session["findings"]} == {
            "analytical",
            "scenario_comparison",
        }
        assert session["brief"]["title"] == "Demo Coach Brief"
        assert session["brief"]["checklist"][0]["done"] is True

        workspaces = _success(client.get("/api/v1/workspaces", params={"game": "lol"}))["items"]
        titles = {workspace["title"] for workspace in workspaces}
        assert {USAGE_TITLE, DRAFT_TITLE, STUDIO_TITLE} <= titles
        assert "User Work" in titles
        assert client.get(f"/api/v1/workspaces/{user_workspace['id']}").status_code == 200

        draft_summary = next(workspace for workspace in workspaces if workspace["title"] == DRAFT_TITLE)
        studio_summary = next(workspace for workspace in workspaces if workspace["title"] == STUDIO_TITLE)
        draft = _success(client.get(f"/api/v1/workspaces/{draft_summary['id']}"))
        studio = _success(client.get(f"/api/v1/workspaces/{studio_summary['id']}"))
        assert len(draft["spec"]["scenarios"]) == 2
        assert "SIMULATION PROVIDER" in studio["spec"]["workspace"]["description"]
        assert studio["spec"]["workspace"]["origin"]["kind"] == "ai_generated"

        comparison_finding = next(
            finding for finding in session["findings"] if finding["kind"] == "scenario_comparison"
        )
        assert comparison_finding["snapshot"]["evidence"]["comparison_context"]["left_name"]
        assert comparison_finding["snapshot"]["evidence"]["workspace_id"] == draft["id"]


def test_demo_command_forces_synthetic_mode(tmp_path: Path) -> None:
    database = tmp_path / "demo.sqlite"
    output = io.StringIO()
    with (
        patch.dict(
            os.environ,
            {
                "MATCHBRAID_APP_DB": str(database),
                "MATCHBRAID_DATA_MODE": "grid_metadata",
                "MATCHBRAID_METADATA_EXPORT": "/nonexistent/export.json",
                "MATCHBRAID_METADATA_ATTESTATION": "/nonexistent/attestation.json",
            },
            clear=False,
        ),
        redirect_stdout(output),
    ):
        demo_main()
    assert json.loads(output.getvalue())["fictional"] is True

    settings = Settings.from_env({"MATCHBRAID_APP_DB": str(database)})
    with TestClient(create_app(settings), base_url="http://127.0.0.1") as client:
        sessions = _success(client.get("/api/v1/match-preparations", params={"game": "lol"}))["items"]
    assert sessions[0]["data_mode"] == "synthetic"
