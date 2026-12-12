"""Fail-closed loader for an owner-attested, metadata-only activation export.

The application never reads the GRID CSVs itself. It accepts two external artifacts produced by
`tools.grid_validation`: the normalized export and the owner attestation. The loader verifies the
attestation policy/statement and source digests, recomputes the adapter's dataset-version binding,
and derives excluded-game coverage before the application can enter `grid_metadata` mode.
"""

from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any, Literal

from matchbraid.analytics.grid_metadata import GridMetadataRecordError, load_grid_metadata_records
from matchbraid.analytics.lol_draft import DraftDataset

METADATA_GATE_VERSION = "metadata-usage-gate-v2"
METADATA_POLICY_VERSION = "lol-metadata-usage-v1"
ATTESTATION_FORMAT = "matchbraid-metadata-policy-attestation-v1"
ATTESTATION_STATEMENT = (
    "I reviewed the restricted metadata validation report and approve the active/inactive "
    "participation and five-player roster-completeness policy for this exact source snapshot."
)
METADATA_DATASET_ID = "grid-lol-champion-usage"
MAX_ACTIVATION_EXPORT_BYTES = 64 * 1024 * 1024
MAX_ATTESTATION_BYTES = 64 * 1024
_REQUIRED_DIGEST_FILES = frozenset({"series.csv", "teams.csv", "characters.csv", "games.csv", "rosters.csv"})
_HEX_DIGEST = re.compile(r"^[a-f0-9]{64}$")


class MetadataActivationError(ValueError):
    """The activation artifacts are unavailable or do not form a reviewed metadata dataset."""

    def __init__(self, code: str) -> None:
        super().__init__(code)
        self.code = code


@dataclass(frozen=True)
class MetadataActivation:
    dataset: DraftDataset
    attestation_digest: str
    metadata_digests: dict[str, str]
    coverage_status: Literal["complete", "partial"]
    scoped_game_count: int
    eligible_game_count: int
    excluded_game_count: int
    excluded_game_reasons: dict[str, int]


def _inside(path: Path, parent: Path) -> bool:
    return path == parent or path.is_relative_to(parent)


def resolve_external_artifact(
    value: str | Path,
    *,
    project_root: Path,
    data_root: Path | None,
    max_bytes: int,
) -> Path:
    candidate = Path(value).expanduser()
    if not candidate.is_absolute():
        candidate = project_root / candidate
    if candidate.is_symlink():
        raise MetadataActivationError("artifact_unavailable")
    resolved = candidate.resolve(strict=False)
    if any(part.lower() in {".junie", ".air"} for part in resolved.parts):
        raise MetadataActivationError("artifact_location_forbidden")
    if _inside(resolved, project_root.resolve()) or (data_root is not None and _inside(resolved, data_root.resolve())):
        raise MetadataActivationError("artifact_location_forbidden")
    if resolved.is_symlink() or not resolved.is_file():
        raise MetadataActivationError("artifact_unavailable")
    if resolved.stat().st_size > max_bytes:
        raise MetadataActivationError("artifact_too_large")
    return resolved


def _attestation_digest(attestation: dict[str, Any]) -> str:
    content = {
        "format": attestation["format"],
        "policy_version": attestation["policy_version"],
        "metadata_digests": attestation["metadata_digests"],
        "reviewed_by": attestation["reviewed_by"],
        "reviewed_at": attestation["reviewed_at"],
        "statement": attestation["statement"],
    }
    return (
        "sha256:"
        + hashlib.sha256(json.dumps(content, sort_keys=True, separators=(",", ":")).encode("utf-8")).hexdigest()
    )


