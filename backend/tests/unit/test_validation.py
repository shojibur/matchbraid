from __future__ import annotations

import dataclasses
import json
import re
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest

from matchbraid.registries import Availability, Registry, default_registry
from matchbraid.workspaces.spec import WorkspaceSpec, spec_digest
from matchbraid.workspaces.validation import (
    IssueCode,
    WorkspaceValidation,
    executable_instance_ids,
    validate_workspace,
)
from tests.conftest import EXAMPLE_NAMES, load_example

Example = Callable[[str], dict[str, Any]]
WORKSPACE_SPEC_DOC = Path(__file__).parents[3] / "docs" / "WORKSPACE_SPEC.md"
AVAILABLE = Availability(synthetic="available", grid="unverified", reason="synthetic_test_fixture")
UNAVAILABLE = Availability(synthetic="unavailable", grid="unverified", reason="synthetic_test_fixture")


def validate(raw: object, registry: Registry | None = None) -> WorkspaceValidation:
    return validate_workspace(raw, registry or default_registry())[0]


def codes(validation: WorkspaceValidation) -> set[IssueCode]:
    return {issue.code for issue in validation.issues}


def registry_with_available(*, components: set[str], metrics: set[str], capabilities: set[str]) -> Registry:
    """Exactly the listed entries are available; every other entry is unavailable (or unsupported)."""
    base = default_registry()

    def pick(key: str, wanted: set[str], current: Availability) -> Availability:
        if key in wanted:
            return AVAILABLE
        return current if current.synthetic == "unsupported" else UNAVAILABLE

    return dataclasses.replace(
        base,
        components={
            key: dataclasses.replace(value, availability=pick(key, components, value.availability))
            for key, value in base.components.items()
        },
        metrics={
            key: value.model_copy(update={"availability": pick(key, metrics, value.availability)})
            for key, value in base.metrics.items()
        },
        capabilities={
            key: value.model_copy(update={"availability": pick(key, capabilities, value.availability)})
            for key, value in base.capabilities.items()
        },
    )


def test_fixtures_match_the_documented_examples() -> None:
    blocks = [json.loads(block) for block in re.findall(r"```json\n(.*?)\n```", WORKSPACE_SPEC_DOC.read_text(), re.S)]
    documented = [block for block in blocks if isinstance(block, dict) and "workspace" in block]
    assert documented == [load_example(name) for name in EXAMPLE_NAMES]


# Only the LoL observed pick/ban metric is implemented (synthetic mode); other examples stay unavailable.
_EXPECTED_EXAMPLE_STATUS = {
    "lol_pick_ban_explorer": ("ready", "partial", "synthetic-lol-draft-v1"),
    "fearless_draft": ("ready", "partial", "synthetic-lol-draft-v1"),
    "valorant_map_performance": ("ready", "partial", "synthetic-valorant-tactical-v1"),
    "ai_generated_custom": ("ready", "partial", "synthetic-lol-draft-v1"),
}


@pytest.mark.parametrize("name", EXAMPLE_NAMES)
def test_documented_examples_validate_to_their_honest_current_status(name: str) -> None:
    validation, spec = validate_workspace(load_example(name), default_registry())
    assert spec is not None
    status, dataset_status, dataset_version = _EXPECTED_EXAMPLE_STATUS[name]
    assert validation.status == status
    assert all(issue.severity == "unavailable" for issue in validation.issues)
    expected_component = "available" if status == "ready" else "unavailable"
    assert {state.status for state in validation.components} == {expected_component}
    assert all(state.executable == (status == "ready") for state in validation.components)
    assert validation.spec_digest == spec_digest(spec)
    assert validation.dataset_status == dataset_status
    assert validation.dataset_version == dataset_version


def test_all_examples_share_one_contract() -> None:
    required = set(WorkspaceSpec.model_fields) - {"scenarios"}
    for name in EXAMPLE_NAMES:
        keys = set(load_example(name))
        assert required <= keys <= set(WorkspaceSpec.model_fields)


def test_ready_when_everything_required_is_available(example: Example) -> None:
    registry = registry_with_available(
        components={"chart.distribution", "table.data"},
        metrics={"lol.draft.observed-counts.v1"},
        capabilities={"CAP-LOL-001", "CAP-LOL-003", "CAP-LOL-004", "CAP-LOL-006"},
    )
    validation = validate(example("lol_pick_ban_explorer"), registry)
    assert validation.status == "ready"
    assert validation.issues == []
    assert all(state.executable for state in validation.components)
    assert executable_instance_ids(validation) == {state.instance_id for state in validation.components}


