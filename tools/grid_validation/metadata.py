"""Metadata-first inventory and bounded deterministic series selection."""

from __future__ import annotations

import csv
import re
from dataclasses import dataclass, field
from pathlib import Path

from .paths import DataPaths, UtilityError, checked_source_file, sha256_file


SERIES_ID_PATTERN = re.compile(r"^[A-Za-z0-9._-]{1,128}$")


@dataclass(frozen=True)
class GameMetadata:
    game_id: str
    session_id: str | None
    session_valid: bool | None
    finished: bool | None
    team_ids: frozenset[str]
    patch: str | None
    team_sides: dict[str, str]
    game_number: int | None = None
    started_at: str | None = None
    team_names: dict[str, str] = field(default_factory=dict)


@dataclass
class SeriesCandidate:
    series_id: str
    filename: str | None
    games: list[GameMetadata] = field(default_factory=list)
    reasons: list[str] = field(default_factory=list)
    source_status: str = "unresolved"

    @property
    def sessions(self) -> frozenset[str]:
        return frozenset(game.session_id for game in self.games if game.session_id)

    @property
    def valid_single_session(self) -> bool:
        return (
            self.filename is not None
            and bool(self.games)
            and all(game.finished is True and game.session_valid is True for game in self.games)
            and all(game.session_id for game in self.games)
            and len(self.sessions) == 1
            and not self.reasons
        )


@dataclass
class MetadataInventory:
    candidates: dict[str, SeriesCandidate]
    character_names: dict[str, str]
    metadata_digests: dict[str, str]
    row_counts: dict[str, int]
    issues: list[str]


def _safe_csv_rows(path: Path, required: set[str], max_bytes: int) -> tuple[list[dict[str, str]], str]:
    digest, _ = sha256_file(path, max_bytes)
    try:
        with path.open("r", encoding="utf-8-sig", newline="") as source:
            reader = csv.DictReader(source)
            headers = set(reader.fieldnames or [])
            if not required.issubset(headers):
                raise UtilityError("metadata_schema_unresolved", "A required metadata index has an undocumented or incomplete header.")
            return list(reader), digest
    except UnicodeError as exc:
        raise UtilityError("metadata_encoding_unresolved", "A metadata index is not valid UTF-8.") from exc
    except csv.Error as exc:
        raise UtilityError("metadata_parse_failed", "A metadata index could not be parsed within the supported CSV format.") from exc
    except OSError as exc:
        raise UtilityError("metadata_read_failed", "A required metadata index could not be read.") from exc


def _parse_bool(value: str | None) -> bool | None:
    if value is None:
        return None
    normalized = value.strip().lower()
    if normalized in {"true", "1", "yes"}:
        return True
    if normalized in {"false", "0", "no"}:
        return False
    return None


def _text(value: str | None) -> str | None:
    normalized = (value or "").strip()
    return normalized or None


def _positive_int(value: str | None) -> int | None:
    normalized = _text(value)
    if normalized is None or not normalized.isdigit():
        return None
    parsed = int(normalized)
    return parsed if parsed >= 1 else None


