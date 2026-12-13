from __future__ import annotations

import re
from pathlib import Path

from matchbraid.registries import default_registry

DATA_SPEC = Path(__file__).parents[3] / "docs" / "DATA_SPEC.md"


def test_capabilities_mirror_data_spec_ids_and_support_statuses() -> None:
    documented: dict[str, str] = {}
    for line in DATA_SPEC.read_text(encoding="utf-8").splitlines():
        match = re.match(r"\| `(CAP-[A-Z]+-\d{3})` ", line)
        if match:
            documented[match.group(1)] = line.rstrip().rstrip("|").split("|")[-1].strip()

    registry = default_registry()
    assert {key: value.source_support for key, value in registry.capabilities.items()} == documented


def test_only_the_implemented_pick_ban_slice_is_available_and_only_in_synthetic_mode() -> None:
    registry = default_registry()
    entries = {
        **{key: item.availability for key, item in registry.capabilities.items()},
        **{key: item.availability for key, item in registry.metrics.items()},
        **{key: item.availability for key, item in registry.components.items()},
    }
    assert len(entries) == 67
    assert {key for key, availability in entries.items() if availability.synthetic == "available"} == {
        "CAP-LOL-001",
        "CAP-LOL-002",
        "CAP-LOL-003",
        "CAP-LOL-004",
        "CAP-LOL-006",
        "CAP-LOL-007",
        "CAP-LOL-009",
        "CAP-LOL-010",
        "CAP-LOL-011",
        "CAP-LOL-012",
        "CAP-LOL-013",
        "CAP-LOL-022",
        "CAP-RULE-001",
        "CAP-RULE-002",
        "CAP-RULE-003",
        "CAP-RULE-004",
        "CAP-RULE-005",
        "CAP-RULE-007",
        "CAP-VAL-001",
        "CAP-VAL-002",
        "CAP-VAL-003",
        "CAP-VAL-004",
        "CAP-VAL-005",
        "CAP-VAL-006",
        "CAP-VAL-007",
        "CAP-VAL-008",
        "CAP-VAL-009",
        "CAP-VAL-011",
        "CAP-VAL-013",
        "lol.draft.observed-counts.v1",
        "lol.metadata.observed-champion-usage.v1",
        "lol.player.champion-pool.v1",
        "lol.team.compositions.v1",
        "lol.opponent.performance.v1",
        "lol.side.performance.v1",
        "lol.patch.intelligence.v1",
        "lol.champion-pool.overlap.v1",
        "val.map.outcome-counts.v1",
        "val.agent.composition.v1",
        "val.round.side-performance.v1",
        "val.opponent.performance.v1",
        "val.round.outcomes.v1",
        "val.first-elimination.v1",
        "val.economy.v1",
        "val.ability-casts.v1",
        "val.operator-events.v1",
        "chart.distribution",
        "chart.comparison",
        "table.data",
        "spatial.event-map",
        "draft.selection-board",
        "draft.validation-summary",
    }
    assert all(availability.grid in {"unverified", "unsupported"} for availability in entries.values())


def test_available_metric_capabilities_are_all_available() -> None:
    registry = default_registry()
    for metric in registry.metrics.values():
        if metric.availability.synthetic == "available":
            assert all(
                registry.capabilities[cap].availability.synthetic == "available" for cap in metric.required_capabilities
            )
            assert registry.dataset(metric.game).dataset_version is not None


def test_dataset_descriptors_are_partial_or_not_configured() -> None:
    registry = default_registry()
    assert registry.dataset("lol").status == "partial"
    assert registry.dataset("valorant").status == "partial"
    assert registry.dataset("valorant").dataset_version == "synthetic-valorant-tactical-v1"


def test_unsupported_source_capability_is_unsupported_not_merely_unavailable() -> None:
    capability = default_registry().capabilities["CAP-VAL-014"]
    assert capability.availability.synthetic == "unsupported"
    assert capability.availability.grid == "unsupported"


def test_registry_cross_references_resolve() -> None:
    registry = default_registry()
    for metric in registry.metrics.values():
        assert metric.game in registry.games
        assert set(metric.required_capabilities) <= set(registry.capabilities)
        assert all(registry.capabilities[cap].game == metric.game for cap in metric.required_capabilities)
        assert set(metric.filter_kinds) <= set(registry.filter_kinds)
        for component_id in metric.component_ids:
            component = registry.components[component_id]
            assert component.metric_mode == "required"
            assert metric.game in component.games
    for component in registry.components.values():
        assert set(component.filter_kinds) <= set(registry.filter_kinds)
        assert set(component.games) <= set(registry.games)


def test_game_specific_entries_are_scoped_to_their_game() -> None:
    registry = default_registry()
    assert registry.components["draft.selection-board"].games == ("lol",)
    assert registry.filter_kinds["map"].games == ("valorant",)
    assert registry.filter_kinds["patch"].games == ("lol",)
