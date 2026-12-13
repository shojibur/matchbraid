"""Shared typed registries: games, components, metrics, capabilities, filters, and interactions.

Registration is separate from availability. An entry being registered means its contract is
known; whether it can run is stated per data mode. Synthetic implementations cover the observed
pick/ban metric, metadata-observed champion usage, and the Fearless planning components. Real GRID
data stays unverified (or unsupported where DATA_SPEC.md establishes that).
"""

from __future__ import annotations

from dataclasses import dataclass, field, replace
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

REGISTRY_VERSION = "m4a-m3c.0"

GameId = Literal["lol", "valorant"]
DataMode = Literal["synthetic", "grid_metadata"]
EvidenceClassification = Literal[
    "directly_observed_event",
    "verified_derived_calculation",
    "historical_association",
    "deterministic_rule_validation",
    "coach_authored_observation",
    "ai_generated_interpretation",
    "hypothetical_scenario",
    "insufficient_evidence",
]
SyntheticAvailability = Literal["available", "unavailable", "unsupported"]
RealDataAvailability = Literal["unverified", "unsupported"]
SourceSupport = Literal["DOCUMENTED", "RECONSTRUCTION_REQUIRED", "RULE_BASED", "UNVERIFIED", "UNSUPPORTED"]


class Availability(BaseModel):
    """Per-mode availability. `grid` is never `available` while event-backed GRID mode is gated."""

    model_config = ConfigDict(frozen=True)

    synthetic: SyntheticAvailability
    grid: RealDataAvailability
    reason: str
    metadata: SyntheticAvailability = "unavailable"


_NOT_IMPLEMENTED = "not_implemented"
_UNAVAILABLE = Availability(synthetic="unavailable", grid="unverified", reason=_NOT_IMPLEMENTED)
_SYNTHETIC_ONLY = Availability(
    synthetic="available", grid="unverified", reason="implemented_for_synthetic_data_real_data_gate_not_passed"
)
# Capabilities with a tested synthetic implementation (lol.draft.observed-counts.v1).
_SYNTHETIC_CAPABILITIES = frozenset(
    {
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
        "CAP-RULE-001",
        "CAP-RULE-002",
        "CAP-RULE-003",
        "CAP-RULE-004",
        "CAP-RULE-005",
        "CAP-RULE-007",
    }
)

# The only capabilities a validated metadata-only dataset may activate. These are roster/metadata
# facts, not event-derived picks, bans, sequencing, or outcomes.
_METADATA_CAPABILITIES = frozenset({"CAP-LOL-001", "CAP-LOL-010", "CAP-LOL-022"})
_METADATA_COMPONENTS = frozenset({"chart.distribution", "table.data"})
METADATA_METRICS = frozenset({"lol.metadata.observed-champion-usage.v1", "lol.side.performance.v1"})

DatasetState = Literal["not_configured", "not_authorized", "processing", "partial", "ready", "error"]


class Game(BaseModel):
    model_config = ConfigDict(frozen=True)

    game_id: GameId
    name: str
    priority: Literal["primary", "secondary"]


class Capability(BaseModel):
    model_config = ConfigDict(frozen=True)

    capability_id: str
    game: GameId
    name: str
    source_support: SourceSupport
    availability: Availability


class Metric(BaseModel):
    model_config = ConfigDict(frozen=True)

    metric_id: str
    version: int
    game: GameId
    name: str
    description: str
    required_capabilities: tuple[str, ...]
    filter_kinds: tuple[str, ...]
    component_ids: tuple[str, ...]
    availability: Availability


class FilterKind(BaseModel):
    model_config = ConfigDict(frozen=True)

    kind: str
    games: tuple[GameId, ...]
    allowed_defaults: tuple[str, ...] | None = Field(
        default=None, description="Closed set of default values; null means an opaque identifier or null."
    )


class Interaction(BaseModel):
    model_config = ConfigDict(frozen=True)

    event: str
    action: str
    description: str


class DatasetDescriptor(BaseModel):
    """Active-mode dataset per game. `partial`: only some registered capabilities are implemented."""

    model_config = ConfigDict(frozen=True)

    status: DatasetState
    reason: str
    dataset_id: str | None
    dataset_version: str | None


