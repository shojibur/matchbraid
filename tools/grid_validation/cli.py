"""Command-line entry point for bounded, owner-run GRID validation."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
from dataclasses import replace
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from . import __version__
from .feed import FeedValidation, validate_feed
from .metadata import MetadataInventory, SeriesCandidate, load_inventory, select_candidates
from .metadata_adapter import build_normalized_usage
from .metadata_gate import (
    ATTESTATION_FORMAT,
    ATTESTATION_STATEMENT,
    DEFAULT_METADATA_POLICY,
    MetadataAttestationError,
    MetadataIssue,
    MetadataPolicyAttestation,
    _attestation_digest,
    apply_attestation,
    load_and_validate_metadata,
    load_attestation,
    print_safe_metadata_summary,
    safe_metadata_summary,
)
from .paths import (
    DEFAULT_DATA_DIR,
    UtilityError,
    checked_source_file,
    check_storage,
    repository_revision,
    resolve_data_paths,
    sha256_file,
    validate_report_location,
)
from .report import print_safe_summary, safe_summary, write_restricted_report


MIB = 1024 * 1024
GIB = 1024 * MIB


def _positive(value: str) -> int:
    try:
        parsed = int(value)
    except ValueError as exc:
        raise argparse.ArgumentTypeError("must be a positive integer") from exc
    if parsed <= 0:
        raise argparse.ArgumentTypeError("must be a positive integer")
    return parsed


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="python -m tools.grid_validation",
        description="Bounded local GRID discovery; raw records are never printed.",
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    for command in ("inventory", "validate", "metadata-validate", "metadata-attest"):
        sub = subparsers.add_parser(command)
        sub.add_argument("--data-dir", help=f"External GRID repository (default: STL_DATA_DIR or {DEFAULT_DATA_DIR}).")
        sub.add_argument("--report-dir", help="New private output directory outside MatchBraid and the GRID checkout.")
        sub.add_argument(
            "--report-mode",
            choices=("restricted", "safe-summary-only"),
            default="restricted",
            help="Write a detailed external report, or emit only the source-safe diagnostic summary.",
        )
        sub.add_argument("--confirm-data-authorization", action="store_true", help="Confirm current license review and authorization for this local purpose.")
        sub.add_argument("--min-free-bytes", type=_positive, default=20 * GIB)
        sub.add_argument("--max-source-bytes", type=_positive, default=2 * GIB)
        sub.add_argument("--max-metadata-file-bytes", type=_positive, default=64 * MIB)
        sub.add_argument("--max-output-bytes", type=_positive, default=10 * MIB)

    inventory = subparsers.choices["inventory"]
    inventory.add_argument("--max-candidates", type=_positive, default=5000)

    validate = subparsers.choices["validate"]
    validate.add_argument("--max-series", type=_positive, default=3)
    validate.add_argument("--max-files", type=_positive, default=5)
    validate.add_argument("--series-id", action="append", default=[], help="Select a metadata-listed series explicitly; may be repeated.")
    validate.add_argument("--edge-case", choices=("invalid", "multi-session"))
    validate.add_argument("--team-id", help="Optional metadata-listed team filter; kept only in the restricted report.")
    validate.add_argument("--max-events-per-file", type=_positive, default=500_000)
    validate.add_argument("--max-envelopes-per-file", type=_positive, default=500_000)
    validate.add_argument("--max-line-bytes", type=_positive, default=MIB)
    validate.add_argument("--max-decompressed-bytes-per-file", type=_positive, default=1100 * MIB)
    validate.add_argument("--decompressor", choices=("auto", "python", "zstd-cli"), default="auto")
    validate.add_argument("--expected-picks-per-game", type=_positive)
    validate.add_argument("--expected-bans-per-game", type=_positive)
    validate.add_argument("--draft-rules-reference", help="Owner-reviewed authoritative source for any expected action counts.")

    metadata_validate = subparsers.choices["metadata-validate"]
    metadata_validate.add_argument(
        "--policy-attestation",
        help="External owner attestation JSON matching this policy and the five metadata digests.",
    )

    metadata_attest = subparsers.choices["metadata-attest"]
    metadata_attest.add_argument(
        "--report",
        required=True,
        help="External restricted report previously reviewed by the owner.",
    )
    metadata_attest.add_argument(
        "--output",
        required=True,
        help="New external path for the owner attestation JSON.",
    )
    metadata_attest.add_argument(
        "--reviewer",
        required=True,
        help="Local owner/reviewer name recorded in the attestation (never printed by validation).",
    )
    metadata_attest.add_argument(
        "--confirm-review",
        action="store_true",
        help="Confirm the restricted report and every exclusion were reviewed locally.",
    )

    metadata_export = subparsers.add_parser("metadata-export")
    metadata_export.add_argument(
        "--data-dir", help=f"External GRID repository (default: STL_DATA_DIR or {DEFAULT_DATA_DIR})."
    )
    metadata_export.add_argument("--confirm-data-authorization", action="store_true")
    metadata_export.add_argument("--min-free-bytes", type=_positive, default=20 * GIB)
    metadata_export.add_argument("--max-metadata-file-bytes", type=_positive, default=64 * MIB)
    metadata_export.add_argument("--max-output-bytes", type=_positive, default=64 * MIB)
    metadata_export.add_argument(
        "--policy-attestation",
        required=True,
        help="External owner attestation created after reviewing the restricted report.",
    )
    metadata_export.add_argument(
        "--output",
        required=True,
        help="New external path for the runtime metadata activation export.",
    )
    return parser


def _candidate_report(candidate: SeriesCandidate) -> dict[str, Any]:
    return {
        "series_id": candidate.series_id,
        "feed_file": candidate.filename,
        "metadata_status": candidate.source_status,
        "metadata_issues": sorted(set(candidate.reasons)),
        "games": [
            {
                "game_id": game.game_id,
                "session_id": game.session_id,
                "session_valid": game.session_valid,
                "finished": game.finished,
                "team_ids": sorted(game.team_ids),
                "team_sides": dict(sorted(game.team_sides.items())),
                "patch": game.patch,
            }
            for game in sorted(candidate.games, key=lambda item: item.game_id)
        ],
    }


def _inventory_report(inventory: MetadataInventory, *, max_candidates: int) -> dict[str, Any]:
    candidates = sorted(inventory.candidates.values(), key=lambda item: item.series_id)
    if len(candidates) > max_candidates:
        raise UtilityError("candidate_limit_reached", "Metadata inventory exceeds the configured candidate limit.", 3)
    issues = [{"category": category, "severity": "error"} for category in inventory.issues]
    return {
        "report_format": "matchbraid-restricted-grid-validation-v1",
        "utility_version": __version__,
        "mode": "metadata_inventory",
        "created_at_utc": datetime.now(timezone.utc).isoformat(),
        "status": "completed_with_issues" if issues else "completed",
        "schema_compatibility": "partial" if issues else "compatible",
        "reconciliation_status": "not_applicable",
        "storage_status": "within_limits",
        "processing_status": "completed",
        "metadata_files": inventory.metadata_digests,
        "metadata_row_counts": inventory.row_counts,
        "metadata_issues": issues,
        "series_candidates": [_candidate_report(candidate) for candidate in candidates],
        "character_reference_count": len(inventory.character_names),
    }


def _validate_report(
    inventory: MetadataInventory,
    selected: list[SeriesCandidate],
    feed_results: list[FeedValidation],
    *,
    data_root: Path,
    source_files: list[dict[str, Any]],
    source_bytes: int,
    free_bytes: int,
    metadata_issues: list[dict[str, str]],
    validation_parameters: dict[str, Any],
) -> dict[str, Any]:
    all_issues = metadata_issues + [issue for result in feed_results for issue in result.issues]
    all_issues.extend(
        {"category": category, "severity": severity}
        for result in feed_results
        for category, severity in result.issue_severities.items()
    )
    categories = {issue.get("category") for issue in all_issues}
    failed = any(issue.get("severity") == "error" for issue in all_issues)
    unresolved = any("unresolved" in str(category) or "unverified" in str(category) for category in categories)
    statuses = {result.reconciliation_status for result in feed_results}
    reconciliation = "passed" if statuses == {"passed"} and not unresolved and not failed else "unresolved"
    error_categories = {
        str(issue.get("category"))
        for issue in all_issues
        if issue.get("severity") == "error" and issue.get("category")
    }
    schema_issues = [
        category
        for category in error_categories
        if "schema" in category or "required_field" in category or "type_invariant" in category
    ]
    schema_status = "incompatible" if schema_issues else "compatible"
    limit_categories = {
        "event_limit_reached",
        "envelope_limit_reached",
        "line_limit_reached",
        "decompressed_byte_limit_reached",
        "output_size_limit_reached",
        "source_byte_limit",
    }
    if any(result.status == "limit_or_read_failure" for result in feed_results) or categories.intersection(limit_categories):
        processing_status = "limit_reached"
    elif any(result.status == "blocked" for result in feed_results):
        processing_status = "blocked"
    else:
        processing_status = "completed"
    storage_status = "limit_reached" if "output_size_limit_reached" in categories else "within_limits"
    return {
        "report_format": "matchbraid-restricted-grid-validation-v1",
        "utility_version": __version__,
        "mode": "pick_ban_validation",
        "calculation_version": "observed-draft-events-v1",
        "created_at_utc": datetime.now(timezone.utc).isoformat(),
        "status": "completed_with_issues" if all_issues else "completed",
        "schema_compatibility": schema_status,
        "reconciliation_status": reconciliation,
        "storage_status": storage_status,
        "processing_status": processing_status,
        "source_repository_revision": repository_revision(data_root),
        "metadata_files": inventory.metadata_digests,
        "metadata_row_counts": inventory.row_counts,
        "validation_parameters": validation_parameters,
        "metadata_issues": metadata_issues,
        "selected_series": [_candidate_report(candidate) for candidate in selected],
        "source_files": source_files,
        "source_bytes_read": source_bytes,
        "free_bytes_at_start": free_bytes,
        "feeds": [
            {
                "series_id": result.series_id,
                "feed_file": result.feed_name,
                "status": result.status,
                "issues": result.issues,
                "envelope_count": result.envelope_total,
                "unique_event_count": result.event_total,
                "feed_session_count": result.session_total,
                "partial_state_event_count": result.partial_state_total,
                "full_state_event_count": result.full_state_event_total,
                "full_state_payload_count": result.full_state_payload_total,
                "session_boundary_full_state_without_payload_count": (
                    result.session_boundary_full_state_without_payload_total
                ),
                "full_state_draft_actions_present": result.full_state_draft_actions_seen,
                "last_full_state_draft_actions_present": result.last_full_state_draft_actions_present,
                "draft_rules_reference": result.draft_rules_reference,
                "session_identity_status": result.session_identity_status,
                "session_reconciliation": result.session_reconciliation,
                "sequence_forward_gap_count": result.sequence_forward_gap_total,
                "sequence_regression_count": result.sequence_regression_total,
                "sequence_duplicate_count": result.sequence_duplicate_total,
                "draft_action_state_checks": result.draft_action_state_checks,
                "reconciliation_status": result.reconciliation_status,
                "issue_category_counts": [
                    {
                        "category": category,
                        "severity": result.issue_severities[category],
                        "count": count,
                    }
                    for category, count in sorted(result.issue_category_counts.items())
                ],
                "issue_details_truncated": result.issue_details_truncated,
                "observed_pick_ban_counts": result.counts,
                "evidence_references": result.evidence,
            }
            for result in feed_results
        ],
    }


def _require_authorization(args: argparse.Namespace) -> None:
    if not args.confirm_data_authorization:
        raise UtilityError(
            "authorization_confirmation_required",
            "Confirm that the current GRID license and authorization have been reviewed before local access.",
        )


def _validate_output_dir(args: argparse.Namespace, data_root: Path) -> Path | None:
    if args.report_mode == "safe-summary-only":
        return None
    return validate_report_location(args.report_dir, data_root)


def _run_inventory(args: argparse.Namespace) -> tuple[dict[str, Any], int, Path | None]:
    _require_authorization(args)
    paths = resolve_data_paths(args.data_dir)
    report_dir = _validate_output_dir(args, paths.root)
    check_storage(paths.root, args.min_free_bytes)
    inventory = load_inventory(paths, max_metadata_bytes=args.max_metadata_file_bytes)
    report = _inventory_report(inventory, max_candidates=args.max_candidates)
    return report, (1 if inventory.issues else 0), report_dir


def _run_validation(args: argparse.Namespace) -> tuple[dict[str, Any], int, Path | None]:
    _require_authorization(args)
    if not 1 <= args.max_series <= 5 or not 1 <= args.max_files <= 5:
        raise UtilityError("invalid_file_limit", "Series and file limits must be between one and five.")
    if args.expected_picks_per_game is not None and args.expected_bans_per_game is None:
        raise UtilityError("draft_count_configuration_incomplete", "Provide both expected draft counts or neither.")
    if args.expected_bans_per_game is not None and args.expected_picks_per_game is None:
        raise UtilityError("draft_count_configuration_incomplete", "Provide both expected draft counts or neither.")
    if (args.expected_picks_per_game is not None or args.expected_bans_per_game is not None) and not args.draft_rules_reference:
        raise UtilityError("draft_rules_reference_required", "Expected draft counts require a reviewed authoritative rules reference.")

    paths = resolve_data_paths(args.data_dir)
    report_dir = _validate_output_dir(args, paths.root)
    free_bytes = check_storage(paths.root, args.min_free_bytes)
    inventory = load_inventory(paths, max_metadata_bytes=args.max_metadata_file_bytes)
    selected = select_candidates(
        inventory,
        max_series=args.max_series,
        explicit_ids=args.series_id or None,
        edge_case=args.edge_case,
        team_id=args.team_id,
    )
    if len(selected) > args.max_files:
        raise UtilityError("file_limit_reached", "The selected sample exceeds the configured source-file limit.", 3)

    source_total = 0
    source_files: list[dict[str, Any]] = []
    feed_results: list[FeedValidation] = []
    metadata_issues = [{"category": category, "severity": "error"} for category in inventory.issues]
    for candidate in selected:
        check_storage(paths.root, args.min_free_bytes)
        if not candidate.filename:
            result = FeedValidation(candidate.series_id, "unresolved", "blocked")
            result.issues.append({"category": "feed_filename_unresolved", "severity": "error"})
            feed_results.append(result)
            continue
        feed_path = checked_source_file(paths.root, paths.lol_dir / candidate.filename)
        remaining = args.max_source_bytes - source_total
        if remaining <= 0:
            raise UtilityError("source_byte_limit", "The total compressed-source byte budget has been exhausted.", 3)
        digest, byte_count = sha256_file(feed_path, remaining)
        source_total += byte_count
        source_files.append({"series_id": candidate.series_id, "file": candidate.filename, "sha256": digest, "bytes": byte_count})
        result = validate_feed(
            feed_path,
            candidate,
            inventory.character_names,
            file_digest=digest,
            max_line_bytes=args.max_line_bytes,
            max_decompressed_bytes=args.max_decompressed_bytes_per_file,
            max_events=args.max_events_per_file,
            max_envelopes=args.max_envelopes_per_file,
            max_report_bytes=args.max_output_bytes // max(2, 2 * len(selected)),
            expected_picks_per_game=args.expected_picks_per_game,
            expected_bans_per_game=args.expected_bans_per_game,
            draft_rules_reference=args.draft_rules_reference,
            team_filter=args.team_id,
            decompressor=args.decompressor,
        )
        feed_results.append(result)

    report = _validate_report(
        inventory,
        selected,
        feed_results,
        data_root=paths.root,
        source_files=source_files,
        source_bytes=source_total,
        free_bytes=free_bytes,
        metadata_issues=metadata_issues,
        validation_parameters={
            "team_filter": args.team_id,
            "expected_picks_per_game": args.expected_picks_per_game,
            "expected_bans_per_game": args.expected_bans_per_game,
            "draft_rules_reference": args.draft_rules_reference,
            "max_files": args.max_files,
            "max_source_bytes": args.max_source_bytes,
            "max_events_per_file": args.max_events_per_file,
            "max_envelopes_per_file": args.max_envelopes_per_file,
            "max_line_bytes": args.max_line_bytes,
            "max_decompressed_bytes_per_file": args.max_decompressed_bytes_per_file,
            "max_output_bytes": args.max_output_bytes,
            "min_free_bytes": args.min_free_bytes,
            "decompressor": args.decompressor,
        },
    )
    has_issues = bool(metadata_issues) or any(result.issue_category_counts for result in feed_results)
    return report, (1 if has_issues else 0), report_dir


def _run_metadata_validation(args: argparse.Namespace) -> tuple[Any, dict[str, Any], int, Path | None]:
    _require_authorization(args)
    paths = resolve_data_paths(args.data_dir)
    report_dir = _validate_output_dir(args, paths.root)
    check_storage(paths.root, args.min_free_bytes)
    policy = replace(DEFAULT_METADATA_POLICY)
    result = load_and_validate_metadata(
        paths,
        max_metadata_bytes=args.max_metadata_file_bytes,
        policy=policy,
    )
    if args.policy_attestation:
        try:
            attestation = load_attestation(
                Path(args.policy_attestation),
                project_root=Path(__file__).resolve().parents[2],
                data_root=paths.root,
                policy=policy,
                metadata_digests=result.metadata_digests,
            )
        except MetadataAttestationError:
            result.issues.append(
                MetadataIssue(
                    category="metadata_policy_attestation_invalid",
                    severity="error",
                    reference=None,
                    scope="dataset",
                )
            )
            result.status = "failed"
        else:
            apply_attestation(result, policy=policy, attestation=attestation)
    report = result.to_report()
    report.update(
        {
            "utility_version": __version__,
            "mode": "metadata_usage_validation",
            "created_at_utc": datetime.now(timezone.utc).isoformat(),
            "policy_version": policy.policy_version,
            "policy_reviewed": result.policy_reviewed,
            "attestation_verified": result.attestation_verified,
            "storage_status": "within_limits",
            "processing_status": "completed",
        }
    )
    return result, report, (0 if result.status == "passed" else 1), report_dir


def _external_file(path_value: str, *, data_root: Path, must_exist: bool) -> Path:
    candidate = Path(path_value).expanduser()
    if candidate.is_symlink():
        raise UtilityError("report_location_invalid", "Provide a regular external file.")
    resolved = candidate.resolve()
    project_root = Path(__file__).resolve().parents[2]
    if any(part.lower() in {".junie", ".air"} for part in resolved.parts):
        raise UtilityError("report_location_forbidden", "Use a path outside AI context directories.")
    for root in (project_root.resolve(), data_root.resolve()):
        if resolved == root or resolved.is_relative_to(root):
            raise UtilityError("report_location_forbidden", "Use a path outside the project and data roots.")
    if must_exist:
        if not resolved.is_file() or resolved.is_symlink():
            raise UtilityError("report_location_invalid", "Provide a regular external file.")
    elif resolved.exists():
        raise UtilityError("report_location_forbidden", "The output path must not already exist.")
    return resolved


def _assert_report_matches_current_source(
    report: dict[str, Any], paths: Any, *, max_metadata_bytes: int
) -> tuple[Any, Any]:
    policy = replace(DEFAULT_METADATA_POLICY)
    result = load_and_validate_metadata(paths, max_metadata_bytes=max_metadata_bytes, policy=policy)
    if result.status == "failed" or not result.eligible_games:
        raise UtilityError(
            "attestation_source_failed",
            "Resolve dataset-level failures and retain at least one eligible game before attesting.",
        )
    if report.get("metadata_digests") != result.metadata_digests:
        raise UtilityError(
            "attestation_source_stale",
            "The reviewed report does not match the current metadata source digests.",
        )
    current = result.to_report()
    for field in (
        "format",
        "gate_version",
        "policy_version",
        "schema_status",
        "coverage_status",
        "row_counts",
        "scoped_games",
        "eligible_game_ids",
        "usage_records",
    ):
        if report.get(field) != current.get(field):
            raise UtilityError(
                "attestation_source_mismatch",
                "The reviewed report's exclusions or eligible games do not match the current source.",
            )
    return result, policy


def _run_metadata_attestation(args: argparse.Namespace) -> tuple[dict[str, Any], int]:
    _require_authorization(args)
    if not args.confirm_review:
        raise UtilityError(
            "attestation_review_required",
            "Confirm the restricted report was reviewed locally before attesting.",
        )
    paths = resolve_data_paths(args.data_dir)
    report_path = _external_file(args.report, data_root=paths.root, must_exist=True)
    if report_path.stat().st_size > 16 * 1024 * 1024:
        raise UtilityError("report_location_invalid", "The restricted report is too large.")
    try:
        report = json.loads(report_path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise UtilityError("report_location_invalid", "The restricted report is unreadable.") from exc
    if not isinstance(report, dict) or report.get("format") != "matchbraid-metadata-restricted-v1":
        raise UtilityError("report_location_invalid", "Provide a metadata restricted report.")
    if report.get("status") == "failed":
        raise UtilityError("attestation_source_failed", "Resolve dataset-level failures before attesting.")
    _, policy = _assert_report_matches_current_source(
        report, paths, max_metadata_bytes=args.max_metadata_file_bytes
    )
    digests = report["metadata_digests"]
    output = _external_file(args.output, data_root=paths.root, must_exist=False)
    if not output.parent.is_dir():
        raise UtilityError("report_location_invalid", "The output parent directory does not exist.")
    attestation = MetadataPolicyAttestation(
        format=ATTESTATION_FORMAT,
        policy_version=policy.policy_version,
        metadata_digests={str(key): str(value) for key, value in digests.items()},
        reviewed_by=args.reviewer,
        reviewed_at=datetime.now(timezone.utc).isoformat(),
        statement=ATTESTATION_STATEMENT,
    )
    payload = {
        "format": attestation.format,
        "policy_version": attestation.policy_version,
        "metadata_digests": attestation.metadata_digests,
        "reviewed_by": attestation.reviewed_by,
        "reviewed_at": attestation.reviewed_at,
        "statement": attestation.statement,
    }
    descriptor = os.open(output, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    try:
        os.write(descriptor, (json.dumps(payload, indent=2, sort_keys=True) + "\n").encode("utf-8"))
    finally:
        os.close(descriptor)
    return {
        "status": "created",
        "attestation_digest": _attestation_digest(attestation),
    }, 0


def _run_metadata_export(args: argparse.Namespace) -> tuple[dict[str, Any], int]:
    _require_authorization(args)
    paths = resolve_data_paths(args.data_dir)
    check_storage(paths.root, args.min_free_bytes)
    output = _external_file(args.output, data_root=paths.root, must_exist=False)
    if not output.parent.is_dir():
        raise UtilityError("report_location_invalid", "The output parent directory does not exist.")
    policy = replace(DEFAULT_METADATA_POLICY)
    result = load_and_validate_metadata(
        paths,
        max_metadata_bytes=args.max_metadata_file_bytes,
        policy=policy,
    )
    if result.status == "failed":
        raise UtilityError(
            "metadata_export_not_ready",
            "The current metadata source has dataset-level failures; no export was created.",
        )
    try:
        attestation = load_attestation(
            Path(args.policy_attestation),
            project_root=Path(__file__).resolve().parents[2],
            data_root=paths.root,
            policy=policy,
            metadata_digests=result.metadata_digests,
        )
    except MetadataAttestationError as exc:
        raise UtilityError(
            "metadata_export_not_ready",
            "The owner attestation is missing, stale, or does not match the current source.",
        ) from exc
    apply_attestation(result, policy=policy, attestation=attestation)
    if result.status != "passed" or not result.attestation_verified:
        raise UtilityError(
            "metadata_export_not_ready",
            "The metadata gate is not passed with a verified owner attestation.",
        )
    normalized = build_normalized_usage(result)
    if normalized.status != "ready" or normalized.records is None:
        raise UtilityError(
            "metadata_export_not_ready",
            "The normalized metadata adapter did not produce an authorized dataset.",
        )

    # The runtime binds these normalized records to the separate attestation by recomputing
    # the adapter dataset version from the attested source digests. The envelope additionally
    # carries a deterministic content digest and the exact eligibility/exclusion ledger so a
    # modified export cannot be activated silently.
    records = normalized.records
    records_digest = "sha256:" + hashlib.sha256(
        json.dumps(records, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    ).hexdigest()
    eligible_ids = sorted(game.game_id for game in result.eligible_games)
    eligible_set = set(eligible_ids)
    excluded_games: list[dict[str, str]] = []
    for game in result.scoped_games:
        reasons = result.game_exclusions.get(game.game_id, ())
        if game.game_id in eligible_set:
            if reasons:
                raise UtilityError(
                    "metadata_export_not_ready",
                    "The metadata gate produced an inconsistent eligibility ledger.",
                )
            continue
        if not reasons:
            raise UtilityError(
                "metadata_export_not_ready",
                "An excluded game has no categorized exclusion reason; no export was created.",
            )
        excluded_games.append({"game_id": game.game_id, "reason": reasons[0]})
    excluded_games.sort(key=lambda item: item["game_id"])
    if len(eligible_ids) + len(excluded_games) != len(result.scoped_games):
        raise UtilityError(
            "metadata_export_not_ready",
            "The metadata gate produced an inconsistent eligibility ledger.",
        )
    scoped = len(result.scoped_games)
    eligible = len(eligible_ids)
    excluded = len(excluded_games)
    coverage = "partial" if excluded else "complete"
    reason_counts: dict[str, int] = {}
    for item in excluded_games:
        reason_counts[item["reason"]] = reason_counts.get(item["reason"], 0) + 1
    payload = {
        "format": "matchbraid-metadata-activation-export-v2",
        "records_digest": records_digest,
        "eligible_game_ids": eligible_ids,
        "excluded_games": excluded_games,
        "records": records,
    }
    encoded = (json.dumps(payload, indent=2, sort_keys=True, ensure_ascii=False) + "\n").encode("utf-8")
    if len(encoded) > args.max_output_bytes:
        raise UtilityError("output_size_limit_reached", "The activation export exceeds the output limit.")
    descriptor = os.open(output, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    try:
        os.write(descriptor, encoded)
    finally:
        os.close(descriptor)
    return {
        "status": "created",
        "attestation_digest": result.attestation_digest,
        "records_digest": records_digest,
        "coverage_status": coverage,
        "scoped_game_count": scoped,
        "eligible_game_count": eligible,
        "excluded_game_count": excluded,
        "excluded_game_reasons": dict(sorted(reason_counts.items())),
    }, 0


def _blocked_report(category: str) -> dict[str, Any]:
    storage_status = "reserve_not_met" if category == "storage_reserve_not_met" else (
        "limit_reached" if category == "output_size_limit_reached" else "unverified"
    )
    limit_categories = {
        "candidate_limit_reached",
        "event_limit_reached",
        "envelope_limit_reached",
        "file_limit_reached",
        "line_limit_reached",
        "decompressed_byte_limit_reached",
        "output_size_limit_reached",
        "source_byte_limit",
    }
    return {
        "status": "blocked",
        "schema_compatibility": "unverified",
        "reconciliation_status": "unresolved",
        "storage_status": storage_status,
        "processing_status": "limit_reached" if category in limit_categories else "blocked",
        "issues": [{"category": category, "severity": "error"}],
        "feeds": [],
    }


def main(argv: list[str] | None = None) -> int:
    parser = _parser()
    args = parser.parse_args(argv)
    try:
        metadata_result = None
        if args.command == "metadata-attest":
            attestation_summary, exit_code = _run_metadata_attestation(args)
            print(json.dumps(attestation_summary, sort_keys=True, separators=(",", ":")))
            return exit_code
        if args.command == "metadata-export":
            export_summary, exit_code = _run_metadata_export(args)
            print(json.dumps(export_summary, sort_keys=True, separators=(",", ":")))
            return exit_code
        if args.command == "inventory":
            report, exit_code, report_dir = _run_inventory(args)
        elif args.command == "metadata-validate":
            metadata_result, report, exit_code, report_dir = _run_metadata_validation(args)
        else:
            report, exit_code, report_dir = _run_validation(args)
        restricted_written = False
        if args.report_mode == "restricted":
            if report_dir is None:
                raise UtilityError("report_location_required", "Provide a new external restricted-report directory.")
            write_restricted_report(report_dir, report, max_output_bytes=args.max_output_bytes)
            restricted_written = True
        if metadata_result is not None:
            print_safe_metadata_summary(
                safe_metadata_summary(metadata_result, restricted_report_written=restricted_written)
            )
        else:
            print_safe_summary(safe_summary(report, restricted_report_written=restricted_written))
        return exit_code
    except UtilityError as exc:
        report = _blocked_report(exc.category)
        print_safe_summary(safe_summary(report, restricted_report_written=False))
        return exc.exit_code
    except Exception:
        print_safe_summary(safe_summary(_blocked_report("unexpected_utility_failure"), restricted_report_written=False))
        return 2


if __name__ == "__main__":
    sys.exit(main())