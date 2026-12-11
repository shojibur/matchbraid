"""Conservative event-envelope and draft-event validation for the discovery spike."""

from __future__ import annotations

import hashlib
import json
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from .metadata import SeriesCandidate
from .paths import UtilityError
from .stream import iter_jsonl_lines


SESSION_START = "grid-started-feed"
SESSION_END = "grid-ended-feed"
GAME_START = "series-started-game"
GAME_END = "series-ended-game"
GAME_ROLLBACK = "series-!started-game"
PICK_EVENT = "team-picked-character"
BAN_EVENT = "team-banned-character"
SESSION_BOUNDARY_EVENTS = frozenset({SESSION_START, SESSION_END})


@dataclass
class FeedValidation:
    series_id: str
    feed_name: str
    status: str
    issues: list[dict[str, Any]] = field(default_factory=list)
    counts: list[dict[str, Any]] = field(default_factory=list)
    evidence: list[dict[str, Any]] = field(default_factory=list)
    event_total: int = 0
    envelope_total: int = 0
    session_total: int = 0
    partial_state_total: int = 0
    full_state_event_total: int = 0
    full_state_payload_total: int = 0
    session_boundary_full_state_without_payload_total: int = 0
    full_state_draft_actions_seen: bool = False
    last_full_state_draft_actions_present: bool | None = None
    draft_rules_reference: str | None = None
    session_identity_status: str = "unverified"
    session_reconciliation: list[dict[str, Any]] = field(default_factory=list)
    sequence_forward_gap_total: int = 0
    sequence_regression_total: int = 0
    sequence_duplicate_total: int = 0
    draft_action_state_checks: list[dict[str, Any]] = field(default_factory=list)
    reconciliation_status: str = "unresolved"
    issue_category_counts: dict[str, int] = field(default_factory=dict)
    issue_severities: dict[str, str] = field(default_factory=dict)
    issue_details_truncated: bool = False


def _canonical_digest(value: Any) -> str:
    encoded = json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def _sequence_number(value: Any) -> int | None:
    if isinstance(value, bool) or not isinstance(value, int) or value < 1:
        return None
    return value


def _state_game_ids(value: Any) -> set[str]:
    if not isinstance(value, dict):
        return set()
    games = value.get("games")
    if not isinstance(games, list):
        return set()
    return {
        game["id"]
        for game in games
        if isinstance(game, dict) and isinstance(game.get("id"), str) and game["id"]
    }


def _json_type(value: Any) -> str:
    if value is None:
        return "null"
    if isinstance(value, bool):
        return "boolean"
    if isinstance(value, str):
        return "string"
    if isinstance(value, int):
        return "integer"
    if isinstance(value, float):
        return "number"
    if isinstance(value, dict):
        return "object"
    if isinstance(value, list):
        return "list"
    return "other"


def _draft_action_shape(value: Any) -> dict[str, Any]:
    """Describe only container/key/type structure for the restricted local report."""
    if isinstance(value, list):
        keys: set[str] = set()
        key_types: dict[str, set[str]] = defaultdict(set)
        non_object_elements = 0
        for element in value:
            if not isinstance(element, dict):
                non_object_elements += 1
                continue
            for key, item in element.items():
                key_text = str(key)
                keys.add(key_text)
                key_types[key_text].add(_json_type(item))
        shape: dict[str, Any] = {
            "container": "list",
            "element_count": len(value),
            "element_keys": sorted(keys)[:100],
            "element_key_types": {key: sorted(key_types[key]) for key in sorted(key_types)[:100]},
        }
        if non_object_elements:
            shape["non_object_element_count"] = non_object_elements
        return shape
    if isinstance(value, dict):
        return {"container": "object", "key_count": len(value)}
    return {"container": _json_type(value)}


