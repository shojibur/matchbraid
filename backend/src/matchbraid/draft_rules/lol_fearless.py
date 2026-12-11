"""Deterministic Fearless Draft planning rules for the FST 2025 profile.

This module is intentionally small and game-specific. It has no GRID, DuckDB, AI, or persistence
dependency. It models coach-authored planning state only; it does not calculate historical
performance, proficiency, win probability, or strategic effectiveness.
"""

from __future__ import annotations

import hashlib
from collections.abc import Iterable
from dataclasses import dataclass, replace
from enum import StrEnum

SUPPORTED_RULES_PROFILE_ID = "lol-fst-2025-fearless-v1"
RULES_SOURCE_TITLE = "FST 2025 Primer — Fearless Draft"
RULES_SOURCE_URL = "https://lolesports.com/en-AU/news/fst-2025-primer"
RULES_RULEBOOK_URL = (
    "https://cmsassets.rgpub.io/sanity/files/dsfx7636/news/1696c93dc7040eba9f6194668d3402dcb8b74dca.pdf"
)
STANDARD_BANS_PER_TEAM = 5
PICK_COUNT_PER_TEAM = 5
SUPPORTED_BEST_OF = (1, 3, 5)


class GameStatus(StrEnum):
    HYPOTHETICAL = "hypothetical"
    COMPLETED = "completed"


class ActionKind(StrEnum):
    PICK = "pick"
    BAN = "ban"


class Role(StrEnum):
    TOP = "top"
    JUNGLE = "jungle"
    MIDDLE = "middle"
    BOTTOM = "bottom"
    SUPPORT = "support"


@dataclass(frozen=True)
class FearlessRulesProfile:
    profile_id: str
    name: str
    source_title: str
    source_url: str
    applicability: str
    standard_bans_per_team: int
    picks_per_team: int


FST_2025_FEARLESS = FearlessRulesProfile(
    profile_id=SUPPORTED_RULES_PROFILE_ID,
    name="FST 2025 Fearless Draft",
    source_title=RULES_SOURCE_TITLE,
    source_url=RULES_SOURCE_URL,
    applicability="2025 First Stand Tournament only; not a universal tournament profile",
    standard_bans_per_team=STANDARD_BANS_PER_TEAM,
    picks_per_team=PICK_COUNT_PER_TEAM,
)


@dataclass(frozen=True)
class RuleIssue:
    code: str
    message: str
    game_id: str | None = None
    team_id: str | None = None
    champion_id: str | None = None
    projected: bool = False


class DraftRuleError(ValueError):
    def __init__(self, issues: tuple[RuleIssue, ...]) -> None:
        self.issues = issues
        super().__init__(issues[0].code if issues else "draft_rule_violation")


@dataclass(frozen=True)
class ChampionPool:
    team_id: str
    role: Role
    champion_ids: tuple[str, ...]
    source: str = "coach_authored"


@dataclass(frozen=True)
class DraftSelection:
    selection_id: str
    team_id: str
    action: ActionKind
    champion_id: str
    role: Role | None = None


@dataclass(frozen=True)
class PlannedGame:
    game_id: str
    game_number: int
    status: GameStatus
    blue_team_id: str
    red_team_id: str
    selections: tuple[DraftSelection, ...] = ()

    @property
    def team_ids(self) -> frozenset[str]:
        return frozenset((self.blue_team_id, self.red_team_id))


@dataclass(frozen=True)
class DraftPlan:
    session_id: str
    best_of: int
    team_ids: tuple[str, str]
    champion_ids: frozenset[str]
    games: tuple[PlannedGame, ...]
    pools: tuple[ChampionPool, ...] = ()
    rules_profile_id: str = SUPPORTED_RULES_PROFILE_ID


@dataclass(frozen=True)
class PoolAvailability:
    team_id: str
    role: Role
    champion_ids: tuple[str, ...]
    remaining_champion_ids: tuple[str, ...]
    depleted: bool
    source: str


@dataclass(frozen=True)
class GameAvailability:
    game_id: str
    game_number: int
    confirmed_fearless_champion_ids: tuple[str, ...]
    projected_fearless_champion_ids: tuple[str, ...]
    unavailable_champion_ids: tuple[str, ...]
    available_champion_ids: tuple[str, ...]
    pools: tuple[PoolAvailability, ...]


