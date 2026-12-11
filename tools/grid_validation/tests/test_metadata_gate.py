from __future__ import annotations

import csv
import io
import json
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

from tools.grid_validation.cli import main
from tools.grid_validation.metadata_adapter import build_normalized_usage
from tools.grid_validation.metadata_gate import (
    METADATA_ALLOWED_CATEGORIES,
    MetadataEligibilityPolicy,
    load_and_validate_metadata,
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

    def validate(self, *, policy: MetadataEligibilityPolicy | None = None):
        return load_and_validate_metadata(
            self.paths,
            policy=policy or MetadataEligibilityPolicy(reviewed=True),
        )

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
        self.assertEqual("needs_review", result.status)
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

    def test_default_real_policy_requires_owner_review(self) -> None:
        result = load_and_validate_metadata(self.paths)
        self.assertEqual("needs_review", result.status)
        self.assertIn("metadata_eligibility_policy_unreviewed", result.diagnostic_categories)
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
        self.assertIn("metadata_usage_gate_not_passed", blocked.issues)
        self.assertIsNone(blocked.records)

    def test_normalized_usage_export_requires_complete_game_fields(self) -> None:
        result = self.validate()
        result.eligible_games[0] = type(result.eligible_games[0])(
            **{**result.eligible_games[0].__dict__, "started_at": None}
        )
        export = build_normalized_usage(result)
        self.assertEqual("blocked", export.status)
        self.assertIn("normalized_game_metadata_incomplete", export.issues)
        self.assertIsNone(export.records)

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