def _event_schema(event: Any) -> tuple[bool, str | None]:
    if not isinstance(event, dict):
        return False, "event_not_object"
    required = {"id", "type", "actor", "action", "target", "includesFullState"}
    if not required.issubset(event):
        return False, "event_required_field_missing"
    if not isinstance(event["id"], str) or not event["id"]:
        return False, "event_identity_invalid"
    if not isinstance(event["type"], str) or not isinstance(event["action"], str):
        return False, "event_type_or_action_invalid"
    if not isinstance(event["actor"], dict) or not isinstance(event["target"], dict):
        return False, "event_actor_or_target_invalid"
    for participant in (event["actor"], event["target"]):
        if not isinstance(participant.get("type"), str) or not isinstance(participant.get("id"), str):
            return False, "event_actor_or_target_identity_invalid"
    expected_type = f"{event['actor']['type']}-{event['action']}-{event['target']['type']}"
    if event["type"] != expected_type:
        return False, "event_type_invariant_failed"
    if not isinstance(event["includesFullState"], bool):
        return False, "full_state_flag_invalid"
    if "seriesState" in event and not isinstance(event["seriesState"], dict):
        return False, "series_state_payload_invalid"
    if (
        event.get("includesFullState") is True
        and event.get("type") not in SESSION_BOUNDARY_EVENTS
        and not isinstance(event.get("seriesState"), dict)
    ):
        return False, "full_state_payload_missing"
    if "seriesStateDelta" in event and not isinstance(event["seriesStateDelta"], dict):
        return False, "partial_state_delta_invalid"
    return True, None