@dataclass(frozen=True)
class DraftPlanAssessment:
    valid: bool
    issues: tuple[RuleIssue, ...]
    games: tuple[GameAvailability, ...]


def _issue(
    code: str,
    message: str,
    *,
    game_id: str | None = None,
    team_id: str | None = None,
    champion_id: str | None = None,
    projected: bool = False,
) -> RuleIssue:
    return RuleIssue(code, message, game_id, team_id, champion_id, projected)


def _unique(values: Iterable[str]) -> tuple[str, ...]:
    return tuple(sorted(set(values)))


def _game_by_id(plan: DraftPlan, game_id: str) -> tuple[int, PlannedGame]:
    for index, game in enumerate(plan.games):
        if game.game_id == game_id:
            return index, game
    raise DraftRuleError((_issue("game_not_found", "The requested game is not in this plan.", game_id=game_id),))


def create_plan(
    *,
    session_id: str,
    best_of: int,
    team_ids: tuple[str, str],
    champion_ids: Iterable[str],
    pools: Iterable[ChampionPool] = (),
) -> DraftPlan:
    issues: list[RuleIssue] = []
    if best_of not in SUPPORTED_BEST_OF:
        issues.append(_issue("unsupported_best_of", "Supported planning formats are Bo1, Bo3, and Bo5."))
    if len(set(team_ids)) != 2 or any(not team_id.strip() for team_id in team_ids):
        issues.append(_issue("invalid_team_pairing", "A plan requires two distinct teams."))
    catalog = frozenset(champion_ids)
    if not catalog:
        issues.append(_issue("empty_champion_catalog", "A plan requires at least one champion."))
    if issues:
        raise DraftRuleError(tuple(issues))
    games = tuple(
        PlannedGame(
            game_id=f"game-{number}",
            game_number=number,
            status=GameStatus.HYPOTHETICAL,
            blue_team_id=team_ids[0],
            red_team_id=team_ids[1],
        )
        for number in range(1, best_of + 1)
    )
    plan = DraftPlan(
        session_id=session_id,
        best_of=best_of,
        team_ids=team_ids,
        champion_ids=catalog,
        games=games,
    )
    return set_coach_pools(plan, pools)


def set_coach_pools(plan: DraftPlan, pools: Iterable[ChampionPool]) -> DraftPlan:
    normalized: list[ChampionPool] = []
    issues: list[RuleIssue] = []
    seen: set[tuple[str, Role]] = set()
    for pool in pools:
        key = (pool.team_id, pool.role)
        if pool.team_id not in plan.team_ids:
            issues.append(
                _issue("pool_team_not_in_plan", "A coach pool names a team outside this plan.", team_id=pool.team_id)
            )
            continue
        if key in seen:
            issues.append(
                _issue(
                    "duplicate_team_role_pool", "A team and role can have only one coach pool.", team_id=pool.team_id
                )
            )
            continue
        seen.add(key)
        champion_ids = _unique(pool.champion_ids)
        unknown = set(champion_ids) - plan.champion_ids
        if unknown:
            issues.append(
                _issue(
                    "pool_champion_not_in_catalog",
                    "A coach pool references a champion outside the loaded catalog.",
                    team_id=pool.team_id,
                    champion_id=sorted(unknown)[0],
                )
            )
        normalized.append(
            ChampionPool(
                team_id=pool.team_id,
                role=pool.role,
                champion_ids=champion_ids,
                source="coach_authored",
            )
        )
    if issues:
        raise DraftRuleError(tuple(issues))
    return replace(plan, pools=tuple(sorted(normalized, key=lambda pool: (pool.team_id, pool.role.value))))


def fearless_locks(plan: DraftPlan, game_index: int) -> tuple[frozenset[str], frozenset[str]]:
    confirmed: set[str] = set()
    projected: set[str] = set()
    for game in plan.games[:game_index]:
        target = confirmed if game.status == GameStatus.COMPLETED else projected
        target.update(selection.champion_id for selection in game.selections if selection.action == ActionKind.PICK)
    projected.difference_update(confirmed)
    return frozenset(confirmed), frozenset(projected)


