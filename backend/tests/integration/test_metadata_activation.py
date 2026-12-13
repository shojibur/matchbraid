from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any, cast

import pytest
from fastapi.testclient import TestClient

from matchbraid.analytics.grid_metadata import load_grid_metadata_records
from matchbraid.analytics.grid_metadata_activation import (
    ACTIVATION_EXPORT_FORMAT,
    ATTESTATION_FORMAT,
    ATTESTATION_STATEMENT,
    METADATA_DATASET_ID,
    METADATA_GATE_VERSION,
    METADATA_POLICY_VERSION,
    activation_records_digest,
)
from matchbraid.analytics.lol_usage import assess_usage_dataset
from matchbraid.config import ConfigError, Settings
from matchbraid.main import create_app


def _payload() -> dict[str, Any]:
    champions = [{"champion_id": f"grid-ch-{index}", "name": f"Champion {index}"} for index in range(1, 11)]
    entries: list[dict[str, Any]] = []
    for team_id, start in (("grid-team-a", 1), ("grid-team-b", 6)):
        for slot in range(5):
            entries.append(
                {
                    "game_id": "grid-game-1",
                    "game_number": 1,
                    "team_id": team_id,
                    "player_id": f"grid-player-{team_id}-{slot + 1}",
                    "champion_id": f"grid-ch-{start + slot}",
                    "source_ref": f"grid-roster:{slot:032x}",
                }
            )
    return {
        "dataset_id": METADATA_DATASET_ID,
        "dataset_version": "",
        "synthetic": False,
        "teams": [
            {"team_id": "grid-team-a", "name": "Team A"},
            {"team_id": "grid-team-b", "name": "Team B"},
        ],
        "champions": champions,
        "games": [
            {
                "game_id": "grid-game-1",
                "series_id": "grid-series-1",
                "game_number": 1,
                "patch": "grid-patch-1",
                "played_on": "2026-03-01",
                "session_id": "1",
                "session_valid": True,
                "finished": True,
                "team_ids": ["grid-team-a", "grid-team-b"],
                "blue_team_id": "grid-team-a",
                "red_team_id": "grid-team-b",
                "winner_team_id": "grid-team-a",
                "source_ref": "grid-game:0123456789abcdef",
                "exclusion_reasons": [],
            }
        ],
        "roster_entries": entries,
    }


def _digest(value: object) -> str:
    return (
        "sha256:" + hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":")).encode("utf-8")).hexdigest()
    )


def _write_activation(tmp_path: Path, *, excluded: bool = False, final_exclusion: bool = False) -> tuple[Path, Path]:
    metadata_digests = {
        name: hashlib.sha256(name.encode("utf-8")).hexdigest()
        for name in ("series.csv", "teams.csv", "characters.csv", "games.csv", "rosters.csv")
    }
    attestation = {
        "format": ATTESTATION_FORMAT,
        "policy_version": METADATA_POLICY_VERSION,
        "metadata_digests": metadata_digests,
        "reviewed_by": "Test Owner",
        "reviewed_at": "2026-12-12T00:00:00+00:00",
        "statement": ATTESTATION_STATEMENT,
    }
    attestation_digest = _digest(attestation)
    records = _payload()
    if excluded:
        excluded_game = dict(records["games"][0])
        excluded_game["game_id"] = "grid-game-2"
        excluded_game["game_number"] = 2
        excluded_game["exclusion_reasons"] = ["metadata_winner_unresolved"]
        records["games"].append(excluded_game)
        records["roster_entries"].extend(
            {
                **entry,
                "game_id": "grid-game-2",
                "game_number": 2,
                "source_ref": f"grid-roster:excluded-{entry['team_id']}-{entry['player_id']}",
            }
            for entry in list(records["roster_entries"])
        )
    if final_exclusion:
        final_game = dict(records["games"][0])
        final_game["game_id"] = "grid-game-2"
        final_game["game_number"] = 2
        final_game["finished"] = False
        final_game["exclusion_reasons"] = []
        records["games"].append(final_game)
        records["roster_entries"].extend(
            {
                **entry,
                "game_id": "grid-game-2",
                "game_number": 2,
                "source_ref": f"grid-roster:final-{entry['team_id']}-{entry['player_id']}",
            }
            for entry in list(records["roster_entries"])
        )
    version_digest = hashlib.sha256(
        json.dumps(
            {
                "sources": sorted(metadata_digests.items()),
                "gate_version": METADATA_GATE_VERSION,
                "policy_version": METADATA_POLICY_VERSION,
                "attestation": attestation_digest,
            },
            sort_keys=True,
            separators=(",", ":"),
        ).encode("utf-8")
    ).hexdigest()[:16]
    records["dataset_version"] = f"grid-metadata-usage-{version_digest}"
    assessments = assess_usage_dataset(load_grid_metadata_records(records))
    eligible_ids = sorted(item.game_id for item in assessments if item.exclusion_reason is None)
    excluded_games = [
        {"game_id": item.game_id, "reason": str(item.exclusion_reason)}
        for item in sorted(assessments, key=lambda item: item.game_id)
        if item.exclusion_reason is not None
    ]
    export = {
        "format": ACTIVATION_EXPORT_FORMAT,
        "records_digest": activation_records_digest(records),
        "eligible_game_ids": eligible_ids,
        "excluded_games": excluded_games,
        "records": records,
    }
    export_path = tmp_path / "metadata-activation-export.json"
    attestation_path = tmp_path / "attestation.json"
    export_path.write_text(json.dumps(export), encoding="utf-8")
    attestation_path.write_text(json.dumps(attestation), encoding="utf-8")
    return export_path, attestation_path