def test_partial_only_under_allow_partial_with_some_available_components(example: Example) -> None:
    registry = registry_with_available(
        components={"chart.comparison"},
        metrics={"val.map.outcome-counts.v1"},
        capabilities={"CAP-VAL-001", "CAP-VAL-002", "CAP-VAL-003", "CAP-VAL-004"},
    )
    validation = validate(example("valorant_map_performance"), registry)
    assert validation.status == "partial"
    assert [state.status for state in validation.components] == ["available", "unavailable"]
    assert [state.executable for state in validation.components] == [True, False]
    assert executable_instance_ids(validation) == {"map-comparison"}


def test_require_all_never_degrades_to_partial(example: Example) -> None:
    registry = registry_with_available(
        components={"chart.distribution"},
        metrics={"lol.draft.observed-counts.v1"},
        capabilities={"CAP-LOL-001", "CAP-LOL-003", "CAP-LOL-004", "CAP-LOL-006"},
    )
    validation = validate(example("lol_pick_ban_explorer"), registry)
    assert validation.status == "unavailable"
    assert [state.status for state in validation.components] == ["available", "unavailable"]
    assert not any(state.executable for state in validation.components)
    assert executable_instance_ids(validation) == frozenset()


def test_invalid_workspace_has_no_executable_components(example: Example) -> None:
    spec = example("lol_pick_ban_explorer")
    spec["components"][0]["component_id"] = "chart.unregistered"
    validation = validate(spec)
    assert validation.status == "invalid"
    assert validation.components == []
    assert executable_instance_ids(validation) == frozenset()


def test_digest_is_reproducible_and_ignores_server_identity(example: Example) -> None:
    first = example("lol_pick_ban_explorer")
    second = example("lol_pick_ban_explorer")
    second["workspace"]["id"] = "a" * 32
    second["workspace"]["revision"] = 7
    assert validate(first).spec_digest == validate(second).spec_digest
    second["workspace"]["title"] = "Renamed"
    assert validate(first).spec_digest != validate(second).spec_digest


def test_unknown_fields_are_rejected(example: Example) -> None:
    spec = example("lol_pick_ban_explorer")
    spec["components"][0]["script"] = "noop"
    validation = validate(spec)
    assert validation.status == "invalid"
    assert validation.spec_digest is None
    assert any(i.code == IssueCode.UNKNOWN_FIELD and i.field_path == "components[0].script" for i in validation.issues)


@pytest.mark.parametrize("version", [0, 2, "1", None, 1.0])
def test_unsupported_schema_versions_are_rejected(example: Example, version: object) -> None:
    spec = example("lol_pick_ban_explorer")
    spec["schema_version"] = version
    assert codes(validate(spec)) == {IssueCode.SCHEMA_VERSION_UNSUPPORTED}


def test_missing_schema_version_is_rejected(example: Example) -> None:
    spec = example("lol_pick_ban_explorer")
    del spec["schema_version"]
    assert codes(validate(spec)) == {IssueCode.FIELD_REQUIRED}


@pytest.mark.parametrize(
    ("position", "code"),
    [
        ({"x": 10, "y": 0, "w": 4, "h": 10}, IssueCode.LAYOUT_OUT_OF_BOUNDS),
        ({"x": 4, "y": 0, "w": 4, "h": 10}, IssueCode.LAYOUT_OVERLAP),
        ({"x": -1, "y": 0, "w": 4, "h": 10}, IssueCode.INVALID_VALUE),
        ({"x": 8, "y": 0, "w": 0, "h": 10}, IssueCode.INVALID_VALUE),
    ],
)
def test_invalid_layout_coordinates_are_rejected(example: Example, position: dict[str, int], code: IssueCode) -> None:
    spec = example("lol_pick_ban_explorer")
    spec["components"][1]["position"] = position
    validation = validate(spec)
    assert validation.status == "invalid"
    assert code in codes(validation)


def test_layout_coordinates_must_be_integers(example: Example) -> None:
    spec = example("lol_pick_ban_explorer")
    spec["components"][0]["position"]["x"] = "0"
    assert IssueCode.INVALID_TYPE in codes(validate(spec))


def test_duplicate_component_identifiers_are_rejected(example: Example) -> None:
    spec = example("lol_pick_ban_explorer")
    spec["components"][1]["instance_id"] = spec["components"][0]["instance_id"]
    spec["components"][1]["position"] = {"x": 8, "y": 0, "w": 4, "h": 10}
    assert IssueCode.DUPLICATE_IDENTIFIER in codes(validate(spec))