def validate_feed(
    path: Path,
    candidate: SeriesCandidate,
    character_names: dict[str, str],
    *,
    file_digest: str,
    max_line_bytes: int,
    max_decompressed_bytes: int,
    max_events: int,
    max_envelopes: int = 500_000,
    max_report_bytes: int = 10 * 1024 * 1024,
    expected_picks_per_game: int | None = None,
    expected_bans_per_game: int | None = None,
    draft_rules_reference: str | None = None,
    team_filter: str | None = None,
    decompressor: str = "auto",
    allow_plain_jsonl: bool = False,
) -> FeedValidation:
    result = FeedValidation(series_id=candidate.series_id, feed_name=path.name, status="unresolved")
    game_lookup = {game.game_id: game for game in candidate.games}
    invalid_games: set[str] = set()
    observations: list[dict[str, Any]] = []
    envelope_ids: dict[str, str] = {}
    event_ids: dict[str, str] = {}
    active_session = False
    session_full_state_seen = False
    active_game: str | None = None
    last_sequence: int | None = None
    fatal_categories: set[str] = set()
    warning_categories: set[str] = set()
    session_sequences: set[int] = set()
    session_records: list[dict[str, Any]] = []
    current_session: dict[str, Any] | None = None
    draft_action_shapes: dict[str, dict[str, Any]] = {}
    contextual_action_counts: Counter[str] = Counter()
    event_total = 0
    ended_sessions = 0
    issue_detail_limit = max(1, min(1000, max_report_bytes // 512))
    estimated_record_bytes = 0

    if max_report_bytes <= 0:
        raise UtilityError("invalid_limit", "The output-size limit must be positive.")

    def add_issue(category: str, *, severity: str = "error", line: int | None = None, sequence: int | None = None, reference: str | None = None) -> None:
        result.issue_category_counts[category] = result.issue_category_counts.get(category, 0) + 1
        if category not in result.issue_severities or severity == "error":
            result.issue_severities[category] = severity
        if len(result.issues) < issue_detail_limit:
            issue: dict[str, Any] = {"category": category, "severity": severity}
            if line is not None:
                issue["line_number"] = line
            if sequence is not None:
                issue["sequence_number"] = sequence
            if reference is not None:
                if len(reference.encode("utf-8")) <= 256:
                    issue["source_reference"] = reference
                else:
                    issue["source_reference_sha256"] = hashlib.sha256(reference.encode("utf-8")).hexdigest()
            result.issues.append(issue)
        else:
            result.issue_details_truncated = True
        if severity == "error":
            fatal_categories.add(category)
        else:
            warning_categories.add(category)

    def state_context_references(event: dict[str, Any]) -> tuple[set[str], bool]:
        state_ids = _state_game_ids(event.get("seriesState"))
        delta_ids = _state_game_ids(event.get("seriesStateDelta"))
        if state_ids and delta_ids and state_ids != delta_ids:
            return state_ids | delta_ids, True
        return state_ids or delta_ids, False

    def state_game_context(event: dict[str, Any]) -> tuple[str | None, str | None]:
        context_ids, conflict = state_context_references(event)
        if conflict:
            return None, "draft_game_context_unresolved"
        if not context_ids:
            return None, "draft_without_game_context"
        if len(context_ids) != 1:
            return None, "draft_game_context_unresolved"
        game_id = next(iter(context_ids))
        if game_id not in game_lookup:
            return None, "draft_game_reference_unresolved"
        return game_id, None

    def context_conflicts_with_active_game(event: dict[str, Any], game_id: str) -> tuple[set[str], bool]:
        context_ids, conflict = state_context_references(event)
        return context_ids, conflict or (bool(context_ids) and game_id not in context_ids)

    def remember_game(game_id: str | None) -> None:
        if current_session is not None and game_id is not None:
            current_session["observed_game_ids"].add(game_id)

    if not candidate.filename:
        add_issue("feed_filename_unresolved")
        result.status = "blocked"
        return result
    if any(game.session_valid is not True or game.finished is not True for game in candidate.games):
        add_issue("metadata_session_not_eligible")
    if len(candidate.sessions) != 1:
        add_issue("metadata_session_count_unresolved")
    if team_filter and not all(team_filter in game.team_ids for game in candidate.games):
        add_issue("team_filter_not_in_metadata")

    try:
        for line_number, raw_line in iter_jsonl_lines(
            path,
            max_line_bytes=max_line_bytes,
            max_decompressed_bytes=max_decompressed_bytes,
            backend=decompressor,
            allow_plain_jsonl=allow_plain_jsonl,
        ):
            result.envelope_total += 1
            if result.envelope_total > max_envelopes:
                raise UtilityError("envelope_limit_reached", "A feed exceeds the configured envelope limit.", 3)
            try:
                envelope = json.loads(raw_line)
            except (UnicodeDecodeError, json.JSONDecodeError, RecursionError):
                add_issue("envelope_json_invalid", line=line_number)
                continue
            if not isinstance(envelope, dict):
                add_issue("envelope_not_object", line=line_number)
                continue
            required_envelope = {"id", "correlationId", "occurredAt", "seriesId", "sequenceNumber", "events"}
            if not required_envelope.issubset(envelope):
                add_issue("envelope_required_field_missing", line=line_number)
                continue
            envelope_id = envelope.get("id")
            envelope_series = envelope.get("seriesId")
            sequence = _sequence_number(envelope.get("sequenceNumber"))
            events = envelope.get("events")
            if not isinstance(envelope_id, str) or not envelope_id:
                add_issue("envelope_identity_invalid", line=line_number)
                continue
            if not isinstance(envelope.get("correlationId"), str) or not envelope["correlationId"]:
                add_issue("envelope_correlation_identity_invalid", line=line_number)
                continue
            if not isinstance(envelope.get("occurredAt"), str) or not envelope["occurredAt"]:
                add_issue("envelope_timestamp_invalid", line=line_number)
                continue
            if envelope_series != candidate.series_id:
                add_issue("envelope_series_mismatch", line=line_number, reference=envelope_id)
                continue
            if sequence is None:
                add_issue("sequence_number_invalid", line=line_number, reference=envelope_id)
                continue
            if not isinstance(events, list):
                add_issue("envelope_events_invalid", line=line_number, sequence=sequence, reference=envelope_id)
                continue
            digest = _canonical_digest(envelope)
            envelope_key = hashlib.sha256(envelope_id.encode("utf-8")).hexdigest()
            if envelope_key in envelope_ids:
                if envelope_ids[envelope_key] == digest:
                    add_issue("duplicate_envelope_identical", severity="warning", line=line_number, sequence=sequence, reference=envelope_id)
                else:
                    add_issue("duplicate_envelope_conflicting", line=line_number, sequence=sequence, reference=envelope_id)
                continue
            envelope_ids[envelope_key] = digest

            start_events = [event for event in events if isinstance(event, dict) and event.get("type") == SESSION_START]
            end_events = [event for event in events if isinstance(event, dict) and event.get("type") == SESSION_END]
            if len(start_events) > 1 or len(end_events) > 1:
                add_issue("session_boundary_duplicate", line=line_number, sequence=sequence, reference=envelope_id)
            if start_events and events and events[0] not in start_events:
                add_issue("session_boundary_order_unresolved", line=line_number, sequence=sequence, reference=envelope_id)
            if end_events and events and events[-1] not in end_events:
                add_issue("session_boundary_order_unresolved", line=line_number, sequence=sequence, reference=envelope_id)
            if start_events:
                if active_session:
                    add_issue("session_restarted_without_end", line=line_number, sequence=sequence, reference=envelope_id)
                active_session = True
                last_sequence = None
                session_sequences.clear()
                session_full_state_seen = False
                result.last_full_state_draft_actions_present = None
                result.session_total += 1
                current_session = {
                    "ordinal": result.session_total,
                    "full_state_seen": False,
                    "observed_game_ids": set(),
                    "final_state_game_ids": set(),
                }
                session_records.append(current_session)
                active_game = None
            if not active_session:
                add_issue("events_outside_session", line=line_number, sequence=sequence, reference=envelope_id)
            else:
                if last_sequence is None:
                    if sequence != 1:
                        add_issue("sequence_not_starting_at_one", line=line_number, sequence=sequence, reference=envelope_id)
                elif sequence in session_sequences:
                    result.sequence_duplicate_total += 1
                    add_issue("sequence_duplicate", line=line_number, sequence=sequence, reference=envelope_id)
                elif sequence < last_sequence:
                    result.sequence_regression_total += 1
                    add_issue("sequence_regression", line=line_number, sequence=sequence, reference=envelope_id)
                elif sequence > last_sequence + 1:
                    # The documented contract orders envelopes; it does not promise contiguous numbers.
                    result.sequence_forward_gap_total += 1
                last_sequence = sequence
                session_sequences.add(sequence)

            for event in events:
                event_total += 1
                if event_total > max_events:
                    raise UtilityError("event_limit_reached", "A feed exceeds the configured event limit.", 3)
                valid, schema_issue = _event_schema(event)
                if not valid:
                    add_issue(schema_issue or "event_schema_unresolved", line=line_number, sequence=sequence)
                    continue

                event_id = event["id"]
                event_digest = _canonical_digest(event)
                event_key = hashlib.sha256(event_id.encode("utf-8")).hexdigest()
                if event_key in event_ids:
                    if event_ids[event_key] == event_digest:
                        add_issue("duplicate_event_identical", severity="warning", line=line_number, sequence=sequence, reference=event_id)
                    else:
                        add_issue("duplicate_event_conflicting", line=line_number, sequence=sequence, reference=event_id)
                    continue
                event_ids[event_key] = event_digest
                result.event_total += 1

                if not active_session:
                    continue
                if event.get("includesFullState") is False:
                    result.partial_state_total += 1
                    add_issue("partial_state_not_reduced", severity="warning", line=line_number, sequence=sequence)
                if event.get("includesFullState") is True:
                    result.full_state_event_total += 1
                    state = event.get("seriesState")
                    if not isinstance(state, dict):
                        # Feed-session control markers can set the flag without a state payload.
                        result.session_boundary_full_state_without_payload_total += 1
                    else:
                        result.full_state_payload_total += 1
                        session_full_state_seen = True
                        state_game_ids = _state_game_ids(state)
                        if current_session is not None:
                            current_session["full_state_seen"] = True
                            current_session["observed_game_ids"].update(state_game_ids)
                            current_session["final_state_game_ids"] = set(state_game_ids)
                        result.last_full_state_draft_actions_present = "draftActions" in state
                        if "draftActions" in state:
                            result.full_state_draft_actions_seen = True
                            add_issue(
                                "draft_actions_element_schema_unresolved",
                                severity="warning",
                                line=line_number,
                                sequence=sequence,
                                reference=event_id,
                            )
                        games = state.get("games")
                        if isinstance(games, list):
                            for state_game in games:
                                if (
                                    isinstance(state_game, dict)
                                    and isinstance(state_game.get("id"), str)
                                    and "draftActions" in state_game
                                ):
                                    draft_action_shapes[state_game["id"]] = _draft_action_shape(
                                        state_game["draftActions"]
                                    )
                                    result.full_state_draft_actions_seen = True
                                    add_issue(
                                        "draft_actions_element_schema_unresolved",
                                        severity="warning",
                                        line=line_number,
                                        sequence=sequence,
                                        reference=event_id,
                                    )

                event_type = event["type"]
                actor = event["actor"]
                target = event["target"]
                action = event["action"]

                if event_type in {SESSION_START, SESSION_END}:
                    continue

                if event_type == GAME_ROLLBACK:
                    game_id = target.get("id") if target.get("type") == "game" else None
                    if game_id in game_lookup:
                        invalid_games.add(game_id)
                        remember_game(game_id)
                        if active_game == game_id:
                            active_game = None
                    else:
                        add_issue("rollback_game_reference_unresolved", line=line_number, sequence=sequence, reference=event_id)
                    add_issue("restarted_game_rolled_back", severity="warning", line=line_number, sequence=sequence, reference=event_id)
                    continue

                if action.startswith("!"):
                    if actor.get("type") == "team" and target.get("type") == "character":
                        reversal_game = active_game
                        if reversal_game is None:
                            reversal_game, _context_issue = state_game_context(event)
                        else:
                            context_ids, conflict = context_conflicts_with_active_game(event, reversal_game)
                            if conflict:
                                invalid_games.add(reversal_game)
                                invalid_games.update(context_ids & set(game_lookup))
                                add_issue(
                                    "draft_game_context_conflict",
                                    line=line_number,
                                    sequence=sequence,
                                    reference=event_id,
                                )
                        if reversal_game is not None:
                            invalid_games.add(reversal_game)
                            remember_game(reversal_game)
                        add_issue("draft_reversal_unresolved", line=line_number, sequence=sequence, reference=event_id)
                    else:
                        add_issue("non_draft_reversal_not_reduced", severity="warning", line=line_number, sequence=sequence, reference=event_id)
                    continue

                if event_type == GAME_START:
                    game_id = target.get("id") if target.get("type") == "game" else None
                    if game_id not in game_lookup:
                        add_issue("game_start_reference_unresolved", line=line_number, sequence=sequence, reference=event_id)
                        active_game = None
                    elif active_game is not None:
                        add_issue("nested_game_window", line=line_number, sequence=sequence, reference=event_id)
                        invalid_games.add(active_game)
                        active_game = game_id
                        remember_game(game_id)
                    else:
                        active_game = game_id
                        remember_game(game_id)
                    continue

                if event_type == GAME_END:
                    game_id = target.get("id") if target.get("type") == "game" else None
                    if game_id != active_game:
                        add_issue("game_end_window_mismatch", line=line_number, sequence=sequence, reference=event_id)
                        if active_game:
                            invalid_games.add(active_game)
                    active_game = None
                    continue

                if event_type not in {PICK_EVENT, BAN_EVENT}:
                    add_issue("non_draft_event_semantics_not_assessed", severity="warning", line=line_number, sequence=sequence)
                    continue
                draft_game = active_game
                if draft_game is None:
                    context_game, context_issue = state_game_context(event)
                    if context_game is None:
                        add_issue(
                            context_issue or "draft_without_game_context",
                            line=line_number,
                            sequence=sequence,
                            reference=event_id,
                        )
                        continue
                    draft_game = context_game
                else:
                    context_ids, conflict = context_conflicts_with_active_game(event, draft_game)
                    if conflict:
                        invalid_games.add(draft_game)
                        invalid_games.update(context_ids & set(game_lookup))
                        add_issue(
                            "draft_game_context_conflict",
                            line=line_number,
                            sequence=sequence,
                            reference=event_id,
                        )
                        continue
                contextual_action_counts[draft_game] += 1
                metadata = game_lookup.get(draft_game)
                if metadata is None or metadata.finished is not True or metadata.session_valid is not True:
                    invalid_games.add(draft_game)
                    add_issue("draft_game_not_eligible", line=line_number, sequence=sequence, reference=event_id)
                    continue
                team_id = actor.get("id")
                champion_id = target.get("id")
                if actor.get("type") != "team" or team_id not in metadata.team_ids:
                    invalid_games.add(draft_game)
                    add_issue("draft_team_attribution_unresolved", line=line_number, sequence=sequence, reference=event_id)
                    continue
                if target.get("type") != "character" or champion_id not in character_names:
                    invalid_games.add(draft_game)
                    add_issue("draft_character_reference_unresolved", line=line_number, sequence=sequence, reference=event_id)
                    continue
                remember_game(draft_game)
                observation = {
                    "game_id": draft_game,
                    "team_id": team_id,
                    "action": "pick" if event_type == PICK_EVENT else "ban",
                    "champion_id": champion_id,
                    "champion_name": character_names[champion_id],
                    "sequence_number": sequence,
                    "line_number": line_number,
                    "envelope_id": envelope_id,
                    "event_id": event_id,
                    "feed_file": path.name,
                    "feed_sha256": file_digest,
                }
                estimated_record_bytes += 2 * len(json.dumps(observation, ensure_ascii=False).encode("utf-8")) + 256
                if estimated_record_bytes > max_report_bytes // 2:
                    raise UtilityError("output_size_limit_reached", "Evidence accumulation reached the configured output-size limit.", 3)
                observations.append(observation)

            if end_events:
                if not active_session:
                    add_issue("session_end_without_start", line=line_number, sequence=sequence, reference=envelope_id)
                else:
                    if not session_full_state_seen:
                        add_issue("session_full_state_missing", severity="warning", line=line_number, sequence=sequence, reference=envelope_id)
                    active_session = False
                    ended_sessions += 1
                    active_game = None

    except UtilityError as exc:
        add_issue(exc.category)
        result.status = "limit_or_read_failure"
        return result

    if active_session:
        add_issue("incomplete_feed_session")
    if result.session_total == 0:
        add_issue("session_start_missing")
    if result.session_total > 1:
        add_issue("multiple_feed_sessions")
    metadata_sessions = set(candidate.sessions)
    ordinal_sessions = {str(index) for index in range(1, len(metadata_sessions) + 1)}
    if (
        metadata_sessions
        and metadata_sessions == ordinal_sessions
        and len(session_records) == len(metadata_sessions)
    ):
        identity_verified = True
        for ordinal, record in enumerate(session_records, start=1):
            expected_games = {
                game.game_id for game in candidate.games if game.session_id == str(ordinal)
            }
            if (
                not expected_games
                or record["full_state_seen"] is not True
                or record["final_state_game_ids"] != expected_games
                or not record["observed_game_ids"] <= expected_games
            ):
                identity_verified = False
                break
        if identity_verified:
            result.session_identity_status = "verified"
    if result.session_identity_status != "verified":
        add_issue("feed_to_metadata_session_identity_unverified", severity="warning")
    for ordinal, record in enumerate(session_records, start=1):
        metadata_session_id = str(ordinal) if str(ordinal) in metadata_sessions else None
        result.session_reconciliation.append(
            {
                "ordinal": ordinal,
                "metadata_session_id": metadata_session_id,
                "full_state_seen": record["full_state_seen"],
                "observed_game_ids": sorted(record["observed_game_ids"]),
                "final_state_game_ids": sorted(record["final_state_game_ids"]),
            }
        )
    if ended_sessions != result.session_total:
        add_issue("session_boundary_count_unresolved")
    if active_game is not None:
        invalid_games.add(active_game)
        add_issue("incomplete_game_window")
    if candidate.source_status == "invalid_session":
        add_issue("invalid_session_metadata")
    elif candidate.source_status == "multiple_sessions":
        add_issue("multiple_metadata_sessions")
    if result.full_state_draft_actions_seen:
        add_issue("draft_event_state_reconciliation_unresolved", severity="warning")
    for game_id in sorted(set(draft_action_shapes) | set(contextual_action_counts)):
        shape = draft_action_shapes.get(game_id)
        state_count = (
            shape.get("element_count")
            if shape is not None and shape.get("container") == "list"
            else None
        )
        event_count = contextual_action_counts.get(game_id, 0)
        check: dict[str, Any] = {
            "game_id": game_id,
            "in_final_full_state": shape is not None,
            "state_draft_action_count": state_count,
            "event_draft_action_count": event_count,
            "count_matches": state_count is not None and state_count == event_count,
            "identity_reconciled": False,
            "identity_status": "unresolved_element_schema",
        }
        if shape is not None:
            check["element_shape"] = shape
        result.draft_action_state_checks.append(check)
    if expected_picks_per_game is None or expected_bans_per_game is None:
        add_issue("draft_completeness_unverified", severity="warning")
    else:
        result.draft_rules_reference = draft_rules_reference
        if not draft_rules_reference:
            add_issue("draft_rules_reference_required", line=None, sequence=None)
        else:
            per_game: dict[str, Counter[str]] = defaultdict(Counter)
            for game_id in game_lookup:
                per_game[game_id]
            for observation in observations:
                per_game[observation["game_id"]][observation["action"]] += 1
            for game_id, counts in per_game.items():
                if counts["pick"] != expected_picks_per_game or counts["ban"] != expected_bans_per_game:
                    invalid_games.add(game_id)
                    add_issue("draft_expected_count_mismatch", reference=game_id)

    action_keys = Counter(
        (
            observation["game_id"],
            observation["team_id"],
            observation["action"],
            observation["champion_id"],
        )
        for observation in observations
    )
    for (game_id, _team_id, _action, _champion_id), duplicate_count in action_keys.items():
        if duplicate_count > 1:
            invalid_games.add(game_id)
            add_issue("duplicate_draft_action")

    if fatal_categories:
        observations = []

    if team_filter:
        filtered = [observation for observation in observations if observation["team_id"] == team_filter]
        if not filtered and observations:
            add_issue("team_filter_no_draft_events", severity="warning")
        observations = filtered

    if fatal_categories:
        result.status = "failed"
    elif warning_categories:
        result.status = "needs_review"
    else:
        result.status = "passed"

    usable = [
        observation
        for observation in observations
        if observation["game_id"] not in invalid_games
        and game_lookup[observation["game_id"]].finished is True
        and game_lookup[observation["game_id"]].session_valid is True
    ]
    grouped: dict[tuple[str, str, str, str], int] = defaultdict(int)
    references: dict[tuple[str, str, str, str], list[dict[str, Any]]] = defaultdict(list)
    for observation in usable:
        key = (
            observation["game_id"],
            observation["team_id"],
            observation["action"],
            observation["champion_id"],
        )
        grouped[key] += 1
        references[key].append(
            {
                "feed_file": observation["feed_file"],
                "feed_sha256": observation["feed_sha256"],
                "line_number": observation["line_number"],
                "sequence_number": observation["sequence_number"],
                "envelope_id": observation["envelope_id"],
                "event_id": observation["event_id"],
            }
        )
    for (game_id, team_id, action, champion_id), count in sorted(grouped.items()):
        result.counts.append(
            {
                "game_id": game_id,
                "team_id": team_id,
                "action": action,
                "champion_id": champion_id,
                "champion_name": character_names[champion_id],
                "observed_event_count": count,
            }
        )
        result.evidence.append(
            {
                "game_id": game_id,
                "team_id": team_id,
                "action": action,
                "champion_id": champion_id,
                "references": references[(game_id, team_id, action, champion_id)],
            }
        )

    result.reconciliation_status = "unresolved" if warning_categories or fatal_categories else "passed"
    return result