def _settings(tmp_path: Path, *, excluded: bool = False, final_exclusion: bool = False) -> Settings:
    export, attestation = _write_activation(tmp_path, excluded=excluded, final_exclusion=final_exclusion)
    return Settings.from_env(
        {
            "MATCHBRAID_APP_DB": str(tmp_path / "state" / "app.sqlite"),
            "MATCHBRAID_DATA_MODE": "grid_metadata",
            "MATCHBRAID_METADATA_EXPORT": str(export),
            "MATCHBRAID_METADATA_ATTESTATION": str(attestation),
        }
    )


def _client(settings: Settings) -> TestClient:
    return TestClient(create_app(settings), base_url="http://127.0.0.1")


def _success(response: Any, status: int = 200) -> Any:
    assert response.status_code == status, response.text
    return response.json()["data"]


def _create_usage_workspace(client: TestClient) -> dict[str, Any]:
    tools = _success(client.get("/api/v1/predefined-tools", params={"game": "lol"}))
    tool = next(item for item in tools if item["tool_id"] == "lol-metadata-usage-explorer")
    assert tool["validation_status"] == "ready"
    return cast(dict[str, Any], _success(client.post("/api/v1/workspaces", json=tool["spec"]), 201))


def test_metadata_activation_exposes_only_validated_metadata_capabilities(tmp_path: Path) -> None:
    settings = _settings(tmp_path)
    with _client(settings) as client:
        status = _success(client.get("/api/v1/system/status"))
        assert status["data_mode"] == "grid_metadata"
        assert status["synthetic_mode"]["status"] == "disabled"
        assert status["metadata_mode"] == {"status": "enabled", "reason": "owner_attested_metadata_active"}
        assert status["grid_mode"]["status"] == "disabled"

        datasets = _success(client.get("/api/v1/datasets/status", params={"game": "lol"}))
        assert datasets[0]["data_mode"] == "grid_metadata"
        assert datasets[0]["status"] == "partial"
        assert datasets[0]["dataset_version"].startswith("grid-metadata-usage-")
        assert datasets[0]["capability_coverage"]["available"] == 3

        capabilities = _success(client.get("/api/v1/capabilities", params={"game": "lol"}))
        metadata_available = {
            item["capability_id"] for item in capabilities if item["availability"]["metadata"] == "available"
        }
        assert metadata_available == {"CAP-LOL-001", "CAP-LOL-010", "CAP-LOL-022"}
        metrics = _success(client.get("/api/v1/metrics", params={"game": "lol"}))
        assert {item["metric_id"] for item in metrics if item["availability"]["metadata"] == "available"} == {
            "lol.metadata.observed-champion-usage.v1",
            "lol.side.performance.v1",
        }
        components = _success(client.get("/api/v1/components", params={"game": "lol"}))
        assert {item["component_id"] for item in components if item["availability"]["metadata"] == "available"} == {
            "chart.distribution",
            "table.data",
        }
        assert client.get("/api/v1/draft-rules/profile").status_code == 404

        manifest = _success(client.get("/api/v1/studio/manifest"))
        assert manifest["data_mode"] == "grid_metadata"
        assert manifest["rules_profiles"] == []
        assert "grid-team-a" not in json.dumps(manifest)
        assert "grid-ch-1" not in json.dumps(manifest)

        filters = _success(client.get("/api/v1/filter-options", params={"game": "lol"}))
        assert set(filters[0]["options"]) == {"team", "patch", "opponent"}

        workspace = _create_usage_workspace(client)
        assert workspace["data_mode"] == "grid_metadata"
        assert workspace["validation"]["data_mode"] == "grid_metadata"
        result = _success(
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
        assert result["data_mode"] == "grid_metadata"
        assert result["synthetic"] is False
        assert result["result"]["sample"]["eligible_game_count"] == 1
        evidence = _success(client.get(f"/api/v1/evidence/{result['evidence_ref']}"))
        assert evidence["data_mode"] == "grid_metadata"
        assert evidence["synthetic"] is False
        assert evidence["dataset_id"] == METADATA_DATASET_ID
        assert evidence["source_references"][0]["ref"].startswith("grid-game:")
        assert "Historical bans and draft order are unavailable." in evidence["limitations"]

        listed = _success(client.get("/api/v1/workspaces"))
        assert [item["id"] for item in listed["items"]] == [workspace["id"]]


def test_metadata_activation_preserves_excluded_game_coverage(tmp_path: Path) -> None:
    with _client(_settings(tmp_path, excluded=True)) as client:
        datasets = _success(client.get("/api/v1/datasets/status", params={"game": "lol"}))
        assert datasets[0]["status"] == "partial"
        assert "metadata_winner_unresolved" in datasets[0]["integrity_issue_categories"]
        workspace = _create_usage_workspace(client)
        result = _success(
            client.post(
                "/api/v1/queries",
                json={
                    "workspace_id": workspace["id"],
                    "revision": workspace["revision"],
                    "spec_digest": workspace["content_digest"],
                    "instance_id": "usage-table",
                    "filters": {},
                },
            )
        )
        assert result["status"] == "ok"
        assert result["result"]["sample"]["eligible_game_count"] == 1
        assert result["result"]["sample"]["excluded_game_count"] == 1
        assert "metadata_winner_unresolved" in {
            item["code"] for item in result["result"]["sample"]["exclusion_reasons"]
        }


def test_metadata_activation_uses_final_dataset_assessment_for_eligibility(tmp_path: Path) -> None:
    with _client(_settings(tmp_path, final_exclusion=True)) as client:
        datasets = _success(client.get("/api/v1/datasets/status", params={"game": "lol"}))
        assert datasets[0]["status"] == "partial"
        assert "game_not_finished" in datasets[0]["integrity_issue_categories"]
        workspace = _create_usage_workspace(client)
        result = _success(
            client.post(
                "/api/v1/queries",
                json={
                    "workspace_id": workspace["id"],
                    "revision": workspace["revision"],
                    "spec_digest": workspace["content_digest"],
                    "instance_id": "usage-table",
                    "filters": {},
                },
            )
        )
        sample = result["result"]["sample"]
        assert sample["eligible_game_count"] == 1
        assert sample["excluded_game_count"] == 1
        assert {item["code"] for item in sample["exclusion_reasons"]} == {"game_not_finished"}
        evidence = _success(client.get(f"/api/v1/evidence/{result['evidence_ref']}"))
        statuses = {item["status"] for item in evidence["source_references"]}
        assert statuses == {"eligible", "excluded"}


def test_metadata_activation_rejects_modified_champion_assignments(tmp_path: Path) -> None:
    settings = _settings(tmp_path)
    export_path = settings.metadata_export
    assert export_path is not None
    payload = json.loads(export_path.read_text(encoding="utf-8"))
    payload["records"]["roster_entries"][0]["champion_id"] = "grid-ch-10"
    export_path.write_text(json.dumps(payload), encoding="utf-8")
    with pytest.raises(ConfigError, match="metadata activation"):
        create_app(settings)


def test_metadata_activation_rejects_incorrect_exclusion_ledger(tmp_path: Path) -> None:
    settings = _settings(tmp_path, excluded=True)
    export_path = settings.metadata_export
    assert export_path is not None
    payload = json.loads(export_path.read_text(encoding="utf-8"))
    payload["excluded_games"] = []
    export_path.write_text(json.dumps(payload), encoding="utf-8")
    with pytest.raises(ConfigError, match="metadata activation"):
        create_app(settings)


def test_metadata_activation_rejects_eligibility_inconsistency(tmp_path: Path) -> None:
    settings = _settings(tmp_path)
    export_path = settings.metadata_export
    assert export_path is not None
    payload = json.loads(export_path.read_text(encoding="utf-8"))
    payload["records"]["games"][0]["finished"] = False
    payload["records_digest"] = activation_records_digest(payload["records"])
    export_path.write_text(json.dumps(payload), encoding="utf-8")
    with pytest.raises(ConfigError, match="metadata activation"):
        create_app(settings)


def test_metadata_activation_rejects_stale_or_mismatched_attestation(tmp_path: Path) -> None:
    settings = _settings(tmp_path)
    export_path = settings.metadata_export
    assert export_path is not None
    payload = json.loads(export_path.read_text(encoding="utf-8"))
    payload["records"]["dataset_version"] = "grid-metadata-usage-" + "0" * 16
    export_path.write_text(json.dumps(payload), encoding="utf-8")
    with pytest.raises(ConfigError, match="metadata activation"):
        create_app(settings)


def test_synthetic_and_metadata_workspaces_are_isolated(tmp_path: Path) -> None:
    database = tmp_path / "state" / "app.sqlite"
    synthetic = Settings.from_env({"MATCHBRAID_APP_DB": str(database)})
    with _client(synthetic) as client:
        tools = _success(client.get("/api/v1/predefined-tools", params={"game": "lol"}))
        tool = next(item for item in tools if item["tool_id"] == "lol-metadata-usage-explorer")
        workspace = _success(client.post("/api/v1/workspaces", json=tool["spec"]), 201)
        synthetic_id = workspace["id"]

    metadata = _settings(tmp_path)
    with _client(metadata) as client:
        assert _success(client.get("/api/v1/workspaces"))["items"] == []
        assert client.get(f"/api/v1/workspaces/{synthetic_id}").status_code == 404
        assert client.get(f"/api/v1/workspaces/{synthetic_id}").status_code == 404


def test_metadata_capabilities_are_not_available_before_activation(tmp_path: Path) -> None:
    settings = Settings.from_env({"MATCHBRAID_APP_DB": str(tmp_path / "app.sqlite")})
    with _client(settings) as client:
        capabilities = _success(client.get("/api/v1/capabilities", params={"game": "lol"}))
        metrics = _success(client.get("/api/v1/metrics", params={"game": "lol"}))
        components = _success(client.get("/api/v1/components", params={"game": "lol"}))
        status = _success(client.get("/api/v1/system/status"))
    assert status["metadata_mode"]["status"] == "disabled"
    assert all(item["availability"]["metadata"] != "available" for item in capabilities)
    assert all(item["availability"]["metadata"] != "available" for item in metrics)
    assert all(item["availability"]["metadata"] != "available" for item in components)


def test_metadata_mode_requires_external_activation_artifacts(tmp_path: Path) -> None:
    with pytest.raises(ConfigError):
        Settings.from_env(
            {
                "MATCHBRAID_APP_DB": str(tmp_path / "app.sqlite"),
                "MATCHBRAID_DATA_MODE": "grid_metadata",
            }
        )

    export, attestation = _write_activation(tmp_path)
    link = tmp_path / "activation-link.json"
    link.symlink_to(export)
    with pytest.raises(ConfigError):
        Settings.from_env(
            {
                "MATCHBRAID_APP_DB": str(tmp_path / "app.sqlite"),
                "MATCHBRAID_DATA_MODE": "grid_metadata",
                "MATCHBRAID_METADATA_EXPORT": str(link),
                "MATCHBRAID_METADATA_ATTESTATION": str(attestation),
            }
        )

    inside = Path.cwd() / "metadata-export.json"
    inside.write_text(export.read_text(encoding="utf-8"), encoding="utf-8")
    try:
        with pytest.raises(ConfigError):
            Settings.from_env(
                {
                    "MATCHBRAID_APP_DB": str(tmp_path / "app.sqlite"),
                    "MATCHBRAID_DATA_MODE": "grid_metadata",
                    "MATCHBRAID_METADATA_EXPORT": str(inside),
                    "MATCHBRAID_METADATA_ATTESTATION": str(export),
                }
            )
    finally:
        inside.unlink()