# Component parameter contracts. Strict models reject unknown keys and wrong types.
_PARAMS = ConfigDict(extra="forbid", strict=True, frozen=True)


def _unique(values: list[str]) -> list[str]:
    if len(set(values)) != len(values):
        raise ValueError("values must be unique")
    return values


class DistributionChartParameters(BaseModel):
    model_config = _PARAMS

    measure: Literal["count"]
    split_by: list[Literal["pick", "ban", "observed_game"]] = Field(min_length=1, max_length=2)
    sort: Literal["count_desc", "count_asc", "label_asc"] | None = None

    _split_unique = field_validator("split_by")(_unique)


class ComparisonChartParameters(BaseModel):
    model_config = _PARAMS

    group_by: list[Literal["map", "side"]] = Field(min_length=1, max_length=2)
    measure: Literal["eligible_outcome_count"]

    _group_unique = field_validator("group_by")(_unique)


class DataTableParameters(BaseModel):
    model_config = _PARAMS

    sort: Literal["count_desc", "count_asc", "label_asc"] | None = None
    show_sample_status: bool = False


class DraftSelectionBoardParameters(BaseModel):
    model_config = _PARAMS

    best_of: Literal[1, 3, 5]
    rules_profile_id: str | None = Field(default=None, pattern=r"^[a-z0-9][a-z0-9.-]{0,79}$")
    champion_catalog_version: str | None = Field(default=None, pattern=r"^[a-z0-9][a-z0-9.-]{0,79}$")
    pool_source: Literal["coach_authored"]


class DraftValidationSummaryParameters(BaseModel):
    model_config = _PARAMS

    show_rule_sources: bool = True


class SpatialEventMapParameters(BaseModel):
    model_config = _PARAMS

    show_density: bool = False
    marker_size: int = Field(default=6, ge=2, le=16)
    density_bins: int = Field(default=10, ge=4, le=20)
    region_id: str | None = Field(default=None, max_length=64)


@dataclass(frozen=True)
class Component:
    component_id: str
    version: int
    name: str
    games: tuple[GameId, ...]
    metric_mode: Literal["required", "none"]
    filter_kinds: tuple[str, ...]  # filters accepted when the component has no metric
    evidence_classifications: tuple[EvidenceClassification, ...]
    availability: Availability
    parameters_model: type[BaseModel]


@dataclass(frozen=True)
class Registry:
    version: str
    games: dict[str, Game]
    capabilities: dict[str, Capability]
    metrics: dict[str, Metric]
    components: dict[str, Component]
    filter_kinds: dict[str, FilterKind]
    interactions: dict[tuple[str, str], Interaction] = field(default_factory=dict)
    datasets: dict[str, DatasetDescriptor] = field(default_factory=dict)
    metadata_datasets: dict[str, DatasetDescriptor] = field(default_factory=dict)

    def dataset(self, game: str, data_mode: DataMode = "synthetic") -> DatasetDescriptor:
        if data_mode == "grid_metadata":
            return self.metadata_datasets.get(game, _NO_METADATA_DATASET)
        return self.datasets.get(game, _NO_DATASET)


_NO_DATASET = DatasetDescriptor(
    status="not_configured", reason="no_synthetic_dataset_implemented", dataset_id=None, dataset_version=None
)
_NO_METADATA_DATASET = DatasetDescriptor(
    status="not_configured", reason="metadata_activation_not_configured", dataset_id=None, dataset_version=None
)
# Must equal the loaded synthetic dataset (checked at application startup and in tests).
SYNTHETIC_LOL_DATASET = DatasetDescriptor(
    status="partial",
    reason="synthetic_fixture_loaded_scouting_metrics_and_draft_rules",
    dataset_id="synthetic-lol-draft",
    dataset_version="synthetic-lol-draft-v1",
)
SYNTHETIC_VALORANT_DATASET = DatasetDescriptor(
    status="partial",
    reason="synthetic_fixture_loaded_tactical_spatial_operator_metrics",
    dataset_id="synthetic-valorant-tactical",
    dataset_version="synthetic-valorant-tactical-v1",
)