@pytest.mark.parametrize(
    ("mutate", "code"),
    [
        (lambda s: s["components"][0].update(component_id="chart.unregistered"), IssueCode.COMPONENT_UNKNOWN),
        (lambda s: s["components"][0].update(component_version=2), IssueCode.COMPONENT_VERSION_UNSUPPORTED),
        (lambda s: s["components"][0].update(metric_id="lol.unregistered.v1"), IssueCode.METRIC_UNKNOWN),
        (
            lambda s: s["data_requirements"]["metrics"].append("val.map.outcome-counts.v1"),
            IssueCode.METRIC_GAME_MISMATCH,
        ),
        (lambda s: s["components"][0].update(metric_id=None), IssueCode.METRIC_REQUIRED),
        (lambda s: s["data_requirements"]["capabilities"].append("CAP-LOL-999"), IssueCode.CAPABILITY_UNKNOWN),
        (lambda s: s["data_requirements"]["capabilities"].append("CAP-VAL-001"), IssueCode.CAPABILITY_GAME_MISMATCH),
        (lambda s: s["data_requirements"]["capabilities"].remove("CAP-LOL-003"), IssueCode.CAPABILITY_NOT_DECLARED),
        (lambda s: s["data_requirements"]["metrics"].clear(), IssueCode.METRIC_NOT_DECLARED),
        (
            lambda s: s["components"][0]["required_capabilities"].remove("CAP-LOL-006"),
            IssueCode.METRIC_CAPABILITY_MISSING,
        ),
        (lambda s: s["components"][0].update(component_id="chart.comparison"), IssueCode.METRIC_COMPONENT_INCOMPATIBLE),
        (lambda s: s["workspace"].update(game="valorant"), IssueCode.METRIC_GAME_MISMATCH),
        (lambda s: s["workspace"]["origin"].update(template_id="synthetic.template.v1"), IssueCode.ORIGIN_INVALID),
    ],
)
def test_unknown_or_inconsistent_registry_references_are_rejected(
    example: Example, mutate: Callable[[dict[str, Any]], None], code: IssueCode
) -> None:
    spec = example("lol_pick_ban_explorer")
    mutate(spec)
    validation = validate(spec)
    assert validation.status == "invalid"
    assert code in codes(validation)


@pytest.mark.parametrize(
    ("mutate", "code"),
    [
        (lambda s: s["shared_filters"][0].update(kind="region"), IssueCode.FILTER_KIND_UNKNOWN),
        (lambda s: s["shared_filters"][0].update(kind="map"), IssueCode.FILTER_GAME_MISMATCH),
        (
            lambda s: s["shared_filters"][0]["component_scope"].append("missing-component"),
            IssueCode.FILTER_SCOPE_UNKNOWN,
        ),
        (
            lambda s: s["interactions"][0].update(source_filter_id="missing-filter"),
            IssueCode.INTERACTION_FILTER_UNKNOWN,
        ),
        (lambda s: s["interactions"][0]["targets"].append("missing-component"), IssueCode.INTERACTION_TARGET_UNKNOWN),
        (lambda s: s["interactions"][0].update(action="navigate"), IssueCode.INTERACTION_UNSUPPORTED),
        (lambda s: s["interactions"][0].update(event="row.clicked"), IssueCode.INTERACTION_UNSUPPORTED),
    ],
)
def test_invalid_filter_and_interaction_references_are_rejected(
    example: Example, mutate: Callable[[dict[str, Any]], None], code: IssueCode
) -> None:
    spec = example("lol_pick_ban_explorer")
    mutate(spec)
    assert code in codes(validate(spec))


def test_interaction_targets_must_be_inside_filter_scope(example: Example) -> None:
    spec = example("lol_pick_ban_explorer")
    spec["shared_filters"][0]["component_scope"] = ["draft-counts"]
    assert IssueCode.INTERACTION_TARGET_OUT_OF_SCOPE in codes(validate(spec))


def test_filter_defaults_are_checked_against_closed_sets(example: Example) -> None:
    spec = example("fearless_draft")
    spec["shared_filters"][0]["default"] = "best_of_7"
    assert IssueCode.FILTER_DEFAULT_INVALID in codes(validate(spec))


