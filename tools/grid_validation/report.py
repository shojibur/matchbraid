"""Restricted local report writing and source-safe diagnostics."""

from __future__ import annotations

import json
import os
import re
from pathlib import Path
from typing import Any

from .paths import UtilityError


_SAFE_TOKEN = re.compile(r"^[a-z0-9_:-]{1,80}$")
_ALLOWED_CATEGORIES = frozenset(
    """
    authorization_confirmation_required attestation_review_required attestation_source_failed attestation_source_mismatch attestation_source_stale candidate_limit_reached character_reference_incomplete
    data_directory_unavailable data_path_inside_project decompression_failed decompressor_unavailable
    draft_actions_element_schema_unresolved draft_character_reference_unresolved draft_completeness_unverified
    draft_count_configuration_incomplete draft_event_state_reconciliation_unresolved draft_expected_count_mismatch
    draft_game_not_eligible draft_reversal_unresolved draft_rules_reference_required draft_team_attribution_unresolved
    draft_without_game_context draft_game_context_unresolved draft_game_reference_unresolved draft_game_context_conflict
    duplicate_character_reference duplicate_draft_action duplicate_envelope_conflicting
    duplicate_envelope_identical duplicate_event_conflicting duplicate_event_identical duplicate_series_index_row
    edge_case_exceeds_limit edge_case_unavailable envelope_correlation_identity_invalid envelope_events_invalid
    envelope_identity_invalid envelope_json_invalid envelope_limit_reached envelope_not_object
    envelope_required_field_missing envelope_series_mismatch envelope_timestamp_invalid event_actor_or_target_identity_invalid
    event_actor_or_target_invalid event_identity_invalid event_not_object event_required_field_missing
    event_limit_reached event_type_invariant_failed event_type_or_action_invalid events_outside_session feed_close_failed
    feed_filename_unresolved feed_read_failed feed_to_metadata_session_identity_unverified file_limit_reached
    game_end_window_mismatch game_metadata_missing game_series_join_unresolved game_start_reference_unresolved
    incomplete_feed_session incomplete_game_window invalid_decompressor invalid_edge_case invalid_file_limit
    invalid_limit invalid_series_identity invalid_series_limit invalid_series_selection invalid_session_metadata
    metadata_encoding_unresolved metadata_export_not_ready metadata_parse_failed metadata_read_failed metadata_schema_unresolved
    metadata_session_count_unresolved metadata_session_not_eligible game_title_unresolved character_title_unresolved
    missing_or_duplicate_game_identity
    missing_session_metadata multiple_feed_sessions multiple_metadata_sessions nested_game_window no_series_selected
    non_draft_event_semantics_not_assessed non_draft_reversal_not_reduced output_size_limit_reached
    partial_state_delta_invalid partial_state_not_reduced plain_jsonl_not_allowed report_directory_exists
    report_location_required report_location_invalid report_location_forbidden report_parent_unavailable report_path_in_ai_context report_path_inside_project
    report_path_overlaps_data restarted_game_rolled_back rollback_game_reference_unresolved safe_summary_boundary_violation
    unexpected_utility_failure
    sequence_duplicate sequence_gap_or_regression sequence_not_starting_at_one sequence_number_invalid
    sequence_regression
    series_not_in_metadata session_boundary_count_unresolved session_boundary_duplicate session_boundary_order_unresolved
    session_end_without_start session_full_state_missing session_restarted_without_end session_start_missing
    session_validity_unresolved source_byte_limit source_file_unavailable source_path_escape source_read_failed
    source_symlink_rejected storage_reserve_not_met storage_unavailable team_filter_no_draft_events
    team_filter_not_in_metadata team_identity_unresolved unsupported_feed_format
    event_schema_unresolved full_state_flag_invalid full_state_payload_missing series_state_payload_invalid
    """.split()
)
_SUMMARY_KEYS = frozenset(
    {
        "format",
        "utility_status",
        "schema_compatibility",
        "validation_status",
        "validation_checks",
        "validation_check_categories",
        "missing_field_categories",
        "unsupported_semantic_categories",
        "reconciliation_status",
        "storage_status",
        "processing_status",
        "outstanding_issue_categories",
        "restricted_report_written",
    }
)


def _boundary_violation_summary() -> dict[str, Any]:
    category = "safe_summary_boundary_violation"
    return {
        "format": "matchbraid-safe-diagnostic-v1",
        "utility_status": "blocked",
        "schema_compatibility": "unverified",
        "validation_status": "failed",
        "validation_checks": [{"check": f"diagnostic:{category}", "status": "failed"}],
        "validation_check_categories": [category],
        "missing_field_categories": [],
        "unsupported_semantic_categories": [],
        "reconciliation_status": "unresolved",
        "storage_status": "unverified",
        "processing_status": "blocked",
        "outstanding_issue_categories": [category],
        "restricted_report_written": False,
    }


def _is_safe_summary(summary: dict[str, Any]) -> bool:
    if set(summary) != _SUMMARY_KEYS or summary.get("format") != "matchbraid-safe-diagnostic-v1":
        return False
    allowed_values = {
        "utility_status": {"completed", "completed_with_issues", "blocked"},
        "schema_compatibility": {"compatible", "partial", "incompatible", "unverified"},
        "validation_status": {"passed", "failed", "needs_review"},
        "reconciliation_status": {"passed", "unresolved", "not_applicable"},
        "storage_status": {"within_limits", "limit_reached", "reserve_not_met", "unverified"},
        "processing_status": {"completed", "blocked", "limit_reached", "unverified"},
    }
    for key, values in allowed_values.items():
        value = summary.get(key)
        if not isinstance(value, str) or value not in values:
            return False
    if type(summary.get("restricted_report_written")) is not bool:
        return False
    for key in (
        "validation_check_categories",
        "missing_field_categories",
        "unsupported_semantic_categories",
        "outstanding_issue_categories",
    ):
        categories = summary.get(key)
        if not isinstance(categories, list) or any(
            not isinstance(category, str)
            or not _SAFE_TOKEN.fullmatch(category)
            or category not in _ALLOWED_CATEGORIES
            for category in categories
        ):
            return False
    checks = summary.get("validation_checks")
    if not isinstance(checks, list):
        return False
    allowed_checks = {"schema_compatibility", "record_validation", "reconciliation", "storage", "processing"}
    allowed_check_statuses = {"passed", "failed", "needs_review", "unresolved", "unverified"}
    for check in checks:
        if not isinstance(check, dict) or set(check) != {"check", "status"}:
            return False
        name = check.get("check")
        status = check.get("status")
        if not isinstance(name, str) or not _SAFE_TOKEN.fullmatch(name) or not isinstance(status, str) or status not in allowed_check_statuses:
            return False
        if name not in allowed_checks:
            prefix, separator, category = name.partition(":")
            if prefix != "diagnostic" or not separator or category not in _ALLOWED_CATEGORIES:
                return False
    return True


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
    if not _is_safe_summary(summary):
        summary = _boundary_violation_summary()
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