def availability_for_game(plan: DraftPlan, game_index: int) -> GameAvailability:
    game = plan.games[game_index]
    confirmed, projected = fearless_locks(plan, game_index)
    used_this_game = frozenset(selection.champion_id for selection in game.selections)
    unavailable = confirmed | projected | used_this_game
    available = plan.champion_ids - unavailable
    pool_rows: list[PoolAvailability] = []
    for pool in plan.pools:
        remaining = tuple(champion for champion in pool.champion_ids if champion not in unavailable)
        pool_rows.append(
            PoolAvailability(
                team_id=pool.team_id,
                role=pool.role,
                champion_ids=pool.champion_ids,
                remaining_champion_ids=remaining,
                depleted=not remaining,
                source="coach_authored",
            )
        )
    return GameAvailability(
        game_id=game.game_id,
        game_number=game.game_number,
        confirmed_fearless_champion_ids=tuple(sorted(confirmed)),
        projected_fearless_champion_ids=tuple(sorted(projected)),
        unavailable_champion_ids=tuple(sorted(unavailable)),
        available_champion_ids=tuple(sorted(available)),
        pools=tuple(pool_rows),
    )


def assess_plan(plan: DraftPlan) -> DraftPlanAssessment:
    issues: list[RuleIssue] = []
    if plan.rules_profile_id != SUPPORTED_RULES_PROFILE_ID:
        issues.append(_issue("unsupported_rules_profile", "The selected rules profile is not supported."))
    if plan.best_of not in SUPPORTED_BEST_OF or len(plan.games) != plan.best_of:
        issues.append(_issue("invalid_series_length", "The plan does not contain the configured number of games."))
    if tuple(game.game_number for game in plan.games) != tuple(range(1, plan.best_of + 1)):
        issues.append(_issue("invalid_game_order", "Games must be ordered consecutively from Game 1."))

    for index, game in enumerate(plan.games):
        if game.team_ids != frozenset(plan.team_ids) or game.blue_team_id == game.red_team_id:
            issues.append(
                _issue(
                    "invalid_game_participants",
                    "Each game must use the plan's two distinct teams.",
                    game_id=game.game_id,
                )
            )
        confirmed, projected = fearless_locks(plan, index)
        seen_champions: set[str] = set()
        seen_selection_ids: set[str] = set()
        counts = {team_id: {ActionKind.PICK: 0, ActionKind.BAN: 0} for team_id in plan.team_ids}
        for selection in game.selections:
            if selection.team_id not in game.team_ids:
                issues.append(
                    _issue(
                        "selection_team_not_in_game",
                        "A selection names a team outside this game.",
                        game_id=game.game_id,
                        team_id=selection.team_id,
                    )
                )
                continue
            counts[selection.team_id][selection.action] += 1
            if selection.selection_id in seen_selection_ids:
                issues.append(
                    _issue(
                        "duplicate_selection_identity",
                        "Selection IDs must be unique within a game.",
                        game_id=game.game_id,
                        team_id=selection.team_id,
                    )
                )
            seen_selection_ids.add(selection.selection_id)
            if selection.champion_id not in plan.champion_ids:
                issues.append(
                    _issue(
                        "champion_not_in_catalog",
                        "A selection references a champion outside the loaded catalog.",
                        game_id=game.game_id,
                        team_id=selection.team_id,
                        champion_id=selection.champion_id,
                    )
                )
            if selection.action == ActionKind.BAN and selection.role is not None:
                issues.append(
                    _issue(
                        "ban_role_not_allowed",
                        "Standard bans do not carry a role assignment.",
                        game_id=game.game_id,
                        team_id=selection.team_id,
                        champion_id=selection.champion_id,
                    )
                )
            if selection.champion_id in seen_champions:
                issues.append(
                    _issue(
                        "duplicate_champion_in_game",
                        "A champion cannot be selected more than once in the same game.",
                        game_id=game.game_id,
                        team_id=selection.team_id,
                        champion_id=selection.champion_id,
                    )
                )
            seen_champions.add(selection.champion_id)
            if selection.champion_id in confirmed:
                issues.append(
                    _issue(
                        "fearless_champion_unavailable",
                        "This champion was used in a completed earlier game and is locked for both teams.",
                        game_id=game.game_id,
                        team_id=selection.team_id,
                        champion_id=selection.champion_id,
                    )
                )
            elif selection.champion_id in projected:
                issues.append(
                    _issue(
                        "projected_fearless_champion_unavailable",
                        "This champion is projected as a Fearless lock from an earlier hypothetical game.",
                        game_id=game.game_id,
                        team_id=selection.team_id,
                        champion_id=selection.champion_id,
                        projected=True,
                    )
                )
        for team_id, team_counts in counts.items():
            if team_counts[ActionKind.PICK] > PICK_COUNT_PER_TEAM:
                issues.append(
                    _issue(
                        "too_many_picks",
                        "A team cannot lock more than five picks in one game.",
                        game_id=game.game_id,
                        team_id=team_id,
                    )
                )
            if team_counts[ActionKind.BAN] > STANDARD_BANS_PER_TEAM:
                issues.append(
                    _issue(
                        "too_many_standard_bans",
                        "A team cannot lock more than five standard bans in one game.",
                        game_id=game.game_id,
                        team_id=team_id,
                    )
                )
            if game.status == GameStatus.COMPLETED and (
                team_counts[ActionKind.PICK] != PICK_COUNT_PER_TEAM
                or team_counts[ActionKind.BAN] != STANDARD_BANS_PER_TEAM
            ):
                issues.append(
                    _issue(
                        "completed_game_incomplete",
                        "A completed game requires five picks and five standard bans per team.",
                        game_id=game.game_id,
                        team_id=team_id,
                    )
                )

    games = tuple(availability_for_game(plan, index) for index in range(len(plan.games)))
    ordered = tuple(
        sorted(
            issues,
            key=lambda issue: (
                issue.game_id or "",
                issue.code,
                issue.team_id or "",
                issue.champion_id or "",
                issue.message,
            ),
        )
    )
    return DraftPlanAssessment(valid=not ordered, issues=ordered, games=games)


