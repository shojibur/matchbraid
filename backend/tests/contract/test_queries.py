"""POST /queries, GET /evidence/{ref}, and GET /filter-options against the synthetic dataset."""

from __future__ import annotations

import dataclasses
from collections.abc import Callable, Iterator
from typing import Any

import pytest
from fastapi.testclient import TestClient

from matchbraid.analytics import synthetic_lol_draft
from matchbraid.analytics.lol_draft import LolDraftAnalytics
from matchbraid.analytics.metrics import MetricBindingError, bind_implementations, lol_draft_observed_counts
from matchbraid.config import ConfigError, Settings
from matchbraid.main import create_app
from matchbraid.registries import Availability, Registry, default_registry
from tests.contract.test_api import assert_error, assert_success

Example = Callable[[str], dict[str, Any]]
UNAVAILABLE = Availability(synthetic="unavailable", grid="unverified", reason="synthetic_test_fixture")


def create(client: TestClient, spec: dict[str, Any]) -> dict[str, Any]:
    record: dict[str, Any] = assert_success(client.post("/api/v1/workspaces", json=spec), 201)
    return record


def query(
    client: TestClient,
    record: dict[str, Any],
    instance_id: str,
    filters: dict[str, Any] | None = None,
    **overrides: Any,
) -> Any:
    body = {
        "workspace_id": record["id"],
        "revision": record["revision"],
        "spec_digest": record["content_digest"],
        "instance_id": instance_id,
        "filters": filters or {},
        **overrides,
    }
    return client.post("/api/v1/queries", json=body)


def counts(result: dict[str, Any]) -> dict[str, tuple[int, int]]:
    return {
        row["champion_name"].removesuffix(" (synthetic)"): (row["pick_count"], row["ban_count"])
        for row in result["result"]["rows"]
    }


def test_filter_options_come_from_the_synthetic_dataset(client: TestClient) -> None:
    entries = {item["game"]: item for item in assert_success(client.get("/api/v1/filter-options"))}
    lol = entries["lol"]
    assert lol["synthetic"] is True
    assert lol["dataset_version"] == "synthetic-lol-draft-v1"
    assert [option["value"] for option in lol["options"]["team"]] == [
        "syn-aurora",
        "syn-basalt",
        "syn-cobalt",
        "syn-dune",
        "syn-ember",
    ]
    assert [option["value"] for option in lol["options"]["patch"]] == ["syn-1.1", "syn-1.2", "syn-1.3"]
    assert entries["valorant"]["synthetic"] is True
    assert entries["valorant"]["dataset_version"] == "synthetic-valorant-tactical-v1"
    assert entries["valorant"]["dataset_status"] == "partial"
    assert {option["value"] for option in entries["valorant"]["options"]["map"]} == {
        "val-map-harbor",
        "val-map-canyon",
        "val-map-forge",
    }


def test_query_executes_the_registered_metric_and_resolves_matching_evidence(
    client: TestClient, example: Example
) -> None:
    record = create(client, example("lol_pick_ban_explorer"))
    result = assert_success(query(client, record, "draft-counts", {"opponent": "syn-aurora"}))
    assert result["status"] == "ok"
    assert result["synthetic"] is True and result["data_mode"] == "synthetic"
    assert result["metric_id"] == "lol.draft.observed-counts.v1"
    assert result["evidence_classification"] == "verified_derived_calculation"
    assert counts(result)["Nova"] == (0, 6)
    sample = result["result"]["sample"]
    assert (sample["eligible_game_count"], sample["excluded_game_count"]) == (6, 5)
    applied = {item["filter_id"]: item["value"] for item in result["applied_filters"]}
    assert applied == {"opponent": "syn-aurora", "patch": None}

    evidence = assert_success(client.get(f"/api/v1/evidence/{result['evidence_ref']}"))
    assert evidence["evidence_ref"] == result["evidence_ref"]
    assert evidence["synthetic"] is True
    assert evidence["classification"] == "verified_derived_calculation"
    assert evidence["metric_name"] == "Observed champion pick and ban counts"
    assert evidence["calculation_version"] == result["calculation_version"]
    assert evidence["dataset_version"] == "synthetic-lol-draft-v1"
    assert evidence["dataset_digest"].startswith("sha256:")
    assert evidence["workspace_revision"] == record["revision"]
    assert evidence["spec_digest"] == record["content_digest"]
    assert evidence["applied_filters"] == result["applied_filters"]
    assert evidence["sample"] == sample
    assert {item["code"] for item in evidence["sample"]["exclusion_reasons"]} == {
        "session_invalid",
        "game_not_finished",
        "conflicting_duplicate_action",
        "champion_reference_unknown",
        "draft_incomplete",
    }
    assert len(evidence["source_references"]) == 11
    assert all(item["ref"].startswith("synthetic://") for item in evidence["source_references"])
    assert any("Synthetic" in item for item in evidence["limitations"])
    assert evidence["unit_of_analysis"] and evidence["calculation_definition"] and evidence["eligibility_policy"]