def load_inventory(paths: DataPaths, *, max_metadata_bytes: int) -> MetadataInventory:
    series_path = checked_source_file(paths.root, paths.lol_dir / "series.csv")
    games_path = checked_source_file(paths.root, paths.metadata_dir / "games.csv")
    characters_path = checked_source_file(paths.root, paths.metadata_dir / "characters.csv")
    series_rows, series_digest = _safe_csv_rows(series_path, {"series_id", "file"}, max_metadata_bytes)
    game_rows, games_digest = _safe_csv_rows(
        games_path,
        {"title", "series_id", "game_id", "finished", "session", "session_valid", "team1_id", "team2_id"},
        max_metadata_bytes,
    )
    character_rows, characters_digest = _safe_csv_rows(
        characters_path,
        {"title", "character_id", "name"},
        max_metadata_bytes,
    )

    candidates: dict[str, SeriesCandidate] = {}
    issues: list[str] = []
    for row in series_rows:
        series_id = _text(row.get("series_id"))
        filename = _text(row.get("file"))
        if not series_id or not SERIES_ID_PATTERN.fullmatch(series_id):
            issues.append("invalid_series_identity")
            continue
        if series_id in candidates:
            candidates[series_id].reasons.append("duplicate_series_index_row")
            issues.append("duplicate_series_index_row")
            continue
        expected_filename = f"events_{series_id}_grid.jsonl.zst"
        if filename not in {expected_filename, f"lol/{expected_filename}"}:
            issues.append("feed_filename_unresolved")
            filename = None
        else:
            filename = expected_filename
        candidates[series_id] = SeriesCandidate(series_id=series_id, filename=filename)

    lol_game_rows: list[dict[str, str]] = []
    for row in game_rows:
        title = _text(row.get("title"))
        if title == "val":
            continue
        if title != "lol":
            issues.append("game_title_unresolved")
            continue
        lol_game_rows.append(row)

    row_counts: dict[str, int] = {
        "series": len(series_rows),
        "games": len(lol_game_rows),
    }
    for row in lol_game_rows:
        series_id = _text(row.get("series_id"))
        game_id = _text(row.get("game_id"))
        candidate = candidates.get(series_id or "")
        if candidate is None:
            issues.append("game_series_join_unresolved")
            continue
        if not game_id or any(game.game_id == game_id for game in candidate.games):
            candidate.reasons.append("missing_or_duplicate_game_identity")
            issues.append("missing_or_duplicate_game_identity")
            continue
        session_id = _text(row.get("session"))
        finished = _parse_bool(row.get("finished"))
        session_valid = _parse_bool(row.get("session_valid"))
        team_ids = frozenset(
            team_id
            for team_id in (_text(row.get("team1_id")), _text(row.get("team2_id")))
            if team_id
        )
        team_sides = {
            team_id: side
            for team_id, side in (
                (_text(row.get("team1_id")), _text(row.get("team1_side"))),
                (_text(row.get("team2_id")), _text(row.get("team2_side"))),
            )
            if team_id and side
        }
        team_names = {
            team_id: name
            for team_id, name in (
                (_text(row.get("team1_id")), _text(row.get("team1_name"))),
                (_text(row.get("team2_id")), _text(row.get("team2_name"))),
            )
            if team_id and name
        }
        game = GameMetadata(
            game_id=game_id,
            session_id=session_id,
            session_valid=session_valid,
            finished=finished,
            team_ids=team_ids,
            patch=_text(row.get("patch")),
            team_sides=team_sides,
            game_number=_positive_int(row.get("game_number")),
            started_at=_text(row.get("started_at")),
            team_names=team_names,
        )
        candidate.games.append(game)
        if not session_id:
            candidate.reasons.append("missing_session_metadata")
        if finished is None or session_valid is None:
            candidate.reasons.append("session_validity_unresolved")
        if not team_ids:
            candidate.reasons.append("team_identity_unresolved")

    for candidate in candidates.values():
        if not candidate.games:
            candidate.reasons.append("game_metadata_missing")
        elif len(candidate.sessions) > 1:
            candidate.reasons.append("multiple_metadata_sessions")
        if any(game.session_valid is False for game in candidate.games):
            candidate.source_status = "invalid_session"
        elif len(candidate.sessions) > 1:
            candidate.source_status = "multiple_sessions"
        elif candidate.valid_single_session:
            candidate.source_status = "valid_single_session"
        else:
            candidate.source_status = "unresolved"

    lol_character_rows: list[dict[str, str]] = []
    for row in character_rows:
        title = _text(row.get("title"))
        if title == "val":
            continue
        if title != "lol":
            issues.append("character_title_unresolved")
            continue
        lol_character_rows.append(row)

    row_counts["characters"] = len(lol_character_rows)
    character_names: dict[str, str] = {}
    for row in lol_character_rows:
        character_id = _text(row.get("character_id"))
        name = _text(row.get("name"))
        if not character_id or not name:
            issues.append("character_reference_incomplete")
            continue
        if character_id in character_names:
            issues.append("duplicate_character_reference")
        else:
            character_names[character_id] = name

    return MetadataInventory(
        candidates=candidates,
        character_names=character_names,
        metadata_digests={
            "lol/series.csv": series_digest,
            "meta/games.csv": games_digest,
            "meta/characters.csv": characters_digest,
        },
        row_counts=row_counts,
        issues=sorted(set(issues)),
    )


def select_candidates(
    inventory: MetadataInventory,
    *,
    max_series: int,
    explicit_ids: list[str] | None = None,
    edge_case: str | None = None,
    team_id: str | None = None,
) -> list[SeriesCandidate]:
    if not 1 <= max_series <= 5:
        raise UtilityError("invalid_series_limit", "The selected series limit must be between one and five.")
    if explicit_ids:
        if len(explicit_ids) > max_series or len(set(explicit_ids)) != len(explicit_ids):
            raise UtilityError("invalid_series_selection", "Explicit series selection is duplicated or exceeds the configured limit.")
        selected = []
        for series_id in explicit_ids:
            if not SERIES_ID_PATTERN.fullmatch(series_id):
                raise UtilityError("invalid_series_selection", "An explicit series selection has an invalid format.")
            candidate = inventory.candidates.get(series_id)
            if candidate is None:
                raise UtilityError("series_not_in_metadata", "An explicitly selected series is not present in the metadata index.")
            if team_id and not all(team_id in game.team_ids for game in candidate.games):
                raise UtilityError("team_filter_not_in_metadata", "An explicitly selected series does not consistently contain the requested team.")
            selected.append(candidate)
    else:
        selected = [
            candidate
            for candidate in sorted(inventory.candidates.values(), key=lambda item: item.series_id)
            if candidate.valid_single_session
            and (not team_id or all(team_id in game.team_ids for game in candidate.games))
        ][:max_series]

    if edge_case:
        if len(selected) >= 5:
            raise UtilityError("edge_case_exceeds_limit", "The edge-case sample would exceed the five-series safety limit.")
        if edge_case == "invalid":
            choices = [candidate for candidate in inventory.candidates.values() if candidate.source_status == "invalid_session"]
        elif edge_case == "multi-session":
            choices = [candidate for candidate in inventory.candidates.values() if candidate.source_status == "multiple_sessions"]
        else:
            raise UtilityError("invalid_edge_case", "Select a supported metadata edge-case category.")
        choices.sort(key=lambda item: item.series_id)
        if team_id:
            choices = [item for item in choices if item.games and all(team_id in game.team_ids for game in item.games)]
        choice = next((item for item in choices if item not in selected), None)
        if choice is None:
            raise UtilityError("edge_case_unavailable", "No metadata candidate matches the requested edge-case category.")
        selected.append(choice)

    if not selected:
        raise UtilityError("no_series_selected", "No eligible series was selected from the metadata inventory.")
    return selected