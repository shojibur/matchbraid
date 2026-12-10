from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from tools.grid_validation.metadata import load_inventory, select_candidates
from tools.grid_validation.paths import DataPaths, UtilityError
from tools.grid_validation.tests.synthetic import write_metadata_fixture


class MetadataTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temporary = tempfile.TemporaryDirectory()
        self.root = Path(self.temporary.name)
        write_metadata_fixture(self.root)
        self.paths = DataPaths(self.root, self.root / "lol", self.root / "meta")

    def tearDown(self) -> None:
        self.temporary.cleanup()

    def test_inventory_reads_only_required_metadata_and_selects_deterministically(self) -> None:
        inventory = load_inventory(self.paths, max_metadata_bytes=1024 * 1024)
        selected = select_candidates(inventory, max_series=2)
        self.assertEqual(["synthetic-valid-a", "synthetic-valid-b"], [item.series_id for item in selected])
        self.assertEqual(2, len(inventory.character_names))
        self.assertEqual({"series", "games", "characters"}, set(inventory.row_counts))
        team_selected = select_candidates(inventory, max_series=2, team_id="synthetic-team-a")
        self.assertEqual(["synthetic-valid-a", "synthetic-valid-b"], [item.series_id for item in team_selected])

    def test_explicit_invalid_and_multisession_edge_cases_are_selectable(self) -> None:
        inventory = load_inventory(self.paths, max_metadata_bytes=1024 * 1024)
        invalid = select_candidates(inventory, max_series=2, explicit_ids=["synthetic-valid-a"], edge_case="invalid")
        multi = select_candidates(inventory, max_series=2, explicit_ids=["synthetic-valid-a"], edge_case="multi-session")
        self.assertEqual("invalid_session", invalid[-1].source_status)
        self.assertEqual("multiple_sessions", multi[-1].source_status)

    def test_selection_rejects_paths_duplicates_and_over_limit(self) -> None:
        inventory = load_inventory(self.paths, max_metadata_bytes=1024 * 1024)
        with self.assertRaises(UtilityError):
            select_candidates(inventory, max_series=1, explicit_ids=["../outside"])
        with self.assertRaises(UtilityError):
            select_candidates(inventory, max_series=2, explicit_ids=["synthetic-valid-a", "synthetic-valid-a"])
        with self.assertRaises(UtilityError):
            select_candidates(inventory, max_series=6)
        selected = select_candidates(inventory, max_series=1, explicit_ids=["synthetic-valid-a"], edge_case="invalid")
        self.assertEqual(2, len(selected))


if __name__ == "__main__":
    unittest.main()