def add_selection(
    plan: DraftPlan,
    *,
    game_id: str,
    team_id: str,
    action: ActionKind,
    champion_id: str,
    role: Role | None = None,
) -> DraftPlan:
    index, game = _game_by_id(plan, game_id)
    if game.status == GameStatus.COMPLETED:
        raise DraftRuleError((_issue("completed_game_locked", "Completed games are immutable.", game_id=game_id),))
    if team_id not in game.team_ids:
        raise DraftRuleError(
            (
                _issue(
                    "selection_team_not_in_game", "The team is not part of this game.", game_id=game_id, team_id=team_id
                ),
            )
        )
    if champion_id not in plan.champion_ids:
        raise DraftRuleError(
            (
                _issue(
                    "champion_not_in_catalog",
                    "The champion is outside the loaded catalog.",
                    game_id=game_id,
                    team_id=team_id,
                    champion_id=champion_id,
                ),
            )
        )
    if action == ActionKind.BAN and role is not None:
        raise DraftRuleError(
            (
                _issue(
                    "ban_role_not_allowed",
                    "Standard bans do not carry a role assignment.",
                    game_id=game_id,
                    team_id=team_id,
                    champion_id=champion_id,
                ),
            )
        )
    confirmed, projected = fearless_locks(plan, index)
    if champion_id in confirmed:
        raise DraftRuleError(
            (
                _issue(
                    "fearless_champion_unavailable",
                    "This champion is locked by a completed earlier game.",
                    game_id=game_id,
                    team_id=team_id,
                    champion_id=champion_id,
                ),
            )
        )
    if champion_id in projected:
        raise DraftRuleError(
            (
                _issue(
                    "projected_fearless_champion_unavailable",
                    "This champion is projected as locked by an earlier hypothetical game.",
                    game_id=game_id,
                    team_id=team_id,
                    champion_id=champion_id,
                    projected=True,
                ),
            )
        )
    if any(selection.champion_id == champion_id for selection in game.selections):
        raise DraftRuleError(
            (
                _issue(
                    "duplicate_champion_in_game",
                    "The champion is already selected in this game.",
                    game_id=game_id,
                    team_id=team_id,
                    champion_id=champion_id,
                ),
            )
        )
    team_action_count = sum(
        1 for selection in game.selections if selection.team_id == team_id and selection.action == action
    )
    limit = PICK_COUNT_PER_TEAM if action == ActionKind.PICK else STANDARD_BANS_PER_TEAM
    if team_action_count >= limit:
        code = "too_many_picks" if action == ActionKind.PICK else "too_many_standard_bans"
        raise DraftRuleError(
            (
                _issue(
                    code, "The team has reached its selection limit for this action.", game_id=game_id, team_id=team_id
                ),
            )
        )
    existing_ids = {selection.selection_id for selection in game.selections}
    suffix = len(game.selections) + 1
    while True:
        seed = f"{game_id}|{team_id}|{action.value}|{champion_id}|{suffix}"
        selection_id = f"sel-{hashlib.sha256(seed.encode('utf-8')).hexdigest()[:20]}"
        if selection_id not in existing_ids:
            break
        suffix += 1
    selection = DraftSelection(
        selection_id=selection_id,
        team_id=team_id,
        action=action,
        champion_id=champion_id,
        role=role,
    )
    games = list(plan.games)
    games[index] = replace(game, selections=(*game.selections, selection))
    return replace(plan, games=tuple(games))