def test_chart_and_table_share_one_metric_contract(client: TestClient, example: Example) -> None:
    record = create(client, example("lol_pick_ban_explorer"))
    filters = {"opponent": "syn-dune", "patch": "syn-1.3"}
    chart = assert_success(query(client, record, "draft-counts", filters))
    table = assert_success(query(client, record, "draft-table", filters))
    assert chart["result"]["rows"] == table["result"]["rows"]
    assert chart["result"]["sample"] == table["result"]["sample"]
    assert chart["evidence_ref"] != table["evidence_ref"]  # evidence is per executed component query


def test_evidence_reflects_the_exact_executed_query(client: TestClient, example: Example) -> None:
    record = create(client, example("lol_pick_ban_explorer"))
    unfiltered = assert_success(query(client, record, "draft-counts"))
    filtered = assert_success(query(client, record, "draft-counts", {"opponent": "syn-aurora", "patch": "syn-1.2"}))
    assert unfiltered["evidence_ref"] != filtered["evidence_ref"]
    again = assert_success(query(client, record, "draft-counts", {"opponent": "syn-aurora", "patch": "syn-1.2"}))
    assert again["evidence_ref"] == filtered["evidence_ref"]  # deterministic for an identical query

    first = assert_success(client.get(f"/api/v1/evidence/{unfiltered['evidence_ref']}"))
    second = assert_success(client.get(f"/api/v1/evidence/{filtered['evidence_ref']}"))
    assert {item["value"] for item in first["applied_filters"]} == {None}
    assert {item["filter_id"]: item["value"] for item in second["applied_filters"]} == {
        "opponent": "syn-aurora",
        "patch": "syn-1.2",
    }
    assert first["sample"]["eligible_game_count"] == 9
    assert second["sample"]["eligible_game_count"] == 3


def test_spec_defaults_apply_when_filters_are_omitted(client: TestClient, example: Example) -> None:
    spec = example("lol_pick_ban_explorer")
    spec["shared_filters"][0]["default"] = "syn-aurora"
    record = create(client, spec)
    result = assert_success(query(client, record, "draft-table"))
    assert result["applied_filters"][0]["value"] == "syn-aurora"
    cleared = assert_success(query(client, record, "draft-table", {"opponent": None}))
    assert cleared["applied_filters"][0]["value"] is None
    assert cleared["result"]["sample"]["eligible_game_count"] == 9


def test_all_excluded_scope_is_insufficient_evidence_not_zero(client: TestClient, example: Example) -> None:
    record = create(client, example("lol_pick_ban_explorer"))
    result = assert_success(query(client, record, "draft-counts", {"opponent": "syn-ember", "patch": "syn-1.1"}))
    assert result["status"] == "no_eligible_games"
    assert result["evidence_classification"] == "insufficient_evidence"
    assert result["result"]["rows"] == []
    assert result["result"]["sample"]["excluded_game_count"] == 2