def _expected_dataset_version(metadata_digests: dict[str, str], attestation_digest: str) -> str:
    digest = hashlib.sha256(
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
    return f"grid-metadata-usage-{digest}"


def _validate_attestation(payload: Any) -> dict[str, Any]:
    expected = {
        "format",
        "policy_version",
        "metadata_digests",
        "reviewed_by",
        "reviewed_at",
        "statement",
    }
    if not isinstance(payload, dict) or set(payload) != expected:
        raise MetadataActivationError("attestation_invalid")
    if payload["format"] != ATTESTATION_FORMAT or payload["policy_version"] != METADATA_POLICY_VERSION:
        raise MetadataActivationError("attestation_invalid")
    digests = payload["metadata_digests"]
    if not isinstance(digests, dict) or set(digests) != _REQUIRED_DIGEST_FILES:
        raise MetadataActivationError("attestation_invalid")
    if any(not isinstance(value, str) or not _HEX_DIGEST.fullmatch(value) for value in digests.values()):
        raise MetadataActivationError("attestation_invalid")
    reviewed_by = payload["reviewed_by"]
    reviewed_at = payload["reviewed_at"]
    if not isinstance(reviewed_by, str) or not reviewed_by.strip() or len(reviewed_by) > 200:
        raise MetadataActivationError("attestation_invalid")
    if not isinstance(reviewed_at, str) or not reviewed_at.strip():
        raise MetadataActivationError("attestation_invalid")
    try:
        datetime.fromisoformat(reviewed_at.replace("Z", "+00:00"))
    except ValueError as error:
        raise MetadataActivationError("attestation_invalid") from error
    if payload["statement"] != ATTESTATION_STATEMENT:
        raise MetadataActivationError("attestation_invalid")
    return {
        "format": ATTESTATION_FORMAT,
        "policy_version": METADATA_POLICY_VERSION,
        "metadata_digests": {str(key): str(value) for key, value in digests.items()},
        "reviewed_by": reviewed_by,
        "reviewed_at": reviewed_at,
        "statement": ATTESTATION_STATEMENT,
    }


def load_metadata_activation(
    export_path: str | Path,
    attestation_path: str | Path,
    *,
    project_root: Path,
    data_root: Path | None = None,
) -> MetadataActivation:
    export_file = resolve_external_artifact(
        export_path,
        project_root=project_root,
        data_root=data_root,
        max_bytes=MAX_ACTIVATION_EXPORT_BYTES,
    )
    attestation_file = resolve_external_artifact(
        attestation_path,
        project_root=project_root,
        data_root=data_root,
        max_bytes=MAX_ATTESTATION_BYTES,
    )
    try:
        records = json.loads(export_file.read_text(encoding="utf-8"))
        raw_attestation = json.loads(attestation_file.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError) as error:
        raise MetadataActivationError("activation_invalid") from error
    attestation = _validate_attestation(raw_attestation)
    attestation_digest = _attestation_digest(attestation)

    if not isinstance(records, dict):
        raise MetadataActivationError("activation_invalid")
    if records.get("dataset_id") != METADATA_DATASET_ID:
        raise MetadataActivationError("activation_dataset_invalid")
    expected_version = _expected_dataset_version(attestation["metadata_digests"], attestation_digest)
    if records.get("dataset_version") != expected_version:
        raise MetadataActivationError("activation_dataset_binding_invalid")
    try:
        dataset = load_grid_metadata_records(records)
    except GridMetadataRecordError as error:
        raise MetadataActivationError("activation_dataset_invalid") from error
    if dataset.dataset_id != METADATA_DATASET_ID or dataset.dataset_version != expected_version:
        raise MetadataActivationError("activation_dataset_binding_invalid")

    reason_counts: dict[str, int] = {}
    excluded = 0
    for game in dataset.games:
        reasons = game.usage_exclusion_reasons
        if reasons:
            excluded += 1
            for reason in set(reasons):
                reason_counts[reason] = reason_counts.get(reason, 0) + 1
    scoped = len(dataset.games)
    eligible = scoped - excluded
    if eligible < 1:
        raise MetadataActivationError("activation_no_eligible_games")
    coverage: Literal["complete", "partial"] = "partial" if excluded else "complete"

    return MetadataActivation(
        dataset=dataset,
        attestation_digest=attestation_digest,
        metadata_digests=dict(attestation["metadata_digests"]),
        coverage_status=coverage,
        scoped_game_count=scoped,
        eligible_game_count=eligible,
        excluded_game_count=excluded,
        excluded_game_reasons=dict(sorted(reason_counts.items())),
    )