def remove_selection(plan: DraftPlan, *, game_id: str, selection_id: str) -> DraftPlan:
    index, game = _game_by_id(plan, game_id)
    if game.status == GameStatus.COMPLETED:
        raise DraftRuleError((_issue("completed_game_locked", "Completed games are immutable.", game_id=game_id),))
    remaining = tuple(selection for selection in game.selections if selection.selection_id != selection_id)
    if len(remaining) == len(game.selections):
        raise DraftRuleError(
            (_issue("selection_not_found", "The requested selection is not in this game.", game_id=game_id),)
        )
    games = list(plan.games)
    games[index] = replace(game, selections=remaining)
    return replace(plan, games=tuple(games))


def clear_game(plan: DraftPlan, *, game_id: str) -> DraftPlan:
    index, game = _game_by_id(plan, game_id)
    if game.status == GameStatus.COMPLETED:
        raise DraftRuleError((_issue("completed_game_locked", "Completed games are immutable.", game_id=game_id),))
    games = list(plan.games)
    games[index] = replace(game, selections=())
    return replace(plan, games=tuple(games))


def mark_game_completed(plan: DraftPlan, *, game_id: str) -> DraftPlan:
    index, game = _game_by_id(plan, game_id)
    if game.status == GameStatus.COMPLETED:
        return plan
    if any(previous.status != GameStatus.COMPLETED for previous in plan.games[:index]):
        raise DraftRuleError(
            (
                _issue(
                    "prior_game_not_completed",
                    "Complete earlier games before completing this one.",
                    game_id=game_id,
                ),
            )
        )
    assessment = assess_plan(plan)
    game_issues = tuple(issue for issue in assessment.issues if issue.game_id == game_id)
    if game_issues:
        raise DraftRuleError(game_issues)
    for team_id in game.team_ids:
        picks = sum(
            1 for selection in game.selections if selection.team_id == team_id and selection.action == ActionKind.PICK
        )
        bans = sum(
            1 for selection in game.selections if selection.team_id == team_id and selection.action == ActionKind.BAN
        )
        if picks != PICK_COUNT_PER_TEAM or bans != STANDARD_BANS_PER_TEAM:
            raise DraftRuleError(
                (
                    _issue(
                        "completed_game_incomplete",
                        "A completed game requires five picks and five standard bans per team.",
                        game_id=game_id,
                        team_id=team_id,
                    ),
                )
            )
    games = list(plan.games)
    games[index] = replace(game, status=GameStatus.COMPLETED)
    return replace(plan, games=tuple(games))


def reopen_latest_completed_game(plan: DraftPlan) -> DraftPlan:
    completed_indexes = [index for index, game in enumerate(plan.games) if game.status == GameStatus.COMPLETED]
    if not completed_indexes:
        raise DraftRuleError((_issue("no_completed_game", "There is no completed game to reopen."),))
    index = completed_indexes[-1]
    if any(game.status == GameStatus.COMPLETED for game in plan.games[index + 1 :]):
        raise DraftRuleError(
            (
                _issue(
                    "later_completed_game_exists",
                    "Only the latest completed game can be reopened.",
                    game_id=plan.games[index].game_id,
                ),
            )
        )
    games = list(plan.games)
    games[index] = replace(games[index], status=GameStatus.HYPOTHETICAL)
    return replace(plan, games=tuple(games))


def reset_plan(plan: DraftPlan) -> DraftPlan:
    return replace(
        plan,
        games=tuple(
            PlannedGame(
                game_id=game.game_id,
                game_number=game.game_number,
                status=GameStatus.HYPOTHETICAL,
                blue_team_id=game.blue_team_id,
                red_team_id=game.red_team_id,
            )
            for game in plan.games
        ),
    )
