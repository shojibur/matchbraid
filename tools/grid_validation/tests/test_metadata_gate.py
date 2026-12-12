from __future__ import annotations

import csv
import hashlib
import io
import json
import tempfile
import unittest
from dataclasses import asdict
from contextlib import redirect_stdout
from pathlib import Path

from tools.grid_validation.cli import main
from tools.grid_validation.metadata_adapter import build_normalized_usage
from tools.grid_validation.metadata_gate import (
    DEFAULT_METADATA_POLICY,
    METADATA_ALLOWED_CATEGORIES,
    MetadataEligibilityPolicy,
    apply_attestation,
    load_and_validate_metadata,
    make_attestation,
    safe_metadata_summary,
)
from tools.grid_validation.paths import DataPaths

GAME_FIELDS = (
    "title",
    "series_id",
    "game_id",
    "game_number",
    "finished",
    "winner_team_id",
    "team1_id",
    "team1_name",
    "team1_side",
    "team2_id",
    "team2_name",
    "team2_side",
    "patch",
    "started_at",
    "session",
    "session_valid",
)
ROSTER_FIELDS = (
    "title",
    "series_id",
    "game_id",
    "game_number",
    "team_id",
    "team_name",
    "side",
    "player_id",
    "player_name",
    "character_id",
    "character_name",
    "participation_status",
    "session",
)


class MetadataGateTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        (self.root / "lol").mkdir()
        (self.root / "meta").mkdir()
        self.paths = DataPaths(self.root, self.root / "lol", self.root / "meta")
        self.teams = {"synthetic-team-a": "Synthetic Team A", "synthetic-team-b": "Synthetic Team B"}
        self.champions = {
            f"synthetic-champion-{index:02d}": f"Synthetic Champion {index:02d}" for index in range(1, 13)
        }
        self.series_id = "synthetic-series-1"
        self.game_id = "synthetic-game-1"
        self.write_csv(
            self.root / "lol" / "series.csv",
            ("series_id", "file"),
            [{"series_id": self.series_id, "file": "not-read-by-metadata-gate"}],
        )
        self.write_csv(
            self.root / "meta" / "teams.csv",
            ("title", "team_id", "name"),
            [{"title": "lol", "team_id": team_id, "name": name} for team_id, name in self.teams.items()],
        )
        self.write_csv(
            self.root / "meta" / "characters.csv",
            ("title", "character_id", "name"),
            [
                {"title": "lol", "character_id": champion_id, "name": name}
                for champion_id, name in self.champions.items()
            ],
        )
        self.write_csv(self.root / "meta" / "games.csv", GAME_FIELDS, [self.game_row()])
        self.write_csv(self.root / "meta" / "rosters.csv", ROSTER_FIELDS, self.roster_rows())

    def write_csv(self, path: Path, fieldnames: tuple[str, ...], rows: list[dict[str, str]]) -> None:
        with path.open("w", encoding="utf-8", newline="") as destination:
            writer = csv.DictWriter(destination, fieldnames=fieldnames, extrasaction="ignore")
            writer.writeheader()
            writer.writerows(rows)

    def game_row(self, **overrides: str) -> dict[str, str]:
        row = {
            "title": "lol",
            "series_id": self.series_id,
            "game_id": self.game_id,
            "game_number": "1",
            "finished": "true",
            "winner_team_id": "synthetic-team-a",
            "team1_id": "synthetic-team-a",
            "team1_name": "Synthetic Team A",
            "team1_side": "blue",
            "team2_id": "synthetic-team-b",
            "team2_name": "Synthetic Team B",
            "team2_side": "red",
            "patch": "synthetic-patch-1",
            "started_at": "2026-01-01T00:00:00Z",
            "session": "1",
            "session_valid": "true",
        }
        row.update(overrides)
        return row

    def roster_rows(self) -> list[dict[str, str]]:
        rows: list[dict[str, str]] = []
        for team_id, start in (("synthetic-team-a", 1), ("synthetic-team-b", 6)):
            for offset in range(5):
                champion = f"synthetic-champion-{start + offset:02d}"
                rows.append(
                    {
                        "title": "lol",
                        "series_id": self.series_id,
                        "game_id": self.game_id,
                        "game_number": "1",
                        "team_id": team_id,
                        "team_name": self.teams[team_id],
                        "side": "blue" if team_id.endswith("a") else "red",
                        "player_id": f"synthetic-player-{start + offset:02d}",
                        "player_name": f"Synthetic Player {start + offset:02d}",
                        "character_id": champion,
                        "character_name": self.champions[champion],
                        "participation_status": "active",
                        "session": "1",
                    }
                )
        return rows

    def validate(
        self,
        *,
        policy: MetadataEligibilityPolicy | None = None,
        attested: bool = True,
    ):
        selected = policy or DEFAULT_METADATA_POLICY
        result = load_and_validate_metadata(self.paths, policy=selected)
        if attested:
            attestation = make_attestation(
                result,
                policy=selected,
                reviewed_by="synthetic-reviewer",
                reviewed_at="2026-01-01T00:00:00Z",
            )
            apply_attestation(result, policy=selected, attestation=attestation)
        return result

    def test_valid_metadata_produces_one_usage_record_per_team_champion(self) -> None:
        result = self.validate()
        self.assertEqual("passed", result.status)
        self.assertEqual(1, len(result.eligible_games))
        self.assertEqual(10, len(result.usage_records))
        self.assertEqual(10, len({(row.team_id, row.champion_id) for row in result.usage_records}))
        self.assertEqual([], result.issues)
        self.assertEqual([], result.observations)

    def test_invalid_session_and_unfinished_games_are_excluded(self) -> None:
        self.write_csv(
            self.root / "meta" / "games.csv",
            GAME_FIELDS,
            [self.game_row(session_valid="false", finished="false")],
        )
        result = self.validate()
        self.assertEqual("failed", result.status)
        self.assertEqual([], result.eligible_games)
        self.assertIn("metadata_session_invalid", result.diagnostic_categories)
        self.assertIn("metadata_game_not_finished", result.diagnostic_categories)

    def test_session_validity_must_be_consistent_within_a_series_session(self) -> None:
        other = self.game_row(
            game_id="synthetic-game-2",
            game_number="2",
            session_valid="false",
        )
        self.write_csv(
            self.root / "meta" / "games.csv",
            GAME_FIELDS,
            [self.game_row(), other],
        )
        rows = self.roster_rows()
        rows.extend(
            {
                **row,
                "game_id": "synthetic-game-2",
                "game_number": "2",
                "session": "2",
                "player_id": f"synthetic-player-b-{index}",
            }
            for index, row in enumerate(self.roster_rows())
        )
        self.write_csv(self.root / "meta" / "rosters.csv", ROSTER_FIELDS, rows)
        result = self.validate()
        self.assertIn("metadata_session_consistency_unresolved", result.diagnostic_categories)
        self.assertEqual([], result.eligible_games)

    def test_winner_and_team_joins_are_required(self) -> None:
        self.write_csv(
            self.root / "meta" / "games.csv",
            GAME_FIELDS,
            [self.game_row(winner_team_id="synthetic-team-c")],
        )
        result = self.validate()
        self.assertIn("metadata_winner_unresolved", result.diagnostic_categories)
        self.assertEqual([], result.eligible_games)

    def test_inactive_players_do_not_inflate_usage(self) -> None:
        rows = self.roster_rows()
        rows.append(
            {
                **rows[0],
                "player_id": "synthetic-player-99",
                "character_id": "synthetic-champion-11",
                "character_name": self.champions["synthetic-champion-11"],
                "participation_status": "inactive",
            }
        )
        self.write_csv(self.root / "meta" / "rosters.csv", ROSTER_FIELDS, rows)
        result = self.validate()
        self.assertEqual("passed", result.status)
        self.assertEqual(10, len(result.usage_records))
        self.assertNotIn("synthetic-champion-11", {row.champion_id for row in result.usage_records})

    def test_inactive_rows_without_champions_are_ignored(self) -> None:
        rows = self.roster_rows()
        rows.append(
            {
                **rows[0],
                "player_id": "synthetic-player-99",
                "character_id": "",
                "character_name": "",
                "participation_status": "inactive",
            }
        )
        self.write_csv(self.root / "meta" / "rosters.csv", ROSTER_FIELDS, rows)
        result = self.validate()
        self.assertEqual("passed", result.status)
        self.assertEqual(10, len(result.usage_records))
        self.assertNotIn("metadata_roster_join_unresolved", result.diagnostic_categories)

    def test_active_rows_without_champions_are_excluded(self) -> None:
        rows = self.roster_rows()
        rows[0]["character_id"] = ""
        self.write_csv(self.root / "meta" / "rosters.csv", ROSTER_FIELDS, rows)
        result = self.validate()
        self.assertIn("metadata_roster_champion_unresolved", result.diagnostic_categories)
        self.assertEqual([], result.usage_records)

    def test_exact_duplicate_roster_rows_are_deduplicated(self) -> None:
        rows = self.roster_rows()
        self.write_csv(self.root / "meta" / "rosters.csv", ROSTER_FIELDS, [*rows, rows[0]])
        result = self.validate()
        self.assertEqual("passed", result.status)
        self.assertIn("metadata_duplicate_roster_rows_ignored", result.diagnostic_categories)
        self.assertEqual(10, len(result.usage_records))

    def test_conflicting_player_champion_rows_exclude_the_game(self) -> None:
        rows = self.roster_rows()
        rows.append({**rows[0], "character_id": "synthetic-champion-12"})
        self.write_csv(self.root / "meta" / "rosters.csv", ROSTER_FIELDS, rows)
        result = self.validate()
        self.assertEqual("failed", result.status)
        self.assertIn("metadata_roster_conflicting_duplicate", result.diagnostic_categories)
        self.assertEqual([], result.usage_records)

    def test_unknown_champion_and_wrong_team_are_excluded(self) -> None:
        rows = self.roster_rows()
        rows[0]["character_id"] = "synthetic-unknown-champion"
        rows[1]["team_id"] = "synthetic-team-c"
        self.write_csv(self.root / "meta" / "rosters.csv", ROSTER_FIELDS, rows)
        result = self.validate()
        self.assertIn("metadata_roster_champion_unresolved", result.diagnostic_categories)
        self.assertIn("metadata_roster_team_not_in_game", result.diagnostic_categories)
        self.assertEqual([], result.usage_records)

    def test_repeated_champion_and_player_on_two_teams_are_excluded(self) -> None:
        rows = self.roster_rows()
        rows[1]["character_id"] = rows[0]["character_id"]
        rows[2]["team_id"] = "synthetic-team-a"
        rows[2]["player_id"] = rows[0]["player_id"]
        self.write_csv(self.root / "meta" / "rosters.csv", ROSTER_FIELDS, rows)
        result = self.validate()
        self.assertIn("metadata_roster_champion_repeated", result.diagnostic_categories)
        self.assertIn("metadata_roster_conflicting_duplicate", result.diagnostic_categories)
        self.assertEqual([], result.usage_records)

    def test_unknown_participation_status_is_not_counted(self) -> None:
        rows = self.roster_rows()
        rows[0]["participation_status"] = "substitute"
        self.write_csv(self.root / "meta" / "rosters.csv", ROSTER_FIELDS, rows)
        result = self.validate()
        self.assertIn("metadata_participation_status_unresolved", result.diagnostic_categories)
        self.assertEqual([], result.usage_records)

    def test_default_real_policy_requires_owner_attestation(self) -> None:
        result = load_and_validate_metadata(self.paths)
        self.assertEqual("needs_review", result.status)
        self.assertIn("metadata_policy_attestation_required", result.diagnostic_categories)
        self.assertEqual(10, len(result.usage_records))

    def test_normalized_usage_export_is_ready_only_after_reviewed_gate(self) -> None:
        result = self.validate()
        export = build_normalized_usage(result)
        self.assertEqual("ready", export.status)
        assert export.records is not None
        self.assertFalse(export.records["synthetic"])
        self.assertEqual(1, len(export.records["games"]))
        self.assertEqual(10, len(export.records["roster_entries"]))
        self.assertTrue(export.records["dataset_version"].startswith("grid-metadata-usage-"))
        for entry in export.records["roster_entries"]:
            self.assertNotIn(self.game_id, entry["source_ref"])
            self.assertNotIn(entry["champion_id"], entry["source_ref"])

        unreviewed = load_and_validate_metadata(self.paths)
        blocked = build_normalized_usage(unreviewed)
        self.assertEqual("blocked", blocked.status)
        self.assertIn("metadata_policy_attestation_required", blocked.issues)
        self.assertIsNone(blocked.records)

    def test_normalized_export_preserves_excluded_game_scope_and_reason(self) -> None:
        other_game = self.game_row(
            game_id="synthetic-game-2",
            game_number="2",
            session="2",
            session_valid="false",
        )
        self.write_csv(
            self.root / "meta" / "games.csv",
            GAME_FIELDS,
            [self.game_row(), other_game],
        )
        rows = self.roster_rows()
        rows.extend(
            {
                **row,
                "game_id": "synthetic-game-2",
                "game_number": "2",
                "session": "2",
                "player_id": f"synthetic-player-b-{index}",
            }
            for index, row in enumerate(self.roster_rows())
        )
        self.write_csv(self.root / "meta" / "rosters.csv", ROSTER_FIELDS, rows)
        result = self.validate()
        self.assertEqual("passed", result.status)
        self.assertEqual("partial", result.coverage_status)
        export = build_normalized_usage(result)
        self.assertEqual("ready", export.status)
        assert export.records is not None
        games = {game["game_id"]: game for game in export.records["games"]}
        self.assertEqual(2, len(games))
        self.assertIn("metadata_session_invalid", games["synthetic-game-2"]["exclusion_reasons"])
        self.assertEqual(
            {"synthetic-game-1", "synthetic-game-2"},
            {entry["game_id"] for entry in export.records["roster_entries"]},
        )

    def test_dataset_level_roster_ambiguity_blocks_execution(self) -> None:
        rows = self.roster_rows()
        rows.append({**rows[0], "game_id": "synthetic-unknown-game"})
        self.write_csv(self.root / "meta" / "rosters.csv", ROSTER_FIELDS, rows)
        result = self.validate()
        self.assertEqual("failed", result.status)
        self.assertIn("metadata_roster_join_unresolved", result.diagnostic_categories)

    def test_game_number_is_part_of_roster_deduplication_identity(self) -> None:
        rows = self.roster_rows()
        rows.append({**rows[0], "game_number": "2"})
        self.write_csv(self.root / "meta" / "rosters.csv", ROSTER_FIELDS, rows)
        result = self.validate()
        self.assertIn("metadata_roster_game_number_mismatch", result.diagnostic_categories)
        self.assertNotIn("metadata_duplicate_roster_rows_ignored", result.diagnostic_categories)
        self.assertEqual([], result.usage_records)

    def test_attestation_must_match_source_and_policy_digests(self) -> None:
        result = self.validate(attested=False)
        attestation = make_attestation(
            result,
            reviewed_by="synthetic-reviewer",
            reviewed_at="2026-01-01T00:00:00Z",
        )
        attestation = type(attestation)(
            **{
                **attestation.__dict__,
                "metadata_digests": {**attestation.metadata_digests, "games.csv": "sha256:stale"},
            }
        )
        apply_attestation(result, attestation=attestation)
        self.assertEqual("failed", result.status)
        self.assertIn("metadata_policy_attestation_invalid", result.diagnostic_categories)

    def test_cli_metadata_validate_emits_only_the_allowlisted_summary(self) -> None:
        output = io.StringIO()
        with redirect_stdout(output):
            exit_code = main(
                [
                    "metadata-validate",
                    "--data-dir",
                    str(self.root),
                    "--report-mode",
                    "safe-summary-only",
                    "--confirm-data-authorization",
                    "--min-free-bytes",
                    "1",
                ]
            )
        self.assertEqual(1, exit_code)
        summary = json.loads(output.getvalue())
        self.assertEqual(
            {
                "format",
                "schema_compatibility",
                "validation_status",
                "coverage_status",
                "gate_version",
                "policy_version",
                "policy_reviewed",
                "attestation_verified",
                "storage_status",
                "processing_status",
                "restricted_report_written",
                "diagnostic_categories",
            },
            set(summary),
        )
        self.assertTrue(set(summary["diagnostic_categories"]) <= METADATA_ALLOWED_CATEGORIES)
        serialized = output.getvalue()
        self.assertNotIn(self.game_id, serialized)
        self.assertNotIn(self.series_id, serialized)
        self.assertNotIn("synthetic-player", serialized)

    def test_cli_attestation_file_enables_reviewed_gate(self) -> None:
        result = load_and_validate_metadata(self.paths)
        attestation = make_attestation(
            result,
            reviewed_by="synthetic-reviewer",
            reviewed_at="2026-01-01T00:00:00Z",
        )
        with tempfile.TemporaryDirectory() as attestation_dir:
            path = Path(attestation_dir) / "attestation.json"
            path.write_text(json.dumps(asdict(attestation)), encoding="utf-8")
            output = io.StringIO()
            with redirect_stdout(output):
                exit_code = main(
                    [
                        "metadata-validate",
                        "--data-dir",
                        str(self.root),
                        "--report-mode",
                        "safe-summary-only",
                        "--confirm-data-authorization",
                        "--min-free-bytes",
                        "1",
                        "--policy-attestation",
                        str(path),
                    ]
                )
        self.assertEqual(0, exit_code)
        summary = json.loads(output.getvalue())
        self.assertEqual("passed", summary["validation_status"])
        self.assertTrue(summary["policy_reviewed"])
        self.assertTrue(summary["attestation_verified"])
        self.assertEqual("complete", summary["coverage_status"])

    def test_metadata_attest_command_writes_external_artifact(self) -> None:
        result = self.validate()
        with (
            tempfile.TemporaryDirectory() as report_dir,
            tempfile.TemporaryDirectory() as output_dir,
        ):
            report_path = Path(report_dir) / "restricted-report.json"
            output_path = Path(output_dir) / "attestation.json"
            report_path.write_text(json.dumps(result.to_report()), encoding="utf-8")
            output = io.StringIO()
            with redirect_stdout(output):
                exit_code = main(
                    [
                        "metadata-attest",
                        "--data-dir",
                        str(self.root),
                        "--confirm-data-authorization",
                        "--report",
                        str(report_path),
                        "--output",
                        str(output_path),
                        "--reviewer",
                        "synthetic-reviewer",
                        "--confirm-review",
                    ]
                )
            self.assertEqual(0, exit_code)
            summary = json.loads(output.getvalue())
            self.assertEqual("created", summary["status"])
            self.assertTrue(summary["attestation_digest"].startswith("sha256:"))
            self.assertTrue(output_path.is_file())
            attestation = json.loads(output_path.read_text(encoding="utf-8"))
            self.assertEqual("synthetic-reviewer", attestation["reviewed_by"])
            self.assertEqual(result.metadata_digests, attestation["metadata_digests"])

    def test_metadata_export_command_writes_runtime_activation(self) -> None:
        result = self.validate()
        attestation = make_attestation(
            result,
            reviewed_by="synthetic-reviewer",
            reviewed_at="2026-01-01T00:00:00Z",
        )
        with (
            tempfile.TemporaryDirectory() as attestation_dir,
            tempfile.TemporaryDirectory() as output_dir,
        ):
            attestation_path = Path(attestation_dir) / "attestation.json"
            output_path = Path(output_dir) / "activation.json"
            attestation_path.write_text(json.dumps(asdict(attestation)), encoding="utf-8")
            output = io.StringIO()
            with redirect_stdout(output):
                exit_code = main(
                    [
                        "metadata-export",
                        "--data-dir",
                        str(self.root),
                        "--confirm-data-authorization",
                        "--min-free-bytes",
                        "1",
                        "--policy-attestation",
                        str(attestation_path),
                        "--output",
                        str(output_path),
                    ]
                )
            self.assertEqual(0, exit_code)
            summary = json.loads(output.getvalue())
            self.assertEqual("created", summary["status"])
            payload = json.loads(output_path.read_text(encoding="utf-8"))
            self.assertEqual("matchbraid-metadata-activation-export-v2", payload["format"])
            records = payload["records"]
            expected_digest = "sha256:" + hashlib.sha256(
                json.dumps(records, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
            ).hexdigest()
            self.assertEqual(expected_digest, payload["records_digest"])
            self.assertEqual(sorted(game.game_id for game in result.eligible_games), payload["eligible_game_ids"])
            self.assertEqual([], payload["excluded_games"])
            self.assertEqual("grid-lol-champion-usage", records["dataset_id"])
            self.assertFalse(records["synthetic"])
            self.assertTrue(records["dataset_version"].startswith("grid-metadata-usage-"))
            self.assertEqual(1, len(records["games"]))
            self.assertEqual(10, len(records["roster_entries"]))

    def test_attestation_rejects_stale_review_source(self) -> None:
        result = self.validate()
        with (
            tempfile.TemporaryDirectory() as report_dir,
            tempfile.TemporaryDirectory() as output_dir,
        ):
            report = result.to_report()
            report["metadata_digests"] = {**result.metadata_digests, "games.csv": "0" * 64}
            report_path = Path(report_dir) / "restricted-report.json"
            output_path = Path(output_dir) / "attestation.json"
            report_path.write_text(json.dumps(report), encoding="utf-8")
            output = io.StringIO()
            with redirect_stdout(output):
                exit_code = main(
                    [
                        "metadata-attest",
                        "--data-dir",
                        str(self.root),
                        "--confirm-data-authorization",
                        "--report",
                        str(report_path),
                        "--output",
                        str(output_path),
                        "--reviewer",
                        "synthetic-reviewer",
                        "--confirm-review",
                    ]
                )
            self.assertNotEqual(0, exit_code)
            self.assertFalse(output_path.exists())
            self.assertIn("attestation_source_stale", output.getvalue())

    def test_safe_summary_is_category_only_and_allowlisted(self) -> None:
        result = self.validate()
        summary = safe_metadata_summary(result)
        serialized = json.dumps(summary, sort_keys=True)
        self.assertNotIn(self.game_id, serialized)
        self.assertNotIn(self.series_id, serialized)
        self.assertNotIn("synthetic-player", serialized)
        self.assertNotIn("Synthetic Champion 01", serialized)
        self.assertTrue(set(summary["diagnostic_categories"]) <= METADATA_ALLOWED_CATEGORIES)


if __name__ == "__main__":
    unittest.main()