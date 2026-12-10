"""Restricted local report writing and source-safe diagnostics."""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

from .paths import UtilityError


def _issue_categories(report: dict[str, Any]) -> list[str]:
    categories = {
        str(issue.get("category"))
        for issue in report.get("issues", [])
        if isinstance(issue, dict) and issue.get("category")
    }
    for feed in report.get("feeds", []):
        for entry in feed.get("issue_category_counts", []):
            if isinstance(entry, dict) and entry.get("category"):
                categories.add(str(entry["category"]))
        for issue in feed.get("issues", []):
            if isinstance(issue, dict) and issue.get("category"):
                categories.add(str(issue["category"]))
    for issue in report.get("metadata_issues", []):
        if isinstance(issue, dict) and issue.get("category"):
            categories.add(str(issue["category"]))
    return sorted(categories)


def _issue_statuses(report: dict[str, Any]) -> dict[str, str]:
    statuses: dict[str, str] = {}
    for collection in (report.get("issues", []), report.get("metadata_issues", [])):
        for issue in collection:
            if isinstance(issue, dict) and issue.get("category"):
                category = str(issue["category"])
                if issue.get("severity") == "error" or category not in statuses:
                    statuses[category] = "failed" if issue.get("severity") == "error" else "needs_review"
    for feed in report.get("feeds", []):
        for issue in feed.get("issues", []):
            if isinstance(issue, dict) and issue.get("category"):
                category = str(issue["category"])
                if issue.get("severity") == "error" or category not in statuses:
                    statuses[category] = "failed" if issue.get("severity") == "error" else "needs_review"
        for entry in feed.get("issue_category_counts", []):
            if isinstance(entry, dict) and entry.get("category"):
                category = str(entry["category"])
                if entry.get("severity") == "error" or category not in statuses:
                    statuses[category] = "failed" if entry.get("severity") == "error" else "needs_review"
    return statuses


def safe_summary(report: dict[str, Any], *, restricted_report_written: bool) -> dict[str, Any]:
    categories = _issue_categories(report)
    issue_statuses = _issue_statuses(report)
    missing = [category for category in categories if "missing" in category or "incomplete" in category]
    unsupported = [category for category in categories if "unresolved" in category or "unsupported" in category or "not_reduced" in category]
    errors = any(
        issue.get("severity") == "error"
        for feed in report.get("feeds", [])
        for issue in feed.get("issues", [])
        if isinstance(issue, dict)
    ) or any(issue.get("severity") == "error" for issue in report.get("issues", []) if isinstance(issue, dict)) or any(
        issue.get("severity") == "error" for issue in report.get("metadata_issues", []) if isinstance(issue, dict)
    ) or any(
        entry.get("severity") == "error"
        for feed in report.get("feeds", [])
        for entry in feed.get("issue_category_counts", [])
        if isinstance(entry, dict)
    )
    status = report.get("status", "blocked")
    schema_status = report.get("schema_compatibility", "unverified")
    reconciliation_status = report.get("reconciliation_status", "unresolved")
    storage_status = report.get("storage_status", "unverified")
    processing_status = report.get("processing_status", "unverified")
    validation_checks = [
        {"check": "schema_compatibility", "status": "passed" if schema_status == "compatible" else ("failed" if schema_status == "incompatible" else "unverified")},
        {"check": "record_validation", "status": "failed" if errors else ("needs_review" if categories else "passed")},
        {"check": "reconciliation", "status": "passed" if reconciliation_status == "passed" else "unresolved"},
        {"check": "storage", "status": "passed" if storage_status == "within_limits" else ("failed" if storage_status in {"reserve_not_met", "limit_reached"} else "unverified")},
        {"check": "processing", "status": "passed" if processing_status == "completed" else ("failed" if processing_status in {"blocked", "limit_reached"} else "unverified")},
    ]
    validation_checks.extend(
        {"check": f"diagnostic:{category}", "status": issue_statuses.get(category, "needs_review")}
        for category in categories
    )
    return {
        "format": "matchbraid-safe-diagnostic-v1",
        "utility_status": status,
        "schema_compatibility": schema_status,
        "validation_status": "failed" if errors else ("needs_review" if categories else "passed"),
        "validation_checks": validation_checks,
        "validation_check_categories": categories,
        "missing_field_categories": missing,
        "unsupported_semantic_categories": unsupported,
        "reconciliation_status": reconciliation_status,
        "storage_status": storage_status,
        "processing_status": processing_status,
        "outstanding_issue_categories": categories,
        "restricted_report_written": restricted_report_written,
    }


def print_safe_summary(summary: dict[str, Any]) -> None:
    print(json.dumps(summary, sort_keys=True, separators=(",", ":")))


def write_restricted_report(report_dir: Path, report: dict[str, Any], *, max_output_bytes: int) -> None:
    try:
        payload = json.dumps(report, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")
    except (TypeError, ValueError) as exc:
        raise UtilityError("restricted_report_serialization_failed", "The restricted report could not be serialized.") from exc
    if len(payload) > max_output_bytes:
        raise UtilityError("output_size_limit_reached", "The restricted report exceeds the configured output-size limit.", 3)
    try:
        report_dir.mkdir(mode=0o700, parents=False, exist_ok=False)
        os.chmod(report_dir, 0o700)
        report_path = report_dir / "restricted-report.json"
        descriptor = os.open(report_path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(descriptor, "wb") as destination:
            destination.write(payload)
            destination.flush()
            os.fsync(destination.fileno())
    except FileExistsError as exc:
        raise UtilityError("report_directory_exists", "Choose a new report directory; existing output will not be overwritten.") from exc
    except OSError as exc:
        raise UtilityError("restricted_report_write_failed", "The restricted report could not be written securely.") from exc