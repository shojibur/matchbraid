from __future__ import annotations

import ast
import contextlib
import io
import json
import re
import unittest
from pathlib import Path

from tools.grid_validation.cli import _validate_report
from tools.grid_validation.feed import FeedValidation
from tools.grid_validation.metadata import MetadataInventory
from tools.grid_validation.report import _ALLOWED_CATEGORIES, print_safe_summary, safe_summary


def report_with_issue(category: str) -> dict[str, object]:
    return {
        "status": "completed_with_issues",
        "schema_compatibility": "compatible",
        "reconciliation_status": "unresolved",
        "storage_status": "within_limits",
        "processing_status": "completed",
        "issues": [{"category": category, "severity": "warning"}],
        "metadata_issues": [],
        "feeds": [],
    }


class SafeSummaryTests(unittest.TestCase):
    def test_static_diagnostic_categories_are_allowlisted(self) -> None:
        used_categories: set[str] = set()
        source_root = Path(__file__).parents[1]
        for module_name in ("cli.py", "feed.py", "metadata.py", "paths.py", "stream.py"):
            tree = ast.parse((source_root / module_name).read_text(encoding="utf-8"))
            for node in ast.walk(tree):
                if isinstance(node, ast.Call):
                    callee = node.func.id if isinstance(node.func, ast.Name) else node.func.attr if isinstance(node.func, ast.Attribute) else ""
                    has_string_argument = (
                        node.args
                        and isinstance(node.args[0], ast.Constant)
                        and isinstance(node.args[0].value, str)
                    )
                    if callee in {"add_issue", "UtilityError", "append"} and has_string_argument:
                        used_categories.add(node.args[0].value)
                if (
                    isinstance(node, ast.Return)
                    and isinstance(node.value, ast.Tuple)
                    and len(node.value.elts) == 2
                ):
                    first, second = node.value.elts
                    if (
                        isinstance(first, ast.Constant)
                        and first.value is False
                        and isinstance(second, ast.Constant)
                        and isinstance(second.value, str)
                    ):
                        if re.fullmatch(r"[a-z][a-z_]+", second.value):
                            used_categories.add(second.value)

        self.assertLessEqual(used_categories, _ALLOWED_CATEGORIES)

    def test_known_diagnostic_category_is_emitted(self) -> None:
        summary = safe_summary(
            report_with_issue("draft_completeness_unverified"),
            restricted_report_written=False,
        )
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            print_safe_summary(summary)

        emitted = json.loads(output.getvalue())
        self.assertIn("draft_completeness_unverified", emitted["validation_check_categories"])

    def test_data_like_category_is_replaced_by_fixed_summary(self) -> None:
        restricted_value = "series_player_identifier_12345"
        summary = safe_summary(
            report_with_issue(restricted_value), restricted_report_written=False
        )
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            print_safe_summary(summary)

        emitted = output.getvalue()
        self.assertNotIn(restricted_value, emitted)
        self.assertEqual(
            "safe_summary_boundary_violation",
            json.loads(emitted)["validation_check_categories"][0],
        )

    def test_unexpected_summary_fields_are_not_emitted(self) -> None:
        summary = safe_summary(
            report_with_issue("draft_completeness_unverified"),
            restricted_report_written=False,
        )
        summary["restricted_record"] = "synthetic-private-value"
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            print_safe_summary(summary)

        self.assertNotIn("synthetic-private-value", output.getvalue())
        self.assertNotIn("restricted_record", output.getvalue())

    def test_semantic_warning_does_not_make_envelope_schema_incompatible(self) -> None:
        inventory = MetadataInventory(
            candidates={}, character_names={}, metadata_digests={}, row_counts={}, issues=[]
        )
        feed = FeedValidation("synthetic-series", "synthetic-feed", "needs_review")
        feed.issue_category_counts["draft_actions_element_schema_unresolved"] = 1
        feed.issue_severities["draft_actions_element_schema_unresolved"] = "warning"
        report = _validate_report(
            inventory,
            [],
            [feed],
            data_root=Path.cwd(),
            source_files=[],
            source_bytes=0,
            free_bytes=0,
            metadata_issues=[],
            validation_parameters={},
        )
        self.assertEqual("compatible", report["schema_compatibility"])

        feed.issue_category_counts["event_required_field_missing"] = 1
        feed.issue_severities["event_required_field_missing"] = "error"
        report = _validate_report(
            inventory,
            [],
            [feed],
            data_root=Path.cwd(),
            source_files=[],
            source_bytes=0,
            free_bytes=0,
            metadata_issues=[],
            validation_parameters={},
        )
        self.assertEqual("incompatible", report["schema_compatibility"])


if __name__ == "__main__":
    unittest.main()