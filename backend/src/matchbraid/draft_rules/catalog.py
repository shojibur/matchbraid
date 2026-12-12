"""Independently authored synthetic champion catalog for coach-authored planning."""

from __future__ import annotations

from dataclasses import dataclass

CATALOG_VERSION = "synthetic-fearless-champions-v1"

_NAMES = (
    "Aster",
    "Bastion",
    "Cinder",
    "Duskwake",
    "Ember",
    "Fathom",
    "Gale",
    "Harbor",
    "Iris",
    "Jolt",
    "Kestrel",
    "Lumen",
    "Mistral",
    "Nimbus",
    "Onyx",
    "Pike",
    "Quarry",
    "Rook",
    "Sable",
    "Talon",
    "Umber",
    "Vesper",
    "Warden",
    "Yarrow",
    "Zenith",
    "Alder",
    "Brine",
    "Cairn",
    "Drift",
    "Elder",
    "Flint",
    "Grove",
    "Haven",
    "Ivory",
    "Juniper",
    "Kindle",
    "Lark",
    "Meadow",
    "North",
    "Orchid",
    "Aegis",
    "Briar",
    "Cobalt",
    "Dawn",
    "Fable",
    "Glade",
    "Harrow",
    "Ivy",
    "Jade",
    "Kite",
    "Lagoon",
    "Morrow",
    "Nectar",
    "Opal",
    "Prairie",
    "Quill",
    "Ridge",
    "Solace",
    "Thorn",
    "Unity",
    "Vale",
    "Willow",
    "Xenon",
    "Yonder",
    "Zephyr",
    "Arc",
    "Brook",
    "Cliff",
    "Dune",
    "Everest",
    "Frost",
    "Hearth",
    "Isle",
    "Jet",
    "Kelp",
    "Lyric",
    "Moss",
    "Nova",
    "Summit",
    "Torrent",
)


@dataclass(frozen=True)
class CatalogChampion:
    champion_id: str
    name: str


CHAMPIONS: tuple[CatalogChampion, ...] = tuple(
    CatalogChampion(champion_id=f"synthetic-fearless-{index:02d}", name=f"{name} (synthetic)")
    for index, name in enumerate(_NAMES, start=1)
)
CHAMPION_IDS = frozenset(champion.champion_id for champion in CHAMPIONS)


def catalog_payload() -> dict[str, object]:
    return {
        "catalog_version": CATALOG_VERSION,
        "synthetic": True,
        "champions": [{"champion_id": champion.champion_id, "name": champion.name} for champion in CHAMPIONS],
    }
