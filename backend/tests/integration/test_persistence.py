from __future__ import annotations

import sqlite3
import stat
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest
from alembic import command
from fastapi.testclient import TestClient

from matchbraid.config import Settings
from matchbraid.db import alembic_config, create_app_engine, migration_state, upgrade_to_head
from matchbraid.main import create_app
from matchbraid.workspaces.spec import WorkspaceSpec
from matchbraid.workspaces.store import RevisionConflictError, WorkspaceNotFoundError, WorkspaceStore

Example = Callable[[str], dict[str, Any]]


def test_migrations_create_schema_and_downgrade_cleanly(tmp_path: Path) -> None:
    engine = create_app_engine(tmp_path / "state" / "app.sqlite")
    upgrade_to_head(engine)
    assert migration_state(engine) == ("0004", "0004")

    with sqlite3.connect(tmp_path / "state" / "app.sqlite") as connection:
        columns = {row[1] for row in connection.execute("PRAGMA table_info(workspaces)")}
    assert columns == {
        "id",
        "title",
        "game",
        "schema_version",
        "revision",
        "content_digest",
        "spec_json",
        "data_mode",
        "created_at",
        "updated_at",
    }

    config = alembic_config()
    with engine.begin() as connection:
        config.attributes["connection"] = connection
        command.downgrade(config, "base")
    assert migration_state(engine) == (None, "0004")
    upgrade_to_head(engine)
    upgrade_to_head(engine)  # idempotent
    assert migration_state(engine) == ("0004", "0004")


def test_database_files_are_private(tmp_path: Path) -> None:
    db_path = tmp_path / "private" / "app.sqlite"
    upgrade_to_head(create_app_engine(db_path))
    assert stat.S_IMODE(db_path.stat().st_mode) == 0o600
    assert stat.S_IMODE(db_path.parent.stat().st_mode) == 0o700


def test_store_round_trip_revisions_and_conflicts(tmp_path: Path, example: Example) -> None:
    engine = create_app_engine(tmp_path / "app.sqlite")
    upgrade_to_head(engine)
    store = WorkspaceStore(engine)
    spec = WorkspaceSpec.model_validate(example("fearless_draft"), strict=True)

    created = store.create(spec)
    assert created.revision == 1
    assert created.spec.workspace.id == created.id

    assert store.update(created.id, 1, created.spec).revision == 1
    renamed = created.spec.model_copy(
        update={"workspace": created.spec.workspace.model_copy(update={"title": "Synthetic Series Plan"})}
    )
    updated = store.update(created.id, 1, renamed)
    assert updated.revision == 2
    assert updated.title == "Synthetic Series Plan"
    assert updated.created_at == created.created_at
    assert updated.updated_at >= created.updated_at

    with pytest.raises(RevisionConflictError) as conflict:
        store.update(created.id, 1, spec)
    assert conflict.value.current_revision == 2

    store.delete(created.id)
    with pytest.raises(WorkspaceNotFoundError):
        store.get(created.id)


def test_saved_workspace_reopens_after_application_restart(tmp_path: Path, example: Example) -> None:
    settings = Settings.from_env({"MATCHBRAID_APP_DB": str(tmp_path / "app.sqlite")})
    with TestClient(create_app(settings), base_url="http://127.0.0.1") as first_run:
        created = first_run.post("/api/v1/workspaces", json=example("lol_pick_ban_explorer")).json()["data"]

    with TestClient(create_app(settings), base_url="http://127.0.0.1") as second_run:
        reopened = second_run.get(f"/api/v1/workspaces/{created['id']}").json()["data"]
        listed = second_run.get("/api/v1/workspaces").json()["data"]["items"]

    assert reopened["spec"] == created["spec"]
    assert reopened["content_digest"] == created["content_digest"]
    assert reopened["validation"]["status"] == "ready"
    assert [item["id"] for item in listed] == [created["id"]]


def test_persisted_spec_contains_only_declarative_configuration(tmp_path: Path, example: Example) -> None:
    db_path = tmp_path / "app.sqlite"
    settings = Settings.from_env({"MATCHBRAID_APP_DB": str(db_path)})
    with TestClient(create_app(settings), base_url="http://127.0.0.1") as client:
        client.post("/api/v1/workspaces", json=example("valorant_map_performance"))
    with sqlite3.connect(db_path) as connection:
        tables = {row[0] for row in connection.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
        stored = connection.execute("SELECT spec_json FROM workspaces").fetchone()[0]
    assert tables == {
        "alembic_version",
        "workspaces",
        "match_preparation_sessions",
        "match_preparation_workspace_links",
        "saved_findings",
        "decision_drills",
        "drill_attempts",
        "strategies",
    }
    assert WorkspaceSpec.model_validate_json(stored, strict=True).workspace.game == "valorant"