# Names and source-support statuses mirror docs/DATA_SPEC.md. They are not runtime support claims.
_CAPABILITY_ROWS: tuple[tuple[str, GameId, str, SourceSupport], ...] = (
    ("CAP-LOL-001", "lol", "Team/opponent identity", "DOCUMENTED"),
    ("CAP-LOL-002", "lol", "Series/game outcomes", "RECONSTRUCTION_REQUIRED"),
    ("CAP-LOL-003", "lol", "Champion picks", "RECONSTRUCTION_REQUIRED"),
    ("CAP-LOL-004", "lol", "Champion bans", "RECONSTRUCTION_REQUIRED"),
    ("CAP-LOL-005", "lol", "Pick/ban order", "RECONSTRUCTION_REQUIRED"),
    ("CAP-LOL-006", "lol", "Champion selection frequency", "RECONSTRUCTION_REQUIRED"),
    ("CAP-LOL-007", "lol", "Observed player champion pool", "RECONSTRUCTION_REQUIRED"),
    ("CAP-LOL-008", "lol", "Role attribution", "UNVERIFIED"),
    ("CAP-LOL-009", "lol", "Champion-pool overlap", "RECONSTRUCTION_REQUIRED"),
    ("CAP-LOL-010", "lol", "Side-specific tendencies", "DOCUMENTED"),
    ("CAP-LOL-011", "lol", "Historical win rate", "RECONSTRUCTION_REQUIRED"),
    ("CAP-LOL-012", "lol", "Patch-specific tendencies", "DOCUMENTED"),
    ("CAP-LOL-013", "lol", "Observed composition patterns", "RECONSTRUCTION_REQUIRED"),
    ("CAP-LOL-014", "lol", "Dragon control / first dragon", "RECONSTRUCTION_REQUIRED"),
    ("CAP-LOL-015", "lol", "Turret events", "RECONSTRUCTION_REQUIRED"),
    ("CAP-LOL-016", "lol", "Rift Herald events", "RECONSTRUCTION_REQUIRED"),
    ("CAP-LOL-017", "lol", "Baron events", "RECONSTRUCTION_REQUIRED"),
    ("CAP-LOL-018", "lol", "Objective timing", "RECONSTRUCTION_REQUIRED"),
    ("CAP-LOL-019", "lol", "Game duration", "RECONSTRUCTION_REQUIRED"),
    ("CAP-LOL-020", "lol", "Gold-difference progression", "UNVERIFIED"),
    ("CAP-LOL-021", "lol", "Historical event timeline", "RECONSTRUCTION_REQUIRED"),
    ("CAP-LOL-022", "lol", "Metadata-observed champion usage", "DOCUMENTED"),
    ("CAP-RULE-001", "lol", "Configurable series", "RULE_BASED"),
    ("CAP-RULE-002", "lol", "Champion catalog", "UNVERIFIED"),
    ("CAP-RULE-003", "lol", "Standard pick/ban legality", "RULE_BASED"),
    ("CAP-RULE-004", "lol", "Fearless restrictions", "RULE_BASED"),
    ("CAP-RULE-005", "lol", "Role/player pool depletion", "RULE_BASED"),
    ("CAP-RULE-006", "lol", "Branch/compare/stress test", "RULE_BASED"),
    ("CAP-RULE-007", "lol", "Save and explain validation", "RULE_BASED"),
    ("CAP-VAL-001", "valorant", "Team/player identity", "DOCUMENTED"),
    ("CAP-VAL-002", "valorant", "Map/game result", "RECONSTRUCTION_REQUIRED"),
    ("CAP-VAL-003", "valorant", "Round outcomes/timelines", "RECONSTRUCTION_REQUIRED"),
    ("CAP-VAL-004", "valorant", "Attack/defense context", "DOCUMENTED"),
    ("CAP-VAL-005", "valorant", "Agent compositions", "RECONSTRUCTION_REQUIRED"),
    ("CAP-VAL-006", "valorant", "Elimination / first elimination", "RECONSTRUCTION_REQUIRED"),
    ("CAP-VAL-007", "valorant", "Ability casts and recorded cast locations", "DOCUMENTED"),
    ("CAP-VAL-008", "valorant", "Spatial regions/density", "RECONSTRUCTION_REQUIRED"),
    ("CAP-VAL-009", "valorant", "Operator-related events", "UNVERIFIED"),
    ("CAP-VAL-010", "valorant", "Weapon context", "UNVERIFIED"),
    ("CAP-VAL-011", "valorant", "Economy", "UNVERIFIED"),
    ("CAP-VAL-012", "valorant", "Equipment", "UNVERIFIED"),
    ("CAP-VAL-013", "valorant", "Round event timeline", "RECONSTRUCTION_REQUIRED"),
    ("CAP-VAL-014", "valorant", "Final landing/effect location", "UNSUPPORTED"),
    ("CAP-VAL-015", "valorant", "Continuous movement/exact sightlines", "UNVERIFIED"),
)