@pytest.mark.parametrize(
    ("parameters", "code"),
    [
        ({"measure": "count", "split_by": "pick"}, IssueCode.INVALID_TYPE),
        ({"measure": "win_rate", "split_by": ["pick"]}, IssueCode.VALUE_NOT_ALLOWED),
        ({"measure": "count", "split_by": ["pick", "pick"]}, IssueCode.INVALID_VALUE),
        ({"measure": "count", "split_by": ["pick"], "limit": 5}, IssueCode.UNKNOWN_FIELD),
        ({"split_by": ["pick"]}, IssueCode.FIELD_REQUIRED),
    ],
)
def test_component_parameters_are_typed(example: Example, parameters: dict[str, Any], code: IssueCode) -> None:
    spec = example("lol_pick_ban_explorer")
    spec["components"][0]["parameters"] = parameters
    validation = validate(spec)
    assert validation.status == "invalid"
    assert code in codes(validation)
    assert all(i.field_path and i.field_path.startswith("components[0].parameters") for i in validation.issues)


def test_draft_board_parameters_reject_unsupported_series_length(example: Example) -> None:
    spec = example("fearless_draft")
    spec["components"][0]["parameters"]["best_of"] = 4
    assert IssueCode.VALUE_NOT_ALLOWED in codes(validate(spec))


@pytest.mark.parametrize(
    "text",
    [
        "SELECT * FROM games",
        "select champion from picks where team = 1",
        "x'; DROP TABLE workspaces; --",
        "<script>alert(1)</script>",
        "javascript:void(0)",
        "${process.env}",
        "{{ constructor }}",
        "() => fetch('/')",
        "__import__('os')",
        "read_parquet('/data/*.parquet')",
    ],
)
def test_executable_code_and_sql_are_rejected(example: Example, text: str) -> None:
    spec = example("lol_pick_ban_explorer")
    spec["workspace"]["description"] = text
    validation = validate(spec)
    assert validation.status == "invalid"
    assert IssueCode.EXECUTABLE_CONTENT_REJECTED in codes(validation)


@pytest.mark.parametrize(
    "text",
    ["Select champions from the opponent pool", "Update notes before scrims", "Review bans; then picks"],
)
def test_ordinary_coaching_prose_is_not_flagged(example: Example, text: str) -> None:
    spec = example("lol_pick_ban_explorer")
    spec["workspace"]["description"] = text
    assert validate(spec).status == "ready"


def test_excessive_sizes_are_rejected(example: Example) -> None:
    spec = example("lol_pick_ban_explorer")
    spec["workspace"]["title"] = "x" * 121
    assert IssueCode.SIZE_LIMIT_EXCEEDED in codes(validate(spec))

    spec = example("lol_pick_ban_explorer")
    spec["components"] = [
        {**spec["components"][0], "instance_id": f"c{index}", "position": {"x": 0, "y": index, "w": 1, "h": 1}}
        for index in range(25)
    ]
    assert IssueCode.SIZE_LIMIT_EXCEEDED in codes(validate(spec))


def test_excessive_nesting_is_rejected(example: Example) -> None:
    spec = example("lol_pick_ban_explorer")
    nested: Any = "leaf"
    for _ in range(10):
        nested = [nested]
    spec["components"][0]["parameters"]["split_by"] = nested
    assert codes(validate(spec)) == {IssueCode.SPEC_TOO_DEEP}


def test_non_object_specs_are_rejected() -> None:
    assert codes(validate([1, 2, 3])) == {IssueCode.SPEC_NOT_OBJECT}


def test_evidence_classifications_and_references_are_checked(example: Example) -> None:
    spec = example("lol_pick_ban_explorer")
    spec["components"][0]["evidence_policy"]["allowed_classifications"] = ["ai_generated_interpretation"]
    assert IssueCode.EVIDENCE_CLASSIFICATION_NOT_ALLOWED in codes(validate(spec))

    spec = example("lol_pick_ban_explorer")
    spec["evidence_references"] = ["ev_abcdef123456"]
    assert IssueCode.EVIDENCE_REFERENCE_UNKNOWN in codes(validate(spec))


def test_unsupported_capability_is_reported_distinctly(example: Example) -> None:
    spec = example("valorant_map_performance")
    spec["data_requirements"]["capabilities"].append("CAP-VAL-014")
    validation = validate(spec)
    assert validation.status == "partial"
    assert IssueCode.CAPABILITY_UNSUPPORTED in codes(validation)


def test_issues_never_echo_submitted_values(example: Example) -> None:
    secret = "synthetic-private-marker"
    spec = example("lol_pick_ban_explorer")
    spec["workspace"]["description"] = f"SELECT * FROM {secret}"
    spec["layout"]["columns"] = f"{secret}"
    rendered = validate(spec).model_dump_json()
    assert secret not in rendered
