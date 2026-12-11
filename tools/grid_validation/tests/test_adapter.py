from __future__ import annotations

import dataclasses
import tempfile
import unittest
from pathlib import Path

from tools.grid_validation.adapter import build_normalized_draft
from tools.grid_validation.feed import validate_feed
from tools.grid_validation.metadata import MetadataInventory
from tools.grid_validation.paths import sha256_file
from tools.grid_validation.tests.synthetic import (
    CHAMPION_A,
    CHAMPION_B,
    GAME_ID,
    candidate,
    valid_events,
    write_jsonl,
)


class AdapterTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.feed_path = Path(self.temporary.name) / "synthetic.jsonl"
        self.inventory = MetadataInventory(
            candidates={},
            character_names={CHAMPION_A: "Synthetic Alpha", CHAMPION_B: "Synthetic Beta"},
            metadata_digests={"meta/games.csv": "sha256:synthetic-metadata"},
            row_counts={},
            issues=[],
        )

    def validate(self, events: list[dict], series_candidate):
        write_jsonl(self.feed_path, events)
        digest, _ = sha256_file(self.feed_path, 1024 * 1024)
        return validate_feed(
            self.feed_path,
            series_candidate,
            self.inventory.character_names,
            file_digest=digest,
            max_line_bytes=1024 * 1024,
            max_decompressed_bytes=1024 * 1024,
            max_events=100,
            max_envelopes=100,
            expected_picks_per_game=1,
            expected_bans_per_game=1,
            draft_rules_reference="synthetic-test-rules",
            allow_plain_jsonl=True,
        )

    def passing_result(self):
        events = valid_events()
        for item in events:
            item["seriesState"] = {"games": [{"id": GAME_ID}]}
        return self.validate(events, candidate(session_id="1"))

    def test_exports_normalized_records_when_existing_gate_passes(self) -> None:
        result = self.passing_result()
        self.assertEqual("passed", result.status)
        export = build_normalized_draft(candidate(session_id="1"), self.inventory, result)
        self.assertEqual("ready", export.status)
        self.assertEqual((), export.issues)
        assert export.records is not None
        self.assertFalse(export.records["synthetic"])
        self.assertEqual(1, len(export.records["games"]))
        self.assertEqual(2, len(export.records["actions"]))
        self.assertEqual(2, len(export.records["champions"]))
        self.assertEqual(2, len(export.records["teams"]))
        self.assertEqual("2026-01-01", export.records["games"][0]["played_on"])
        self.assertTrue(export.records["dataset_version"].startswith("grid-draft-"))
        for action in export.records["actions"]:
            self.assertNotIn(GAME_ID, action["source_ref"])
            self.assertNotIn(action["action_id"], action["source_ref"])

    def test_export_is_blocked_until_existing_gate_passes(self) -> None:
        result = self.validate(valid_events(), candidate())
        self.assertEqual("needs_review", result.status)
        export = build_normalized_draft(candidate(), self.inventory, result)
        self.assertEqual("blocked", export.status)
        self.assertIsNone(export.records)
        self.assertIn("existing_validation_gate_not_passed", export.issues)
        self.assertIn("feed_to_metadata_session_identity_unverified", export.issues)

    def test_export_requires_an_authoritative_rules_reference(self) -> None:
        result = self.passing_result()
        result.draft_rules_reference = None
        export = build_normalized_draft(candidate(session_id="1"), self.inventory, result)
        self.assertEqual("blocked", export.status)
        self.assertIn("draft_rules_reference_required", export.issues)
        self.assertIsNone(export.records)

    def test_export_is_blocked_when_normalized_game_metadata_is_incomplete(self) -> None:
        result = self.passing_result()
        base = candidate(session_id="1")
        game = dataclasses.replace(base.games[0], started_at=None)
        incomplete = dataclasses.replace(base, games=[game])
        export = build_normalized_draft(incomplete, self.inventory, result)
        self.assertEqual("blocked", export.status)
        self.assertIn("normalized_game_metadata_incomplete", export.issues)
        self.assertIsNone(export.records)


if __name__ == "__main__":
    unittest.main()