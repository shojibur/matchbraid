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


def test_no_entry_claims_availability_or_real_data_support_in_m1() -> None:
    registry = default_registry()
    availabilities = [
        *(item.availability for item in registry.capabilities.values()),
        *(item.availability for item in registry.metrics.values()),
        *(item.availability for item in registry.components.values()),
    ]
    assert len(availabilities) == 50
    for availability in availabilities:
        assert availability.synthetic != "available"
        assert availability.grid in {"unverified", "unsupported"}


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
