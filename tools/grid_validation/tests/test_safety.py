from __future__ import annotations

import contextlib
import io
import json
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from tools.grid_validation.cli import main
from tools.grid_validation.paths import PROJECT_ROOT, UtilityError, resolve_data_paths, validate_report_location
from tools.grid_validation.report import safe_summary, write_restricted_report
from tools.grid_validation.tests.synthetic import (
    CHAMPION_A,
    CHAMPION_B,
    event,
    write_jsonl,
    write_metadata_fixture,
)


class SafetyTests(unittest.TestCase):
    def test_dataset_inside_checkout_is_rejected_before_access(self) -> None:
        with self.assertRaises(UtilityError) as raised:
            resolve_data_paths(str(PROJECT_ROOT / "stl-hackathon-2026-grid-starter"))
        self.assertEqual("data_path_inside_project", raised.exception.category)

    def test_report_must_be_external_and_not_overlap_data(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            data = Path(temporary) / "data"
            reports = Path(temporary) / "reports"
            data.mkdir()
            with self.assertRaises(UtilityError):
                validate_report_location(str(PROJECT_ROOT / "restricted"), data)
            with self.assertRaises(UtilityError):
                validate_report_location(str(data / "report"), data)
            self.assertEqual(reports.resolve(), validate_report_location(str(reports), data))

    def test_safe_summary_contains_no_source_values(self) -> None:
        private_values = ["secret-series-id", "secret-team-id", "secret-champion-name", "secret-event-id"]
        report = {
            "status": "completed_with_issues",
            "schema_compatibility": "partial",
            "reconciliation_status": "unresolved",
            "storage_status": "within_limits",
            "processing_status": "completed",
            "metadata_issues": [{"category": "metadata_schema_unresolved", "severity": "error"}],
            "selected_series": [{"series_id": private_values[0], "team": private_values[1]}],
            "feeds": [
                {
                    "observed_pick_ban_counts": [{"champion_name": private_values[2]}],
                    "evidence_references": [{"event_id": private_values[3]}],
                    "session_reconciliation": [{"metadata_session_id": private_values[0]}],
                    "draft_action_state_checks": [
                        {"game_id": private_values[0], "element_shape": {"element_keys": [private_values[3]]}}
                    ],
                    "issues": [{"category": "draft_completeness_unverified", "severity": "warning"}],
                }
            ],
        }
        safe = safe_summary(report, restricted_report_written=False)
        summary = json.dumps(safe)
        for value in private_values:
            self.assertNotIn(value, summary)
        self.assertIn("draft_completeness_unverified", summary)
        self.assertIn("metadata_schema_unresolved", summary)
        self.assertEqual("failed", safe["validation_status"])
        self.assertTrue(any(check["check"] == "schema_compatibility" for check in safe["validation_checks"]))

    def test_restricted_report_permissions_and_size_cap(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            report_dir = Path(temporary) / "private-report"
            write_restricted_report(report_dir, {"synthetic": True}, max_output_bytes=1024)
            self.assertEqual(0o700, report_dir.stat().st_mode & 0o777)
            report_file = report_dir / "restricted-report.json"
            self.assertEqual(0o600, report_file.stat().st_mode & 0o777)
            with self.assertRaises(UtilityError):
                write_restricted_report(Path(temporary) / "too-large", {"x": "x" * 100}, max_output_bytes=10)

    def test_cli_safe_failure_never_echoes_nested_data_path(self) -> None:
        output = io.StringIO()
        hidden_path = str(PROJECT_ROOT / "stl-hackathon-2026-grid-starter")
        with contextlib.redirect_stdout(output):
            code = main(
                [
                    "validate",
                    "--data-dir",
                    hidden_path,
                    "--report-mode",
                    "safe-summary-only",
                    "--confirm-data-authorization",
                ]
            )
        self.assertEqual(2, code)
        self.assertNotIn(hidden_path, output.getvalue())
        self.assertIn("data_path_inside_project", output.getvalue())

    def test_cli_processes_only_external_synthetic_dataset_and_writes_two_report_modes(self) -> None:
        zstd = shutil.which("zstd")
        if zstd is None:
            self.skipTest("zstd CLI is unavailable")
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            data = root / "synthetic-grid"
            write_metadata_fixture(data)
            series_id = "synthetic-valid-a"
            game_id = "synthetic-valid-a-game-session-a"
            events = [
                event("synthetic-cli-session-start", "grid", "grid", "started", "feed", "feed"),
                event("synthetic-cli-game-start", "series", series_id, "started", "game", game_id),
                event("synthetic-cli-pick", "team", "synthetic-team-a", "picked", "character", CHAMPION_A),
                event("synthetic-cli-ban", "team", "synthetic-team-b", "banned", "character", CHAMPION_B),
                event("synthetic-cli-game-end", "series", series_id, "ended", "game", game_id),
                event("synthetic-cli-session-end", "grid", "grid", "ended", "feed", "feed"),
            ]
            plain_feed = root / "synthetic-feed.jsonl"
            write_jsonl(plain_feed, events, series_id=series_id)
            compressed_feed = data / "lol" / f"events_{series_id}_grid.jsonl.zst"
            with compressed_feed.open("wb") as destination:
                subprocess.run([zstd, "-q", "-c", "--", str(plain_feed)], check=True, stdout=destination, stderr=subprocess.DEVNULL)

            reports = root / "reports"
            reports.mkdir()
            restricted_dir = reports / "restricted"
            output = io.StringIO()
            with contextlib.redirect_stdout(output):
                code = main(
                    [
                        "validate",
                        "--data-dir",
                        str(data),
                        "--report-dir",
                        str(restricted_dir),
                        "--confirm-data-authorization",
                        "--min-free-bytes",
                        "1",
                        "--max-series",
                        "1",
                        "--max-files",
                        "1",
                        "--series-id",
                        series_id,
                        "--team-id",
                        "synthetic-team-a",
                    ]
                )
            self.assertEqual(1, code)
            diagnostic = output.getvalue()
            self.assertIn("matchbraid-safe-diagnostic-v1", diagnostic)
            self.assertIn("feed_to_metadata_session_identity_unverified", diagnostic)
            for value in (series_id, "synthetic-team-a", "Synthetic Alpha", "synthetic-cli-pick"):
                self.assertNotIn(value, diagnostic)
            restricted = json.loads((restricted_dir / "restricted-report.json").read_text(encoding="utf-8"))
            self.assertEqual(1, sum(row["observed_event_count"] for row in restricted["feeds"][0]["observed_pick_ban_counts"]))
            self.assertEqual({"synthetic-team-a"}, {row["team_id"] for row in restricted["feeds"][0]["observed_pick_ban_counts"]})
            self.assertIn("synthetic-cli-pick", json.dumps(restricted))

            safe_only_dir = reports / "safe-only"
            safe_output = io.StringIO()
            with contextlib.redirect_stdout(safe_output):
                safe_code = main(
                    [
                        "validate",
                        "--data-dir",
                        str(data),
                        "--report-mode",
                        "safe-summary-only",
                        "--confirm-data-authorization",
                        "--min-free-bytes",
                        "1",
                        "--max-series",
                        "1",
                        "--max-files",
                        "1",
                        "--series-id",
                        series_id,
                    ]
                )
            self.assertEqual(1, safe_code)
            self.assertFalse(safe_only_dir.exists())


if __name__ == "__main__":
    unittest.main()