def test_stale_revision_or_digest_is_rejected(client: TestClient, example: Example) -> None:
    record = create(client, example("lol_pick_ban_explorer"))
    assert_error(query(client, record, "draft-counts", revision=2), 409, "WORKSPACE_STALE")
    assert_error(query(client, record, "draft-counts", spec_digest="sha256:" + "0" * 64), 409, "WORKSPACE_STALE")

    edited = record["spec"]
    edited["workspace"]["title"] = "Edited synthetic review"
    updated = assert_success(
        client.put(f"/api/v1/workspaces/{record['id']}", params={"expected_revision": 1}, json=edited)
    )
    assert_error(query(client, record, "draft-counts"), 409, "WORKSPACE_STALE")
    assert_success(query(client, updated, "draft-counts"))


def test_unknown_workspace_and_component_are_rejected(client: TestClient, example: Example) -> None:
    record = create(client, example("lol_pick_ban_explorer"))
    assert_error(query(client, record, "draft-counts", workspace_id="b" * 32), 404, "WORKSPACE_NOT_FOUND")
    assert_error(query(client, record, "not-a-component"), 404, "COMPONENT_NOT_FOUND")


@pytest.mark.parametrize(
    ("filters", "status", "code"),
    [
        ({"map": "syn-1.1"}, 422, "FILTER_INVALID"),  # not a filter of this workspace/component
        ({"opponent": "syn-unlisted"}, 422, "FILTER_INVALID"),  # unknown team reference
        ({"patch": "syn-9.9"}, 422, "FILTER_INVALID"),  # not an available option
        ({"opponent": "drop table teams"}, 422, "REQUEST_INVALID"),  # fails the value pattern
        ({"opponent": 7}, 422, "REQUEST_INVALID"),  # strict typing
    ],
)
def test_invalid_filters_are_rejected(
    client: TestClient, example: Example, filters: dict[str, Any], status: int, code: str
) -> None:
    record = create(client, example("lol_pick_ban_explorer"))
    assert_error(query(client, record, "draft-counts", filters), status, code)


def test_request_cannot_smuggle_sql_validation_or_unknown_fields(client: TestClient, example: Example) -> None:
    record = create(client, example("lol_pick_ban_explorer"))
    for extra in ({"sql": "select 1"}, {"validation": {"status": "ready"}}, {"metric_id": "x"}):
        assert_error(query(client, record, "draft-counts", **extra), 422, "REQUEST_INVALID")


def test_unavailable_workspace_components_never_execute(client: TestClient, example: Example) -> None:
    fearless = create(client, example("fearless_draft"))
    assert_error(query(client, fearless, "draft-board"), 422, "METRIC_NOT_IMPLEMENTED")
    unavailable_spec = example("valorant_map_performance")
    unavailable_spec["data_requirements"]["capabilities"].append("CAP-VAL-014")
    for component in unavailable_spec["components"]:
        component["required_capabilities"].append("CAP-VAL-014")
    valorant = create(client, unavailable_spec)
    assert_error(query(client, valorant, "map-events"), 422, "COMPONENT_NOT_EXECUTABLE")


@pytest.fixture
def table_unavailable_client(settings: Settings) -> Iterator[TestClient]:
    base = default_registry()
    registry: Registry = dataclasses.replace(
        base,
        components={
            key: dataclasses.replace(value, availability=UNAVAILABLE) if key == "table.data" else value
            for key, value in base.components.items()
        },
    )
    with TestClient(create_app(settings, registry), base_url="http://127.0.0.1") as test_client:
        yield test_client


def test_require_all_blocks_every_component_when_one_is_unavailable(
    table_unavailable_client: TestClient, example: Example
) -> None:
    record = create(table_unavailable_client, example("lol_pick_ban_explorer"))
    assert record["validation"]["status"] == "unavailable"
    assert_error(query(table_unavailable_client, record, "draft-counts"), 422, "COMPONENT_NOT_EXECUTABLE")
    assert_error(query(table_unavailable_client, record, "draft-table"), 422, "COMPONENT_NOT_EXECUTABLE")


