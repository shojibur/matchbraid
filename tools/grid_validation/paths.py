"""Path, authorization, storage, and digest safeguards for local validation."""

from __future__ import annotations

import hashlib
import os
import shutil
from dataclasses import dataclass
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_DATA_DIR = "../stl-hackathon-2026-grid-starter"


class UtilityError(Exception):
    """An actionable error whose message contains no source data."""

    def __init__(self, category: str, message: str, exit_code: int = 2) -> None:
        super().__init__(message)
        self.category = category
        self.exit_code = exit_code


@dataclass(frozen=True)
class DataPaths:
    root: Path
    lol_dir: Path
    metadata_dir: Path


def _is_within(path: Path, parent: Path) -> bool:
    try:
        path.relative_to(parent)
        return True
    except ValueError:
        return False


def resolve_data_paths(value: str | None = None) -> DataPaths:
    configured = value or os.environ.get("STL_DATA_DIR") or DEFAULT_DATA_DIR
    candidate = Path(configured).expanduser()
    if not candidate.is_absolute():
        candidate = PROJECT_ROOT / candidate
    root = candidate.resolve(strict=False)
    project = PROJECT_ROOT.resolve()

    if root == project or _is_within(root, project):
        raise UtilityError(
            "data_path_inside_project",
            "The configured data directory must be outside the MatchBraid project checkout.",
        )
    if not root.is_dir():
        raise UtilityError("data_directory_unavailable", "The configured data directory is unavailable.")
    return DataPaths(root=root, lol_dir=root / "lol", metadata_dir=root / "meta")


def validate_report_location(value: str | None, data_root: Path) -> Path:
    if not value:
        raise UtilityError("report_location_required", "Provide a new external restricted-report directory.")
    candidate = Path(value).expanduser()
    if not candidate.is_absolute():
        candidate = PROJECT_ROOT / candidate
    report_dir = candidate.resolve(strict=False)
    project = PROJECT_ROOT.resolve()
    data = data_root.resolve()
    if report_dir == project or _is_within(report_dir, project):
        raise UtilityError("report_path_inside_project", "Restricted reports must be stored outside MatchBraid.")
    if report_dir == data or _is_within(report_dir, data) or _is_within(data, report_dir):
        raise UtilityError("report_path_overlaps_data", "Restricted reports must not overlap the GRID data directory.")
    if any(part.lower() in {".junie", ".air"} for part in report_dir.parts):
        raise UtilityError("report_path_in_ai_context", "Do not store restricted reports in an AI context directory.")
    if report_dir.exists():
        raise UtilityError("report_directory_exists", "Choose a new report directory; existing output will not be overwritten.")
    if not report_dir.parent.is_dir():
        raise UtilityError("report_parent_unavailable", "The parent directory for restricted output must already exist.")
    return report_dir


def check_storage(data_root: Path, min_free_bytes: int) -> int:
    try:
        free_bytes = shutil.disk_usage(data_root).free
    except OSError as exc:
        raise UtilityError("storage_unavailable", "Could not verify available storage.", 3) from exc
    if free_bytes < min_free_bytes:
        raise UtilityError("storage_reserve_not_met", "Available storage is below the configured safety reserve.", 3)
    return free_bytes


def sha256_file(path: Path, max_bytes: int) -> tuple[str, int]:
    if path.is_symlink() or not path.is_file():
        raise UtilityError("source_file_unavailable", "A required source file is not a regular local file.")
    size = path.stat().st_size
    if size > max_bytes:
        raise UtilityError("source_byte_limit", "A source file exceeds the configured byte limit.", 3)
    digest = hashlib.sha256()
    read_bytes = 0
    try:
        with path.open("rb") as source:
            while True:
                chunk = source.read(1024 * 1024)
                if not chunk:
                    break
                read_bytes += len(chunk)
                if read_bytes > max_bytes:
                    raise UtilityError("source_byte_limit", "A source file exceeds the configured byte limit.", 3)
                digest.update(chunk)
    except OSError as exc:
        raise UtilityError("source_read_failed", "A required source file could not be read.") from exc
    return digest.hexdigest(), read_bytes


def checked_source_file(root: Path, path: Path) -> Path:
    """Reject symlinks and source paths that escape the approved data checkout."""
    if path.is_symlink():
        raise UtilityError("source_symlink_rejected", "Source files must not be symbolic links.")
    resolved_root = root.resolve()
    resolved_path = path.resolve(strict=False)
    if not _is_within(resolved_path, resolved_root) or resolved_path == resolved_root:
        raise UtilityError("source_path_escape", "A source path resolves outside the approved data directory.")
    if not resolved_path.is_file():
        raise UtilityError("source_file_unavailable", "A required source file is not a regular local file.")
    return resolved_path


def repository_revision(data_root: Path) -> str | None:
    """Return the data checkout revision without exposing command output."""
    import subprocess

    try:
        result = subprocess.run(
            ["git", "-C", str(data_root), "rev-parse", "HEAD"],
            check=True,
            capture_output=True,
            text=True,
            timeout=10,
        )
    except (OSError, subprocess.SubprocessError):
        return None
    revision = result.stdout.strip()
    if len(revision) != 40 or any(char not in "0123456789abcdefABCDEF" for char in revision):
        return None
    return revision.lower()