"""Independently authored synthetic League of Legends draft dataset (development and tests only).

Every team, champion, patch, series, game, and draft action below is fictional and was written by
hand for MatchBraid. Nothing is copied or transformed from GRID data, and nothing describes the
historical performance of any real team. Deliberately defective games exercise the eligibility
policy in `lol_draft.py`. A future GRID source adapter must produce the same normalized records
from authorized local data; it must not import or extend this module.
"""

from __future__ import annotations

from matchbraid.analytics.lol_draft import Champion, DraftAction, DraftDataset, Game, RosterEntry, Team

DATASET_ID = "synthetic-lol-draft"
DATASET_VERSION = "synthetic-lol-draft-v1"
_SOURCE = "synthetic://lol-draft/v1"

_TEAMS = (
    ("syn-aurora", "Aurora (synthetic)"),
    ("syn-basalt", "Basalt (synthetic)"),
    ("syn-cobalt", "Cobalt (synthetic)"),
    ("syn-dune", "Dune (synthetic)"),
    ("syn-ember", "Ember (synthetic)"),
)
UNLISTED_TEAM = "syn-unlisted"  # referenced by one game, deliberately absent from the team catalog
UNLISTED_CHAMPION = "syn-ch-99"  # referenced by one action, deliberately absent from the catalog

_CHAMPION_NAMES = (
    "Aegis", "Bramble", "Cinder", "Drift", "Echo", "Flint", "Gale", "Haze",
    "Ion", "Jade", "Kestrel", "Lumen", "Mire", "Nova", "Onyx", "Pyre",
    "Quill", "Rune", "Sable", "Thorn", "Umbra", "Vex", "Wisp", "Yarrow",
)  # fmt: skip


def champion_id(number: int) -> str:
    return f"syn-ch-{number:02d}"


# (game_id, series_id, game_number, patch, played_on, session_valid, finished, blue, red,
#  blue_picks, red_picks, blue_bans, red_bans). Champion numbers refer to `_CHAMPION_NAMES`.
_GameRow = tuple[
    str, str, int, str, str, bool, bool, str, str, tuple[int, ...], tuple[int, ...], tuple[int, ...], tuple[int, ...]
]
_GAMES: tuple[_GameRow, ...] = (
    # Eligible games.
    ("syn-g01", "syn-s01", 1, "syn-1.1", "2026-01-05", True, True, "syn-aurora", "syn-basalt",
     (1, 2, 3, 4, 5), (6, 7, 8, 9, 10), (14, 15, 16), (11, 12, 13)),
    ("syn-g02", "syn-s01", 2, "syn-1.1", "2026-01-05", True, True, "syn-basalt", "syn-aurora",
     (6, 7, 11, 12, 17), (3, 4, 5, 13, 19), (1, 2, 18), (14, 15, 20)),
    ("syn-g03", "syn-s02", 1, "syn-1.2", "2026-01-19", True, True, "syn-aurora", "syn-cobalt",
     (1, 3, 4, 21, 22), (6, 8, 9, 10, 11), (14, 16, 23), (2, 5, 24)),
    ("syn-g04", "syn-s02", 2, "syn-1.2", "2026-01-19", True, True, "syn-cobalt", "syn-aurora",
     (6, 7, 9, 12, 13), (2, 4, 5, 21, 18), (1, 3, 17), (14, 15, 16)),
    ("syn-g05", "syn-s03", 1, "syn-1.2", "2026-01-21", True, True, "syn-basalt", "syn-cobalt",
     (1, 2, 6, 7, 8), (3, 4, 5, 12, 13), (9, 10, 11), (14, 15, 16)),
    ("syn-g06", "syn-s04", 1, "syn-1.3", "2026-02-02", True, True, "syn-dune", "syn-ember",
     (1, 2, 3, 4, 5), (11, 12, 13, 14, 15), (6, 7, 8, 9, 10), (16, 17, 18, 19, 20)),
    ("syn-g07", "syn-s04", 2, "syn-1.3", "2026-02-02", True, True, "syn-ember", "syn-dune",
     (11, 12, 16, 17, 18), (4, 5, 6, 7, 8), (1, 2, 3), (13, 14, 15)),
    ("syn-g08", "syn-s05", 1, "syn-1.3", "2026-02-09", True, True, "syn-aurora", "syn-dune",
     (1, 2, 4, 22, 23), (3, 5, 6, 7, 8), (14, 15, 16, 17, 18), (9, 10)),
    # Excluded: invalid session.
    ("syn-g09", "syn-s05", 2, "syn-1.3", "2026-02-09", False, True, "syn-aurora", "syn-dune",
     (1, 2, 3, 4, 5), (6, 7, 8, 9, 10), (14, 15, 16), (11, 12, 13)),
    # Excluded: game not finished (draft also stops early).
    ("syn-g10", "syn-s06", 1, "syn-1.1", "2026-01-07", True, False, "syn-aurora", "syn-ember",
     (1, 2), (6,), (14, 15), (11,)),
    # Excluded: finished, but the draft is incomplete (aurora has four picks).
    ("syn-g11", "syn-s06", 2, "syn-1.1", "2026-01-07", True, True, "syn-aurora", "syn-ember",
     (1, 2, 3, 4), (6, 7, 8, 9, 10), (14, 15, 16), (11, 12, 13)),
    # Excluded: conflicting duplicate action record (added below).
    ("syn-g12", "syn-s07", 1, "syn-1.2", "2026-01-26", True, True, "syn-basalt", "syn-aurora",
     (1, 2, 3, 6, 7), (9, 10, 11, 12, 13), (4,), (14,)),
    # Eligible: one identical duplicate action record (added below) is collapsed, not counted twice.
    ("syn-g13", "syn-s07", 2, "syn-1.2", "2026-01-26", True, True, "syn-basalt", "syn-aurora",
     (1, 2, 3, 6, 7), (9, 10, 11, 12, 13), (4, 5, 8), (14, 15, 16, 17)),
    # Excluded: an action references a champion missing from the catalog (added below).
    ("syn-g14", "syn-s08", 1, "syn-1.3", "2026-02-16", True, True, "syn-cobalt", "syn-aurora",
     (6, 7, 8, 9), (1, 2, 3, 4, 5), (10, 11), (14, 15)),
    # Excluded: one participant is missing from the team catalog.
    ("syn-g15", "syn-s08", 2, "syn-1.3", "2026-02-16", True, True, "syn-cobalt", UNLISTED_TEAM,
     (1, 2, 3, 4, 5), (6, 7, 8, 9, 10), (14,), (15,)),
    # Excluded: an action is attributed to a team that did not play the game (added below).
    ("syn-g16", "syn-s09", 1, "syn-1.2", "2026-01-28", True, True, "syn-cobalt", "syn-dune",
     (1, 2, 3, 4, 5), (6, 7, 8, 9, 10), (14,), (15,)),
    # Excluded: the same champion is picked by both teams.
    ("syn-g17", "syn-s09", 2, "syn-1.2", "2026-01-28", True, True, "syn-dune", "syn-cobalt",
     (1, 2, 3, 4, 5), (1, 6, 7, 8, 9), (14,), (15,)),
)  # fmt: skip

