from __future__ import annotations

import json
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from tools.grid_validation.feed import validate_feed
from tools.grid_validation.paths import UtilityError, sha256_file
from tools.grid_validation.stream import iter_jsonl_lines
from tools.grid_validation.tests.synthetic import (
    CHAMPION_A,
    CHAMPION_B,
    GAME_ID,
    SERIES_ID,
    TEAM_A,
    TEAM_B,
    candidate,
    envelope,
    event,
    valid_events,
    write_jsonl,
)


class FeedValidationTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temporary = tempfile.TemporaryDirectory()
        self.root = Path(self.temporary.name)
        self.feed_path = self.root / "synthetic.jsonl"

    def tearDown(self) -> None:
        self.temporary.cleanup()

    def run_feed(
        self,
        events: list[dict],
        *,
        expected_picks: int | None = 1,
        expected_bans: int | None = 1,
        rules_reference: str | None = "synthetic-test-rules",
        series_candidate=None,
        max_events: int = 100,
        max_envelopes: int = 100,
        sequences: list[int] | None = None,
    ):
        if sequences is None:
            write_jsonl(self.feed_path, events)
        else:
            self.assertEqual(len(events), len(sequences))
            with self.feed_path.open("w", encoding="utf-8", newline="\n") as destination:
                for sequence, item in zip(sequences, events, strict=True):
                    destination.write(
                        json.dumps(envelope(sequence, item), sort_keys=True, separators=(",", ":")) + "\n"
                    )
        digest, _ = sha256_file(self.feed_path, 1024 * 1024)
        return validate_feed(
            self.feed_path,
            series_candidate or candidate(),
            {CHAMPION_A: "Synthetic Alpha", CHAMPION_B: "Synthetic Beta"},
            file_digest=digest,
            max_line_bytes=64 * 1024,
            max_decompressed_bytes=1024 * 1024,
            max_events=max_events,
            max_envelopes=max_envelopes,
            expected_picks_per_game=expected_picks,
            expected_bans_per_game=expected_bans,
            draft_rules_reference=rules_reference,
            allow_plain_jsonl=True,
        )

    def test_valid_draft_produces_deterministic_observed_counts_and_evidence(self) -> None:
        first = self.run_feed(valid_events())
        second = self.run_feed(valid_events())
        self.assertEqual("needs_review", first.status)
        self.assertEqual("unresolved", first.reconciliation_status)
        self.assertEqual(first.counts, second.counts)
        self.assertEqual(2, len(first.counts))
        self.assertEqual({"pick", "ban"}, {row["action"] for row in first.counts})
        self.assertTrue(all(row["observed_event_count"] == 1 for row in first.counts))
        self.assertTrue(all(ref["references"] for ref in first.evidence))

    def test_missing_envelope_field_fails_without_emitting_counts(self) -> None:
        events = valid_events()
        malformed = envelope(1, events[0])
        malformed.pop("events")
        self.feed_path.write_text(json.dumps(malformed) + "\n", encoding="utf-8")
        digest, _ = sha256_file(self.feed_path, 1024 * 1024)
        result = validate_feed(
            self.feed_path,
            candidate(),
            {CHAMPION_A: "Synthetic Alpha"},
            file_digest=digest,
            max_line_bytes=64 * 1024,
            max_decompressed_bytes=1024 * 1024,
            max_events=20,
            expected_picks_per_game=1,
            expected_bans_per_game=1,
            draft_rules_reference="synthetic-test-rules",
            allow_plain_jsonl=True,
        )
        self.assertIn("envelope_required_field_missing", {issue["category"] for issue in result.issues})
        self.assertEqual([], result.counts)

    def test_missing_event_state_flag_fails_schema_validation(self) -> None:
        events = valid_events()
        events[2].pop("includesFullState")
        result = self.run_feed(events)
        self.assertIn("event_required_field_missing", {issue["category"] for issue in result.issues})
        self.assertEqual([], result.counts)

    def test_identical_duplicate_event_is_detected_and_counted_once(self) -> None:
        events = valid_events()
        duplicated = events[:3] + [events[2]] + events[3:]
        result = self.run_feed(duplicated)
        self.assertIn("duplicate_event_identical", {issue["category"] for issue in result.issues})
        self.assertEqual(1, sum(row["observed_event_count"] for row in result.counts if row["action"] == "pick"))

    def test_conflicting_duplicate_event_blocks_counts(self) -> None:
        events = valid_events()
        conflict = dict(events[2])
        conflict["target"] = {"type": "character", "id": CHAMPION_B}
        events.insert(3, conflict)
        result = self.run_feed(events)
        self.assertIn("duplicate_event_conflicting", {issue["category"] for issue in result.issues})
        self.assertEqual([], result.counts)

    def test_invalid_metadata_session_is_excluded(self) -> None:
        result = self.run_feed(valid_events(), series_candidate=candidate(session_valid=False))
        self.assertIn("invalid_session_metadata", {issue["category"] for issue in result.issues})
        self.assertEqual([], result.counts)

    def test_partial_state_is_counted_as_partial_without_deletion_inference(self) -> None:
        events = valid_events()
        events[2] = event(
            "synthetic-pick",
            "team",
            TEAM_A,
            "picked",
            "character",
            CHAMPION_A,
            includesFullState=False,
            seriesStateDelta={"syntheticDelta": "present"},
        )
        result = self.run_feed(events)
        self.assertEqual(1, result.partial_state_total)
        self.assertEqual(2, len(result.counts))
        self.assertIn("partial_state_not_reduced", {issue["category"] for issue in result.issues})

    def test_full_state_draft_actions_are_not_interpreted(self) -> None:
        events = valid_events()
        events[2] = event(
            "synthetic-pick",
            "team",
            TEAM_A,
            "picked",
            "character",
            CHAMPION_A,
            includesFullState=True,
            seriesState={"draftActions": []},
        )
        result = self.run_feed(events)
        self.assertTrue(result.full_state_draft_actions_seen)
        self.assertIn("draft_actions_element_schema_unresolved", {issue["category"] for issue in result.issues})
        self.assertEqual(2, len(result.counts))

    def test_matching_draft_action_counts_do_not_establish_element_identity(self) -> None:
        events = valid_events()
        events[2]["seriesState"] = {
            "games": [
                {
                    "id": GAME_ID,
                    "draftActions": [
                        {"id": "synthetic-state-a", "type": "pick"},
                        {"id": "synthetic-state-b", "type": "ban"},
                    ],
                }
            ]
        }
        result = self.run_feed(events)
        check = result.draft_action_state_checks[0]
        self.assertTrue(check["count_matches"])
        self.assertFalse(check["identity_reconciled"])
        self.assertEqual("unresolved_element_schema", check["identity_status"])
        self.assertIn("draft_event_state_reconciliation_unresolved", {issue["category"] for issue in result.issues})

    def test_last_full_state_marker_is_tracked_without_retaining_state(self) -> None:
        events = valid_events()
        events[2] = event(
            "synthetic-pick",
            "team",
            TEAM_A,
            "picked",
            "character",
            CHAMPION_A,
            includesFullState=True,
            seriesState={"draftActions": []},
        )
        result = self.run_feed(events)
        self.assertTrue(result.full_state_draft_actions_seen)
        self.assertFalse(result.last_full_state_draft_actions_present)
        self.assertEqual(6, result.full_state_event_total)

    def test_non_draft_event_semantics_are_reported_but_not_calculated(self) -> None:
        events = valid_events()
        events.insert(3, event("synthetic-unrelated", "player", "synthetic-player", "levelled", "character", CHAMPION_A))
        result = self.run_feed(events)
        self.assertIn("non_draft_event_semantics_not_assessed", {issue["category"] for issue in result.issues})
        self.assertEqual(2, len(result.counts))

    def test_reversed_draft_action_is_not_reduced_and_excludes_game(self) -> None:
        events = valid_events()
        events.insert(4, event("synthetic-reversal", "team", TEAM_A, "!picked", "character", CHAMPION_A))
        result = self.run_feed(events)
        self.assertIn("draft_reversal_unresolved", {issue["category"] for issue in result.issues})
        self.assertEqual([], result.counts)

    def test_multiple_feed_sessions_are_detected(self) -> None:
        events = valid_events() + [
            event("synthetic-session-start-2", "grid", "grid", "started", "feed", "feed"),
            event("synthetic-session-end-2", "grid", "grid", "ended", "feed", "feed"),
        ]
        result = self.run_feed(events)
        self.assertEqual(2, result.session_total)
        self.assertIn("multiple_feed_sessions", {issue["category"] for issue in result.issues})
        self.assertEqual([], result.counts)

    def test_session_boundary_order_is_not_assumed(self) -> None:
        events = valid_events()
        first_envelope = envelope(1, events[1])
        first_envelope["events"] = [events[1], events[0]]
        with self.feed_path.open("w", encoding="utf-8") as destination:
            destination.write(json.dumps(first_envelope) + "\n")
            for sequence, item in enumerate(events[2:], start=2):
                destination.write(json.dumps(envelope(sequence, item)) + "\n")
        digest, _ = sha256_file(self.feed_path, 1024 * 1024)
        result = validate_feed(
            self.feed_path,
            candidate(),
            {CHAMPION_A: "Synthetic Alpha", CHAMPION_B: "Synthetic Beta"},
            file_digest=digest,
            max_line_bytes=64 * 1024,
            max_decompressed_bytes=1024 * 1024,
            max_events=100,
            expected_picks_per_game=1,
            expected_bans_per_game=1,
            draft_rules_reference="synthetic-test-rules",
            allow_plain_jsonl=True,
        )
        self.assertIn("session_boundary_order_unresolved", {issue["category"] for issue in result.issues})
        self.assertEqual([], result.counts)

    def test_expected_counts_without_authoritative_reference_fail_closed(self) -> None:
        result = self.run_feed(valid_events(), rules_reference=None)
        self.assertIn("draft_rules_reference_required", {issue["category"] for issue in result.issues})
        self.assertEqual([], result.counts)

    def test_incomplete_draft_counts_are_explicitly_failed_when_rules_are_supplied(self) -> None:
        result = self.run_feed(valid_events(), expected_picks=2, expected_bans=1)
        self.assertIn("draft_expected_count_mismatch", {issue["category"] for issue in result.issues})
        self.assertEqual([], result.counts)

    def test_unknown_champion_reference_is_excluded(self) -> None:
        events = valid_events()
        events[2] = event("synthetic-pick", "team", TEAM_A, "picked", "character", "synthetic-unknown")
        result = self.run_feed(events)
        self.assertIn("draft_character_reference_unresolved", {issue["category"] for issue in result.issues})
        self.assertEqual([], result.counts)

    def test_unknown_team_reference_is_excluded(self) -> None:
        events = valid_events()
        events[2] = event("synthetic-pick", "team", "synthetic-unknown-team", "picked", "character", CHAMPION_A)
        result = self.run_feed(events)
        self.assertIn("draft_team_attribution_unresolved", {issue["category"] for issue in result.issues})
        self.assertEqual([], result.counts)

    def test_game_rollback_invalidates_draft_observations(self) -> None:
        events = valid_events()
        events.insert(4, event("synthetic-rollback", "series", SERIES_ID, "!started", "game", GAME_ID))
        result = self.run_feed(events)
        self.assertIn("restarted_game_rolled_back", {issue["category"] for issue in result.issues})
        self.assertEqual([], result.counts)

    def test_duplicate_envelope_is_reported_without_double_counting(self) -> None:
        events = valid_events()
        write_jsonl(self.feed_path, events)
        lines = self.feed_path.read_text(encoding="utf-8").splitlines()
        first = json.loads(lines[2])
        first["sequenceNumber"] = 4
        lines.insert(4, json.dumps(first))
        self.feed_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
        digest, _ = sha256_file(self.feed_path, 1024 * 1024)
        result = validate_feed(
            self.feed_path,
            candidate(),
            {CHAMPION_A: "Synthetic Alpha", CHAMPION_B: "Synthetic Beta"},
            file_digest=digest,
            max_line_bytes=64 * 1024,
            max_decompressed_bytes=1024 * 1024,
            max_events=100,
            expected_picks_per_game=1,
            expected_bans_per_game=1,
            draft_rules_reference="synthetic-test-rules",
            allow_plain_jsonl=True,
        )
        self.assertIn("duplicate_envelope_conflicting", {issue["category"] for issue in result.issues})
        self.assertEqual([], result.counts)

    def test_event_and_line_limits_are_enforced(self) -> None:
        result = self.run_feed(valid_events(), max_events=2)
        self.assertIn("event_limit_reached", {issue["category"] for issue in result.issues})
        self.assertEqual("limit_or_read_failure", result.status)
        with self.assertRaises(UtilityError):
            list(iter_jsonl_lines(self.feed_path, max_line_bytes=8, max_decompressed_bytes=1024, allow_plain_jsonl=True))

    def test_envelope_limit_is_enforced_independently_of_event_limit(self) -> None:
        result = self.run_feed(valid_events(), max_events=100, max_envelopes=2)
        self.assertIn("envelope_limit_reached", {issue["category"] for issue in result.issues})
        self.assertEqual("limit_or_read_failure", result.status)

    def test_evidence_accumulation_obeys_output_budget(self) -> None:
        write_jsonl(self.feed_path, valid_events())
        digest, _ = sha256_file(self.feed_path, 1024 * 1024)
        result = validate_feed(
            self.feed_path,
            candidate(),
            {CHAMPION_A: "Synthetic Alpha", CHAMPION_B: "Synthetic Beta"},
            file_digest=digest,
            max_line_bytes=64 * 1024,
            max_decompressed_bytes=1024 * 1024,
            max_events=100,
            max_report_bytes=128,
            allow_plain_jsonl=True,
        )
        self.assertIn("output_size_limit_reached", {issue["category"] for issue in result.issues})
        self.assertEqual("limit_or_read_failure", result.status)
        self.assertEqual([], result.counts)

    def test_zstd_cli_streaming_round_trip_when_available(self) -> None:
        executable = shutil.which("zstd")
        if executable is None:
            self.skipTest("zstd CLI is unavailable")
        source = self.root / "synthetic-source.jsonl"
        write_jsonl(source, valid_events())
        compressed = self.root / "synthetic-source.jsonl.zst"
        with compressed.open("wb") as destination:
            subprocess.run([executable, "-q", "-c", "--", str(source)], check=True, stdout=destination, stderr=subprocess.DEVNULL)
        lines = list(iter_jsonl_lines(compressed, max_line_bytes=64 * 1024, max_decompressed_bytes=1024 * 1024, backend="zstd-cli"))
        self.assertEqual(6, len(lines))
        self.assertEqual(SERIES_ID, json.loads(lines[0][1])["seriesId"])


    def test_session_boundary_full_state_flags_without_payload_are_control_markers(self) -> None:
        events = valid_events()
        events[0].pop("seriesState")
        events[-1].pop("seriesState")
        result = self.run_feed(events)
        categories = {issue["category"] for issue in result.issues}
        self.assertNotIn("full_state_payload_missing", categories)
        self.assertEqual(2, result.session_boundary_full_state_without_payload_total)
        self.assertEqual(4, result.full_state_payload_total)
        self.assertEqual(2, len(result.counts))

    def test_non_boundary_full_state_flag_without_payload_still_fails(self) -> None:
        events = valid_events()
        events[1].pop("seriesState")
        result = self.run_feed(events)
        self.assertIn("full_state_payload_missing", {issue["category"] for issue in result.issues})
        self.assertEqual([], result.counts)

    def test_non_object_series_state_is_rejected(self) -> None:
        events = valid_events()
        events[1]["seriesState"] = []
        result = self.run_feed(events)
        self.assertIn("series_state_payload_invalid", {issue["category"] for issue in result.issues})
        self.assertEqual([], result.counts)

    def test_forward_sequence_gaps_do_not_violate_documented_ordering(self) -> None:
        result = self.run_feed(valid_events(), sequences=[1, 2, 4, 7, 8, 9])
        categories = {issue["category"] for issue in result.issues}
        self.assertNotIn("sequence_gap_or_regression", categories)
        self.assertNotIn("sequence_regression", categories)
        self.assertEqual(2, result.sequence_forward_gap_total)
        self.assertEqual(2, len(result.counts))

    def test_sequence_regression_is_rejected(self) -> None:
        result = self.run_feed(valid_events(), sequences=[1, 2, 4, 3, 5, 6])
        self.assertIn("sequence_regression", {issue["category"] for issue in result.issues})
        self.assertEqual(1, result.sequence_regression_total)
        self.assertEqual([], result.counts)

    def test_active_game_context_conflict_excludes_all_referenced_games(self) -> None:
        events = valid_events()
        events[2]["seriesState"] = {"games": [{"id": "synthetic-other-game"}]}
        result = self.run_feed(events)
        categories = {issue["category"] for issue in result.issues}
        self.assertIn("draft_game_context_conflict", categories)
        self.assertEqual([], result.counts)

    def test_active_game_context_allows_snapshot_containing_the_active_game(self) -> None:
        events = valid_events()
        events[2]["seriesState"] = {"games": [{"id": GAME_ID}, {"id": "synthetic-other-game"}]}
        result = self.run_feed(events)
        categories = {issue["category"] for issue in result.issues}
        self.assertNotIn("draft_game_context_conflict", categories)
        self.assertEqual(2, len(result.counts))

    def test_active_game_context_conflict_between_state_and_delta_is_rejected(self) -> None:
        events = valid_events()
        events[2]["seriesState"] = {"games": [{"id": GAME_ID}]}
        events[2]["seriesStateDelta"] = {"games": [{"id": "synthetic-other-game"}]}
        result = self.run_feed(events)
        categories = {issue["category"] for issue in result.issues}
        self.assertIn("draft_game_context_conflict", categories)
        self.assertEqual([], result.counts)

    def test_reversal_context_conflict_excludes_games(self) -> None:
        base = valid_events()
        reversal = event(
            "synthetic-reversal",
            "team",
            TEAM_A,
            "!picked",
            "character",
            CHAMPION_A,
            seriesState={"games": [{"id": "synthetic-other-game"}]},
        )
        events = [base[0], base[1], base[2], reversal, base[4], base[5]]
        result = self.run_feed(events)
        categories = {issue["category"] for issue in result.issues}
        self.assertIn("draft_reversal_unresolved", categories)
        self.assertIn("draft_game_context_conflict", categories)
        self.assertEqual([], result.counts)

    def test_pre_game_draft_uses_state_and_delta_game_references(self) -> None:
        base = valid_events()
        state = {"games": [{"id": GAME_ID}]}
        pick = event(
            "synthetic-pick",
            "team",
            TEAM_A,
            "picked",
            "character",
            CHAMPION_A,
            includesFullState=False,
            seriesState=state,
        )
        ban = event(
            "synthetic-ban",
            "team",
            TEAM_B,
            "banned",
            "character",
            CHAMPION_B,
            includesFullState=False,
            seriesStateDelta=state,
        )
        events = [base[0], pick, ban, base[1], base[4], base[5]]
        result = self.run_feed(events)
        categories = {issue["category"] for issue in result.issues}
        self.assertNotIn("draft_without_game_context", categories)
        self.assertNotIn("draft_game_context_unresolved", categories)
        self.assertEqual(2, len(result.counts))
        self.assertEqual({GAME_ID}, {row["game_id"] for row in result.counts})

    def test_pre_game_draft_without_state_game_reference_remains_unresolved(self) -> None:
        base = valid_events()
        pick = event(
            "synthetic-pick",
            "team",
            TEAM_A,
            "picked",
            "character",
            CHAMPION_A,
            includesFullState=False,
        )
        events = [base[0], pick, base[1], base[4], base[5]]
        result = self.run_feed(events)
        self.assertIn("draft_without_game_context", {issue["category"] for issue in result.issues})
        self.assertEqual([], result.counts)

    def test_pre_game_draft_with_multiple_state_games_is_unresolved(self) -> None:
        base = valid_events()
        pick = event(
            "synthetic-pick",
            "team",
            TEAM_A,
            "picked",
            "character",
            CHAMPION_A,
            includesFullState=False,
            seriesState={"games": [{"id": GAME_ID}, {"id": "synthetic-game-2"}]},
        )
        events = [base[0], pick, base[1], base[4], base[5]]
        result = self.run_feed(events)
        self.assertIn("draft_game_context_unresolved", {issue["category"] for issue in result.issues})
        self.assertEqual([], result.counts)

    def test_session_identity_is_verified_by_ordinal_and_game_scope(self) -> None:
        events = valid_events()
        for item in events:
            item["seriesState"] = {"games": [{"id": GAME_ID}]}
        result = self.run_feed(events, series_candidate=candidate(session_id="1"))
        self.assertEqual("verified", result.session_identity_status)
        self.assertNotIn(
            "feed_to_metadata_session_identity_unverified",
            {issue["category"] for issue in result.issues},
        )
        self.assertEqual("passed", result.status)
        self.assertEqual("passed", result.reconciliation_status)

    def test_session_identity_remains_unverified_when_final_game_scope_differs(self) -> None:
        events = valid_events()
        for item in events:
            item["seriesState"] = {"games": [{"id": GAME_ID}]}
        events[-1]["seriesState"] = {"games": [{"id": "synthetic-other-game"}]}
        result = self.run_feed(events, series_candidate=candidate(session_id="1"))
        self.assertEqual("unverified", result.session_identity_status)
        self.assertIn(
            "feed_to_metadata_session_identity_unverified",
            {issue["category"] for issue in result.issues},
        )

    def test_pre_game_reversal_excludes_the_state_referenced_game(self) -> None:
        base = valid_events()
        state = {"games": [{"id": GAME_ID}]}
        pick = event(
            "synthetic-pick",
            "team",
            TEAM_A,
            "picked",
            "character",
            CHAMPION_A,
            includesFullState=False,
            seriesState=state,
        )
        reversal = event(
            "synthetic-reversal",
            "team",
            TEAM_A,
            "!picked",
            "character",
            CHAMPION_A,
            includesFullState=False,
            seriesState=state,
        )
        events = [base[0], pick, reversal, base[1], base[4], base[5]]
        result = self.run_feed(events)
        categories = {issue["category"] for issue in result.issues}
        self.assertIn("draft_reversal_unresolved", categories)
        self.assertNotIn("draft_without_game_context", categories)
        self.assertEqual([], result.counts)


if __name__ == "__main__":
    unittest.main()