def _capability(capability_id: str, game: GameId, name: str, support: SourceSupport) -> Capability:
    if support == "UNSUPPORTED":
        availability = Availability(
            synthetic="unsupported", grid="unsupported", reason="unsupported_by_source", metadata="unsupported"
        )
    elif capability_id in _SYNTHETIC_CAPABILITIES:
        availability = _SYNTHETIC_ONLY
    else:
        availability = _UNAVAILABLE
    return Capability(
        capability_id=capability_id, game=game, name=name, source_support=support, availability=availability
    )


_HISTORICAL_EVIDENCE: tuple[EvidenceClassification, ...] = (
    "directly_observed_event",
    "verified_derived_calculation",
    "historical_association",
    "insufficient_evidence",
)
_RULE_EVIDENCE: tuple[EvidenceClassification, ...] = (
    "deterministic_rule_validation",
    "coach_authored_observation",
    "hypothetical_scenario",
    "insufficient_evidence",
)


def default_registry() -> Registry:
    games = {
        "lol": Game(game_id="lol", name="League of Legends", priority="primary"),
        "valorant": Game(game_id="valorant", name="VALORANT", priority="secondary"),
    }
    capabilities = {row[0]: _capability(*row) for row in _CAPABILITY_ROWS}
    components = {
        item.component_id: item
        for item in (
            Component(
                component_id="chart.distribution",
                version=1,
                name="Distribution chart",
                games=("lol", "valorant"),
                metric_mode="required",
                filter_kinds=(),
                evidence_classifications=_HISTORICAL_EVIDENCE,
                availability=_SYNTHETIC_ONLY,
                parameters_model=DistributionChartParameters,
            ),
            Component(
                component_id="chart.comparison",
                version=1,
                name="Comparison chart",
                games=("lol", "valorant"),
                metric_mode="required",
                filter_kinds=(),
                evidence_classifications=_HISTORICAL_EVIDENCE,
                availability=_SYNTHETIC_ONLY,
                parameters_model=ComparisonChartParameters,
            ),
            Component(
                component_id="table.data",
                version=1,
                name="Data table",
                games=("lol", "valorant"),
                metric_mode="required",
                filter_kinds=(),
                evidence_classifications=_HISTORICAL_EVIDENCE,
                availability=_SYNTHETIC_ONLY,
                parameters_model=DataTableParameters,
            ),
            Component(
                component_id="spatial.event-map",
                version=1,
                name="Spatial event map",
                games=("valorant",),
                metric_mode="required",
                filter_kinds=(),
                evidence_classifications=_HISTORICAL_EVIDENCE,
                availability=_SYNTHETIC_ONLY,
                parameters_model=SpatialEventMapParameters,
            ),
            Component(
                component_id="draft.selection-board",
                version=1,
                name="Draft selection board",
                games=("lol",),
                metric_mode="none",
                filter_kinds=("series_format",),
                evidence_classifications=_RULE_EVIDENCE,
                availability=_SYNTHETIC_ONLY,
                parameters_model=DraftSelectionBoardParameters,
            ),
            Component(
                component_id="draft.validation-summary",
                version=1,
                name="Draft validation summary",
                games=("lol",),
                metric_mode="none",
                filter_kinds=("series_format",),
                evidence_classifications=_RULE_EVIDENCE,
                availability=_SYNTHETIC_ONLY,
                parameters_model=DraftValidationSummaryParameters,
            ),
        )
    }
    metrics = {
        item.metric_id: item
        for item in (
            Metric(
                metric_id="lol.draft.observed-counts.v1",
                version=1,
                game="lol",
                name="Observed champion pick and ban counts",
                description="Explicit counts of observed picks and bans in eligible games; no rates or proficiency.",
                required_capabilities=("CAP-LOL-003", "CAP-LOL-004", "CAP-LOL-006"),
                filter_kinds=("team", "patch"),
                component_ids=("chart.distribution", "table.data"),
                availability=_SYNTHETIC_ONLY,
            ),
            Metric(
                metric_id="lol.metadata.observed-champion-usage.v1",
                version=1,
                game="lol",
                name="Metadata-observed champion usage",
                description=(
                    "Distinct eligible completed games with a validated active roster assignment for each "
                    "team and champion; not draft picks, bans, proficiency, or win probability."
                ),
                required_capabilities=("CAP-LOL-001", "CAP-LOL-022"),
                filter_kinds=("team", "patch"),
                component_ids=("chart.distribution", "table.data"),
                availability=_SYNTHETIC_ONLY,
            ),
            Metric(
                metric_id="lol.player.champion-pool.v1",
                version=1,
                game="lol",
                name="Player champion pool",
                description=(
                    "Observed champion assignments per player, with usage frequency and champion diversity. "
                    "No role or proficiency inference."
                ),
                required_capabilities=("CAP-LOL-001", "CAP-LOL-007"),
                filter_kinds=("team", "patch", "player", "comparison_player"),
                component_ids=("chart.distribution", "table.data"),
                availability=_SYNTHETIC_ONLY,
            ),
            Metric(
                metric_id="lol.team.compositions.v1",
                version=1,
                game="lol",
                name="Observed team compositions",
                description=(
                    "Frequent five-champion compositions and champion-pair co-occurrence with historical "
                    "outcomes; observed association, not causal synergy."
                ),
                required_capabilities=("CAP-LOL-001", "CAP-LOL-002", "CAP-LOL-013"),
                filter_kinds=("team", "opponent", "patch"),
                component_ids=("chart.distribution", "table.data"),
                availability=_SYNTHETIC_ONLY,
            ),
            Metric(
                metric_id="lol.opponent.performance.v1",
                version=1,
                game="lol",
                name="Opponent performance",
                description=(
                    "Historical wins, losses, explicit win-rate denominators, opponent/patch splits, recent "
                    "games, and chronological trends."
                ),
                required_capabilities=("CAP-LOL-001", "CAP-LOL-002", "CAP-LOL-011"),
                filter_kinds=("team", "opponent", "patch"),
                component_ids=("chart.distribution", "table.data"),
                availability=_SYNTHETIC_ONLY,
            ),
            Metric(
                metric_id="lol.side.performance.v1",
                version=1,
                game="lol",
                name="Side performance",
                description=(
                    "Blue-side and red-side game counts, wins, losses, and win rates, with unresolved side "
                    "assignments reported explicitly."
                ),
                required_capabilities=("CAP-LOL-001", "CAP-LOL-010", "CAP-LOL-022"),
                filter_kinds=("team", "opponent", "patch"),
                component_ids=("chart.distribution", "table.data"),
                availability=_SYNTHETIC_ONLY,
            ),
            Metric(
                metric_id="lol.patch.intelligence.v1",
                version=1,
                game="lol",
                name="Patch intelligence",
                description=(
                    "Champion usage, team-pool, composition, and historical-performance changes between two patches."
                ),
                required_capabilities=(
                    "CAP-LOL-001",
                    "CAP-LOL-007",
                    "CAP-LOL-009",
                    "CAP-LOL-011",
                    "CAP-LOL-012",
                    "CAP-LOL-013",
                ),
                filter_kinds=("team", "patch", "comparison_patch"),
                component_ids=("table.data",),
                availability=_SYNTHETIC_ONLY,
            ),
            Metric(
                metric_id="lol.champion-pool.overlap.v1",
                version=1,
                game="lol",
                name="Champion pool overlap",
                description=(
                    "Shared and exclusive observed champions between two teams or players, with deterministic "
                    "overlap calculations."
                ),
                required_capabilities=("CAP-LOL-001", "CAP-LOL-009"),
                filter_kinds=("team", "comparison_team", "player", "comparison_player", "patch"),
                component_ids=("table.data",),
                availability=_SYNTHETIC_ONLY,
            ),
            Metric(
                metric_id="val.map.outcome-counts.v1",
                version=1,
                game="valorant",
                name="Map performance",
                description=(
                    "Eligible completed map games, wins, losses, and win rates by map, team, and starting side."
                ),
                required_capabilities=("CAP-VAL-001", "CAP-VAL-002", "CAP-VAL-003", "CAP-VAL-004"),
                filter_kinds=("team", "opponent", "map", "side"),
                component_ids=("chart.comparison", "table.data"),
                availability=_SYNTHETIC_ONLY,
            ),
            Metric(
                metric_id="val.agent.composition.v1",
                version=1,
                game="valorant",
                name="Agent usage and compositions",
                description=(
                    "Observed agent assignments, usage frequency, and five-agent compositions in eligible maps."
                ),
                required_capabilities=("CAP-VAL-001", "CAP-VAL-005"),
                filter_kinds=("team", "opponent", "map", "player", "agent"),
                component_ids=("chart.distribution", "table.data"),
                availability=_SYNTHETIC_ONLY,
            ),
            Metric(
                metric_id="val.round.side-performance.v1",
                version=1,
                game="valorant",
                name="Attack/defense round performance",
                description="Round counts, wins, losses, and win rates by recorded round side.",
                required_capabilities=("CAP-VAL-001", "CAP-VAL-003", "CAP-VAL-004"),
                filter_kinds=("team", "opponent", "map", "side", "round_phase"),
                component_ids=("chart.distribution", "table.data"),
                availability=_SYNTHETIC_ONLY,
            ),
            Metric(
                metric_id="val.opponent.performance.v1",
                version=1,
                game="valorant",
                name="Opponent performance by map",
                description="Eligible map games, wins, losses, and win rates against each opponent by map.",
                required_capabilities=("CAP-VAL-001", "CAP-VAL-002"),
                filter_kinds=("team", "opponent", "map"),
                component_ids=("table.data",),
                availability=_SYNTHETIC_ONLY,
            ),
            Metric(
                metric_id="val.round.outcomes.v1",
                version=1,
                game="valorant",
                name="Round outcomes and trends",
                description=(
                    "Chronological synthetic round outcomes, recorded side, phase, economy context, and "
                    "cumulative team trends."
                ),
                required_capabilities=("CAP-VAL-001", "CAP-VAL-003", "CAP-VAL-004", "CAP-VAL-011", "CAP-VAL-013"),
                filter_kinds=("team", "opponent", "map", "side", "round_phase"),
                component_ids=("table.data",),
                availability=_SYNTHETIC_ONLY,
            ),
            Metric(
                metric_id="val.first-elimination.v1",
                version=1,
                game="valorant",
                name="First-elimination patterns",
                description=(
                    "First recorded eliminations per round by player, agent, and side, with explicit "
                    "rounds-with-elimination denominators."
                ),
                required_capabilities=("CAP-VAL-001", "CAP-VAL-003", "CAP-VAL-006"),
                filter_kinds=("team", "opponent", "map", "player", "agent", "side", "round_phase"),
                component_ids=("table.data",),
                availability=_SYNTHETIC_ONLY,
            ),
            Metric(
                metric_id="val.economy.v1",
                version=1,
                game="valorant",
                name="Economy context",
                description=(
                    "Synthetic round credit averages and round outcomes by side and round phase; no purchase inference."
                ),
                required_capabilities=("CAP-VAL-001", "CAP-VAL-003", "CAP-VAL-004", "CAP-VAL-011"),
                filter_kinds=("team", "opponent", "map", "side", "round_phase"),
                component_ids=("table.data",),
                availability=_SYNTHETIC_ONLY,
            ),
            Metric(
                metric_id="val.ability-casts.v1",
                version=1,
                game="valorant",
                name="Ability cast locations",
                description=("Validated in-grid ability-cast location snapshots with density and comparison views."),
                required_capabilities=("CAP-VAL-001", "CAP-VAL-004", "CAP-VAL-007", "CAP-VAL-008"),
                filter_kinds=(
                    "map",
                    "team",
                    "player",
                    "agent",
                    "ability",
                    "side",
                    "round",
                    "comparison_team",
                    "comparison_player",
                    "comparison_agent",
                    "comparison_ability",
                ),
                component_ids=("spatial.event-map", "table.data"),
                availability=_SYNTHETIC_ONLY,
            ),
            Metric(
                metric_id="val.operator-events.v1",
                version=1,
                game="valorant",
                name="Operator-related events",
                description=(
                    "Explicitly classified synthetic operator-related events by map, side, player, agent, and phase."
                ),
                required_capabilities=("CAP-VAL-001", "CAP-VAL-003", "CAP-VAL-009"),
                filter_kinds=("map", "team", "player", "agent", "side", "round_phase"),
                component_ids=("spatial.event-map", "table.data"),
                availability=_SYNTHETIC_ONLY,
            ),
        )
    }
    filter_kinds = {
        item.kind: item
        for item in (
            FilterKind(kind="team", games=("lol", "valorant")),
            FilterKind(kind="patch", games=("lol",)),
            FilterKind(kind="opponent", games=("lol", "valorant")),
            FilterKind(kind="comparison_team", games=("lol", "valorant")),
            FilterKind(kind="player", games=("lol", "valorant")),
            FilterKind(kind="comparison_player", games=("lol", "valorant")),
            FilterKind(kind="comparison_patch", games=("lol",)),
            FilterKind(kind="map", games=("valorant",)),
            FilterKind(kind="agent", games=("valorant",)),
            FilterKind(kind="comparison_agent", games=("valorant",)),
            FilterKind(kind="ability", games=("valorant",)),
            FilterKind(kind="comparison_ability", games=("valorant",)),
            FilterKind(kind="side", games=("valorant",)),
            FilterKind(kind="round", games=("valorant",)),
            FilterKind(kind="round_phase", games=("valorant",)),
            FilterKind(kind="series_format", games=("lol",), allowed_defaults=("best_of_1", "best_of_3", "best_of_5")),
        )
    }
    interactions = {
        ("filter.changed", "requery"): Interaction(
            event="filter.changed",
            action="requery",
            description="Re-run the targeted components' registered queries with the new filter value.",
        )
    }
    return Registry(
        version=REGISTRY_VERSION,
        games=games,
        capabilities=capabilities,
        metrics=metrics,
        components=components,
        filter_kinds=filter_kinds,
        interactions=interactions,
        datasets={"lol": SYNTHETIC_LOL_DATASET, "valorant": SYNTHETIC_VALORANT_DATASET},
    )