# Extra raw action records appended after the standard draft of a game: (game_id, sequence,
# team_id, action_type, champion_id). Reusing a sequence reuses the action identifier.
_EXTRA_ACTIONS: tuple[tuple[str, int, str, str, str], ...] = (
    ("syn-g12", 1, "syn-basalt", "ban", champion_id(5)),  # same action id as basalt's ban, other champion
    ("syn-g13", 1, "syn-basalt", "ban", champion_id(4)),  # identical repeat of basalt's first ban
    ("syn-g14", 30, "syn-cobalt", "pick", UNLISTED_CHAMPION),
    ("syn-g16", 30, "syn-aurora", "ban", champion_id(24)),
)


def _standard_actions(row: _GameRow) -> list[DraftAction]:
    game_id, *_rest = row
    blue, red = row[7], row[8]
    blue_picks, red_picks, blue_bans, red_bans = row[9], row[10], row[11], row[12]
    ordered: list[tuple[str, str, int]] = [
        *((blue, "ban", number) for number in blue_bans),
        *((red, "ban", number) for number in red_bans),
        *((blue, "pick", number) for number in blue_picks),
        *((red, "pick", number) for number in red_picks),
    ]
    return [
        _action(game_id, sequence, team_id, action_type, champion_id(number))
        for sequence, (team_id, action_type, number) in enumerate(ordered, start=1)
    ]


def _action(game_id: str, sequence: int, team_id: str, action_type: str, champion: str) -> DraftAction:
    action_id = f"{game_id}:a{sequence:02d}"
    return DraftAction(
        action_id=action_id,
        game_id=game_id,
        sequence=sequence,
        team_id=team_id,
        action_type="pick" if action_type == "pick" else "ban",
        champion_id=champion,
        source_ref=f"{_SOURCE}/actions/{action_id}",
    )


def load() -> DraftDataset:
    games = tuple(
        Game(
            game_id=row[0],
            series_id=row[1],
            game_number=row[2],
            patch=row[3],
            played_on=row[4],
            session_valid=row[5],
            finished=row[6],
            blue_team_id=row[7],
            red_team_id=row[8],
            source_ref=f"{_SOURCE}/games/{row[0]}",
            session_id=f"{row[0]}:session",
            winner_team_id=row[7],
            participant_team_ids=(row[7], row[8]),
        )
        for row in _GAMES
    )
    actions = [action for row in _GAMES for action in _standard_actions(row)]
    actions.extend(_action(*extra) for extra in _EXTRA_ACTIONS)
    team_ids = {team_id for team_id, _ in _TEAMS}
    champion_ids = {champion_id(number) for number in range(1, len(_CHAMPION_NAMES) + 1)}
    roster_entries = []
    for row in _GAMES:
        game_id, blue, red = row[0], row[7], row[8]
        for team_id, picks in ((blue, row[9]), (red, row[10])):
            if team_id not in team_ids:
                continue
            for slot, number in enumerate(picks, start=1):
                champion = champion_id(number)
                if champion not in champion_ids:
                    continue
                roster_entries.append(
                    RosterEntry(
                        game_id=game_id,
                        team_id=team_id,
                        player_id=f"synthetic-player:{team_id}:{slot}",
                        champion_id=champion,
                        source_ref=f"{_SOURCE}/roster/{game_id}/{team_id}/{slot}",
                    )
                )
    return DraftDataset(
        dataset_id=DATASET_ID,
        dataset_version=DATASET_VERSION,
        synthetic=True,
        teams=tuple(Team(team_id=team_id, name=name) for team_id, name in _TEAMS),
        champions=tuple(
            Champion(champion_id=champion_id(number), name=f"{name} (synthetic)")
            for number, name in enumerate(_CHAMPION_NAMES, start=1)
        ),
        games=games,
        actions=tuple(actions),
        roster_entries=tuple(roster_entries),
    )