def test_allow_partial_executes_only_individually_available_components(
    table_unavailable_client: TestClient, example: Example
) -> None:
    spec = example("lol_pick_ban_explorer")
    spec["data_requirements"]["coverage_policy"] = "allow_partial"
    record = create(table_unavailable_client, spec)
    assert record["validation"]["status"] == "partial"
    assert assert_success(query(table_unavailable_client, record, "draft-counts"))["status"] == "ok"
    assert_error(query(table_unavailable_client, record, "draft-table"), 422, "COMPONENT_NOT_EXECUTABLE")


def test_unknown_metric_cannot_be_saved_or_executed(client: TestClient, example: Example) -> None:
    spec = example("lol_pick_ban_explorer")
    spec["components"][0]["metric_id"] = "lol.draft.unregistered.v1"
    error = assert_error(client.post("/api/v1/workspaces", json=spec), 422, "WORKSPACE_SPEC_INVALID")
    assert "METRIC_UNKNOWN" in {issue["code"] for issue in error["issues"]}


def test_metric_without_implementation_is_rejected_at_query_time(settings: Settings, example: Example) -> None:
    app = create_app(settings)
    with TestClient(app, base_url="http://127.0.0.1") as test_client:
        record = create(test_client, example("lol_pick_ban_explorer"))
        app.state.metric_implementations = {}
        assert_error(query(test_client, record, "draft-counts"), 422, "METRIC_NOT_IMPLEMENTED")


def test_available_metric_must_have_a_matching_implementation() -> None:
    registry = default_registry()
    with pytest.raises(MetricBindingError):
        bind_implementations(registry, [])
    implementation = lol_draft_observed_counts(LolDraftAnalytics(synthetic_lol_draft.load()))
    wrong_dataset = dataclasses.replace(registry, datasets={})
    with pytest.raises(MetricBindingError):
        bind_implementations(wrong_dataset, [implementation])


def test_evidence_policy_must_allow_the_result_classification(client: TestClient, example: Example) -> None:
    spec = example("lol_pick_ban_explorer")
    for component in spec["components"]:
        component["evidence_policy"]["allowed_classifications"] = ["directly_observed_event"]
    record = create(client, spec)
    assert_error(query(client, record, "draft-counts"), 422, "EVIDENCE_POLICY_UNSATISFIED")


@pytest.mark.parametrize(
    ("reference", "status", "code"),
    [
        ("ev_" + "0" * 40, 404, "EVIDENCE_NOT_FOUND"),
        ("ev_not-a-reference", 404, "EVIDENCE_NOT_FOUND"),
        ("..%2F..%2Fetc%2Fpasswd", 404, "NOT_FOUND"),  # never reaches the evidence route
        ("synthetic:lol-draft:games:syn-g01", 404, "EVIDENCE_NOT_FOUND"),
        ("ev_" + "a" * 80, 422, "REQUEST_INVALID"),
    ],
)
def test_evidence_references_are_opaque_and_validated(
    client: TestClient, reference: str, status: int, code: str
) -> None:
    assert_error(client.get(f"/api/v1/evidence/{reference}"), status, code)


def test_evidence_store_is_bounded(client: TestClient, example: Example) -> None:
    from matchbraid.analytics.evidence import EvidenceStore

    store = EvidenceStore(capacity=2)
    record = create(client, example("lol_pick_ban_explorer"))
    client.app.state.evidence_store = store  # type: ignore[attr-defined]
    refs = [
        assert_success(query(client, record, "draft-counts", {"patch": patch}))["evidence_ref"]
        for patch in ("syn-1.1", "syn-1.2", "syn-1.3")
    ]
    assert_error(client.get(f"/api/v1/evidence/{refs[0]}"), 404, "EVIDENCE_NOT_FOUND")
    assert_success(client.get(f"/api/v1/evidence/{refs[2]}"))


def test_grid_mode_remains_rejected() -> None:
    with pytest.raises(ConfigError):
        Settings.from_env({"MATCHBRAID_DATA_MODE": "grid"})