def activate_metadata_dataset(
    registry: Registry,
    *,
    game: GameId,
    dataset_id: str,
    dataset_version: str,
    coverage_status: Literal["complete", "partial"],
) -> Registry:
    """Return a registry whose metadata mode points at the validated dataset only."""
    descriptor = DatasetDescriptor(
        status="partial",
        reason=(
            "owner_attested_metadata_partial_game_coverage"
            if coverage_status == "partial"
            else "owner_attested_metadata_complete_game_coverage"
        ),
        dataset_id=dataset_id,
        dataset_version=dataset_version,
    )

    def activated(availability: Availability) -> Availability:
        return availability.model_copy(update={"metadata": "available", "reason": "owner_attested_metadata_active"})

    capabilities = {
        capability_id: (
            capability.model_copy(update={"availability": activated(capability.availability)})
            if capability_id in _METADATA_CAPABILITIES
            else capability
        )
        for capability_id, capability in registry.capabilities.items()
    }
    metrics = {
        metric_id: (
            metric.model_copy(update={"availability": activated(metric.availability)})
            if metric_id in METADATA_METRICS
            else metric
        )
        for metric_id, metric in registry.metrics.items()
    }
    components = {
        component_id: (
            replace(component, availability=activated(component.availability))
            if component_id in _METADATA_COMPONENTS
            else component
        )
        for component_id, component in registry.components.items()
    }
    return replace(
        registry,
        capabilities=capabilities,
        metrics=metrics,
        components=components,
        metadata_datasets={**registry.metadata_datasets, game: descriptor},
    )
