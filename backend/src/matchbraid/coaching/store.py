"""SQLite persistence for coach-led Decision Drills and the Strategy Playbook."""

from __future__ import annotations

import json
import uuid
from datetime import UTC, datetime
from typing import Any, cast

from sqlalchemy import (
    Column,
    Engine,
    ForeignKey,
    Integer,
    MetaData,
    String,
    Table,
    Text,
    and_,
    delete,
    insert,
    select,
    update,
)

from matchbraid.coaching.models import (
    Drill,
    DrillAttempt,
    DrillCreateRequest,
    DrillEvent,
    DrillReveal,
    DrillSourceKind,
    DrillSourceType,
    DrillSummary,
    DrillUpdateRequest,
    DrillWorkspaceLink,
    MapAnnotation,
    Strategy,
    StrategyAlternative,
    StrategyCreateRequest,
    StrategyDrillLink,
    StrategyFindingLink,
    StrategySummary,
    StrategyUpdateRequest,
    StrategyWorkspaceLink,
)
from matchbraid.preparation.models import SavedFinding
from matchbraid.registries import DataMode, GameId
from matchbraid.workspaces.spec import canonical_json
from matchbraid.workspaces.store import WorkspaceNotFoundError, WorkspaceStore

metadata = MetaData()

decision_drills = Table(
    "decision_drills",
    metadata,
    Column("id", String(32), primary_key=True),
    Column("data_mode", String(16), nullable=False, server_default="synthetic"),
    Column("game", String(16), nullable=False),
    Column("title", String(120), nullable=False),
    Column("source_kind", String(32), nullable=False),
    Column("source_type", String(32), nullable=False),
    Column("source_id", String(160), nullable=False),
    Column("source_label", String(160), nullable=False),
    Column("source_version", String(160), nullable=False),
    Column("source_snapshot_json", Text, nullable=False),
    Column("decision_index", Integer, nullable=False),
    Column("visible_context", Text, nullable=False),
    Column("decision_point", Text, nullable=False),
    Column("question", Text, nullable=False),
    Column("responses_json", Text, nullable=False),
    Column("coach_feedback", Text, nullable=False),
    Column("discussion_notes", Text, nullable=False),
    Column("workspace_links_json", Text, nullable=False),
    Column("preparation_ids_json", Text, nullable=False),
    Column("revision", Integer, nullable=False),
    Column("created_at", String(32), nullable=False),
    Column("updated_at", String(32), nullable=False),
)

drill_attempts = Table(
    "drill_attempts",
    metadata,
    Column("id", String(32), primary_key=True),
    Column(
        "drill_id",
        String(32),
        ForeignKey("decision_drills.id", ondelete="CASCADE"),
        nullable=False,
    ),
    Column("participant_name", String(120), nullable=False),
    Column("selected_response_id", String(64), nullable=True),
    Column("response_text", Text, nullable=False),
    Column("created_at", String(32), nullable=False),
)

strategies = Table(
    "strategies",
    metadata,
    Column("id", String(32), primary_key=True),
    Column("data_mode", String(16), nullable=False, server_default="synthetic"),
    Column("game", String(16), nullable=False),
    Column("title", String(120), nullable=False),
    Column("category", String(80), nullable=False),
    Column("description", Text, nullable=False),
    Column("tags_json", Text, nullable=False),
    Column("objectives_json", Text, nullable=False),
    Column("execution_notes", Text, nullable=False),
    Column("alternatives_json", Text, nullable=False),
    Column("workspace_links_json", Text, nullable=False),
    Column("finding_links_json", Text, nullable=False),
    Column("drill_links_json", Text, nullable=False),
    Column("map_annotations_json", Text, nullable=False),
    Column("preparation_ids_json", Text, nullable=False),
    Column("archived", Integer, nullable=False, default=0),
    Column("revision", Integer, nullable=False),
    Column("created_at", String(32), nullable=False),
    Column("updated_at", String(32), nullable=False),
)


class DrillNotFoundError(Exception):
    pass


class StrategyNotFoundError(Exception):
    pass


class CoachingRevisionConflictError(Exception):
    def __init__(self, current_revision: int) -> None:
        super().__init__("revision conflict")
        self.current_revision = current_revision


class CoachingConflictError(Exception):
    def __init__(self, code: str) -> None:
        super().__init__(code)
        self.code = code


def _now() -> str:
    return datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%S.%fZ")


def _json(value: object) -> str:
    return canonical_json(value)


def _loads(value: object) -> Any:
    return json.loads(str(value))


class CoachingStore:
    def __init__(
        self,
        engine: Engine,
        workspaces: WorkspaceStore,
        *,
        data_mode: DataMode = "synthetic",
    ) -> None:
        self._engine = engine
        self._workspaces = workspaces
        self._data_mode = data_mode

    # --- Decision Drills -------------------------------------------------------------------

    def _attempts(self, drill_id: str, connection: Any) -> list[DrillAttempt]:
        rows = (
            connection.execute(
                select(drill_attempts)
                .where(drill_attempts.c.drill_id == drill_id)
                .order_by(drill_attempts.c.created_at, drill_attempts.c.id)
            )
            .mappings()
            .all()
        )
        return [
            DrillAttempt(
                attempt_id=str(row["id"]),
                participant_name=str(row["participant_name"]),
                selected_response_id=(str(row["selected_response_id"]) if row["selected_response_id"] else None),
                response_text=str(row["response_text"]),
                created_at=datetime.fromisoformat(str(row["created_at"]).replace("Z", "+00:00")),
            )
            for row in rows
        ]

    def _drill_links(self, raw: str) -> list[DrillWorkspaceLink]:
        links: list[DrillWorkspaceLink] = []
        for item in _loads(raw):
            try:
                workspace = self._workspaces.get(str(item["workspace_id"]))
                stale = workspace.revision != int(item["revision"]) or workspace.content_digest != str(
                    item["spec_digest"]
                )
                title = workspace.title
            except WorkspaceNotFoundError:
                stale = True
                title = str(item["title"])
            links.append(
                DrillWorkspaceLink(
                    link_id=str(item["link_id"]),
                    workspace_id=str(item["workspace_id"]),
                    title=title,
                    revision=int(item["revision"]),
                    spec_digest=str(item["spec_digest"]),
                    stale=stale,
                    created_at=datetime.fromisoformat(str(item["created_at"]).replace("Z", "+00:00")),
                )
            )
        return links

    def _drill_from_row(self, row: dict[str, object], connection: Any) -> Drill:
        snapshot = _loads(row["source_snapshot_json"])
        events = [
            DrillEvent.model_validate(item)
            for item in sorted(snapshot["events"], key=lambda item: int(item["sequence"]))
        ]
        decision_index = int(str(row["decision_index"]))
        attempts = self._attempts(str(row["id"]), connection)
        return Drill(
            drill_id=str(row["id"]),
            revision=int(str(row["revision"])),
            data_mode="grid_metadata" if row["data_mode"] == "grid_metadata" else "synthetic",
            game=cast(GameId, str(row["game"])),
            title=str(row["title"]),
            source_kind=cast(DrillSourceKind, str(row["source_kind"])),
            source_type=cast(DrillSourceType, str(row["source_type"])),
            source_id=str(row["source_id"]),
            source_label=str(row["source_label"]),
            source_version=str(row["source_version"]),
            decision_index=decision_index,
            visible_context=str(row["visible_context"]),
            decision_point=str(row["decision_point"]),
            question=str(row["question"]),
            responses=_loads(row["responses_json"]),
            coach_feedback=str(row["coach_feedback"]),
            discussion_notes=str(row["discussion_notes"]),
            visible_events=events[:decision_index],
            reveal_available=len(attempts) > 0,
            attempts=attempts,
            workspace_links=self._drill_links(str(row["workspace_links_json"])),
            preparation_ids=_loads(row["preparation_ids_json"]),
            created_at=datetime.fromisoformat(str(row["created_at"]).replace("Z", "+00:00")),
            updated_at=datetime.fromisoformat(str(row["updated_at"]).replace("Z", "+00:00")),
        )

    def create_drill(
        self,
        request: DrillCreateRequest,
        *,
        source_kind: DrillSourceKind,
        source_type: DrillSourceType,
        source_id: str,
        source_label: str,
        source_version: str,
        events: list[DrillEvent],
    ) -> Drill:
        if request.decision_index > len(events):
            raise CoachingConflictError("decision_index_out_of_range")
        if len({response.response_id for response in request.responses}) != len(request.responses):
            raise CoachingConflictError("duplicate_response_id")
        drill_id = uuid.uuid4().hex
        timestamp = _now()
        snapshot = {
            "source_kind": source_kind,
            "source_type": source_type,
            "source_id": source_id,
            "source_label": source_label,
            "source_version": source_version,
            "events": [event.model_dump(mode="json") for event in events],
        }
        with self._engine.begin() as connection:
            connection.execute(
                insert(decision_drills).values(
                    id=drill_id,
                    data_mode=self._data_mode,
                    game=request.game,
                    title=request.title,
                    source_kind=source_kind,
                    source_type=source_type,
                    source_id=source_id,
                    source_label=source_label,
                    source_version=source_version,
                    source_snapshot_json=_json(snapshot),
                    decision_index=request.decision_index,
                    visible_context=request.visible_context,
                    decision_point=request.decision_point,
                    question=request.question,
                    responses_json=_json([item.model_dump(mode="json") for item in request.responses]),
                    coach_feedback=request.coach_feedback,
                    discussion_notes=request.discussion_notes,
                    workspace_links_json="[]",
                    preparation_ids_json="[]",
                    revision=1,
                    created_at=timestamp,
                    updated_at=timestamp,
                )
            )
        return self.get_drill(drill_id)

    def get_drill(self, drill_id: str) -> Drill:
        with self._engine.connect() as connection:
            row = (
                connection.execute(
                    select(decision_drills).where(
                        and_(
                            decision_drills.c.id == drill_id,
                            decision_drills.c.data_mode == self._data_mode,
                        )
                    )
                )
                .mappings()
                .first()
            )
            if row is None:
                raise DrillNotFoundError
            return self._drill_from_row(dict(row), connection)

    def list_drills(self, *, game: str | None = None) -> list[DrillSummary]:
        statement = select(decision_drills).where(decision_drills.c.data_mode == self._data_mode)
        if game is not None:
            statement = statement.where(decision_drills.c.game == game)
        with self._engine.connect() as connection:
            rows = (
                connection.execute(statement.order_by(decision_drills.c.updated_at.desc(), decision_drills.c.id.desc()))
                .mappings()
                .all()
            )
            return [
                DrillSummary(
                    drill_id=str(row["id"]),
                    revision=int(str(row["revision"])),
                    game=cast(GameId, str(row["game"])),
                    title=str(row["title"]),
                    source_kind=cast(DrillSourceKind, str(row["source_kind"])),
                    source_type=cast(DrillSourceType, str(row["source_type"])),
                    source_label=str(row["source_label"]),
                    attempt_count=len(self._attempts(str(row["id"]), connection)),
                    updated_at=datetime.fromisoformat(str(row["updated_at"]).replace("Z", "+00:00")),
                )
                for row in rows
            ]

    def _check_drill_revision(self, connection: Any, drill_id: str, expected: int) -> dict[str, object]:
        row = (
            connection.execute(
                select(decision_drills).where(
                    and_(
                        decision_drills.c.id == drill_id,
                        decision_drills.c.data_mode == self._data_mode,
                    )
                )
            )
            .mappings()
            .first()
        )
        if row is None:
            raise DrillNotFoundError
        if int(str(row["revision"])) != expected:
            raise CoachingRevisionConflictError(int(str(row["revision"])))
        return dict(row)

    def update_drill(self, drill_id: str, request: DrillUpdateRequest) -> Drill:
        with self._engine.begin() as connection:
            row = self._check_drill_revision(connection, drill_id, request.expected_revision)
            changes = request.model_dump(exclude_none=True, exclude={"expected_revision"})
            if not changes:
                return self._drill_from_row(row, connection)
            if "decision_index" in changes:
                snapshot = _loads(row["source_snapshot_json"])
                if int(changes["decision_index"]) > len(snapshot["events"]):
                    raise CoachingConflictError("decision_index_out_of_range")
            if "responses" in changes:
                response_ids = [item["response_id"] for item in changes["responses"]]
                if len(set(response_ids)) != len(response_ids):
                    raise CoachingConflictError("duplicate_response_id")
                changes["responses_json"] = _json(changes.pop("responses"))
            values = dict(changes)
            values["revision"] = request.expected_revision + 1
            values["updated_at"] = _now()
            connection.execute(update(decision_drills).where(decision_drills.c.id == drill_id).values(**values))
        return self.get_drill(drill_id)

    def duplicate_drill(self, drill_id: str) -> Drill:
        with self._engine.connect() as connection:
            row = (
                connection.execute(
                    select(decision_drills).where(
                        and_(
                            decision_drills.c.id == drill_id,
                            decision_drills.c.data_mode == self._data_mode,
                        )
                    )
                )
                .mappings()
                .first()
            )
            if row is None:
                raise DrillNotFoundError
            source = dict(row)
        new_id = uuid.uuid4().hex
        timestamp = _now()
        with self._engine.begin() as connection:
            connection.execute(
                insert(decision_drills).values(
                    id=new_id,
                    data_mode=source["data_mode"],
                    game=source["game"],
                    title=f"{str(source['title'])[:110]} copy",
                    source_kind=source["source_kind"],
                    source_type=source["source_type"],
                    source_id=source["source_id"],
                    source_label=source["source_label"],
                    source_version=source["source_version"],
                    source_snapshot_json=source["source_snapshot_json"],
                    decision_index=source["decision_index"],
                    visible_context=source["visible_context"],
                    decision_point=source["decision_point"],
                    question=source["question"],
                    responses_json=source["responses_json"],
                    coach_feedback=source["coach_feedback"],
                    discussion_notes=source["discussion_notes"],
                    workspace_links_json=source["workspace_links_json"],
                    preparation_ids_json="[]",
                    revision=1,
                    created_at=timestamp,
                    updated_at=timestamp,
                )
            )
        return self.get_drill(new_id)

    def delete_drill(self, drill_id: str) -> None:
        with self._engine.begin() as connection:
            result = connection.execute(
                delete(decision_drills).where(
                    and_(
                        decision_drills.c.id == drill_id,
                        decision_drills.c.data_mode == self._data_mode,
                    )
                )
            )
            if result.rowcount == 0:
                raise DrillNotFoundError

    def record_attempt(self, drill_id: str, request: Any) -> DrillAttempt:
        with self._engine.begin() as connection:
            self._check_drill_revision(connection, drill_id, self.get_drill(drill_id).revision)
            if request.selected_response_id is not None:
                drill = self.get_drill(drill_id)
                if not any(response.response_id == request.selected_response_id for response in drill.responses):
                    raise CoachingConflictError("response_not_found")
            attempt = DrillAttempt(
                attempt_id=uuid.uuid4().hex,
                participant_name=request.participant_name,
                selected_response_id=request.selected_response_id,
                response_text=request.response_text,
                created_at=datetime.now(UTC),
            )
            connection.execute(
                insert(drill_attempts).values(
                    id=attempt.attempt_id,
                    drill_id=drill_id,
                    participant_name=attempt.participant_name,
                    selected_response_id=attempt.selected_response_id,
                    response_text=attempt.response_text,
                    created_at=attempt.created_at.strftime("%Y-%m-%dT%H:%M:%S.%fZ"),
                )
            )
            connection.execute(
                update(decision_drills)
                .where(decision_drills.c.id == drill_id)
                .values(revision=self.get_drill(drill_id).revision + 1, updated_at=_now())
            )
        return attempt

    def reveal(self, drill_id: str, attempt_id: str) -> DrillReveal:
        with self._engine.connect() as connection:
            row = (
                connection.execute(
                    select(decision_drills).where(
                        and_(
                            decision_drills.c.id == drill_id,
                            decision_drills.c.data_mode == self._data_mode,
                        )
                    )
                )
                .mappings()
                .first()
            )
            if row is None:
                raise DrillNotFoundError
            attempt = next(
                (item for item in self._attempts(drill_id, connection) if item.attempt_id == attempt_id),
                None,
            )
            if attempt is None:
                raise CoachingConflictError("attempt_not_found")
            snapshot = _loads(row["source_snapshot_json"])
            sequence = [
                DrillEvent.model_validate(item)
                for item in sorted(snapshot["events"], key=lambda item: int(item["sequence"]))
            ]
            source_kind = cast(DrillSourceKind, str(row["source_kind"]))
            label = (
                "Recorded synthetic sequence — subsequent events; not proof of a counterfactual decision result."
                if source_kind == "recorded_synthetic"
                else "Coach-authored hypothetical sequence — no actual outcome is claimed."
            )
            return DrillReveal(
                drill_id=drill_id,
                source_kind=source_kind,
                sequence=sequence,
                reveal_label=label,
                coach_feedback=str(row["coach_feedback"]),
                discussion_notes=str(row["discussion_notes"]),
                attempt=attempt,
            )

    def link_drill_workspace(self, drill_id: str, workspace_id: str) -> Drill:
        with self._engine.begin() as connection:
            row = self._check_drill_revision(connection, drill_id, self.get_drill(drill_id).revision)
            try:
                workspace = self._workspaces.get(workspace_id)
            except WorkspaceNotFoundError as error:
                raise CoachingConflictError("workspace_not_found") from error
            if workspace.game != str(row["game"]):
                raise CoachingConflictError("workspace_game_mismatch")
            links = _loads(row["workspace_links_json"])
            links = [item for item in links if item["workspace_id"] != workspace_id]
            links.append(
                {
                    "link_id": uuid.uuid4().hex,
                    "workspace_id": workspace_id,
                    "title": workspace.title,
                    "revision": workspace.revision,
                    "spec_digest": workspace.content_digest,
                    "created_at": _now(),
                }
            )
            connection.execute(
                update(decision_drills)
                .where(decision_drills.c.id == drill_id)
                .values(
                    workspace_links_json=_json(links),
                    revision=int(str(row["revision"])) + 1,
                    updated_at=_now(),
                )
            )
        return self.get_drill(drill_id)

    def unlink_drill_workspace(self, drill_id: str, link_id: str) -> Drill:
        with self._engine.begin() as connection:
            row = self._check_drill_revision(connection, drill_id, self.get_drill(drill_id).revision)
            links = _loads(row["workspace_links_json"])
            remaining = [item for item in links if item["link_id"] != link_id]
            if len(remaining) == len(links):
                raise CoachingConflictError("workspace_link_not_found")
            connection.execute(
                update(decision_drills)
                .where(decision_drills.c.id == drill_id)
                .values(
                    workspace_links_json=_json(remaining),
                    revision=int(str(row["revision"])) + 1,
                    updated_at=_now(),
                )
            )
        return self.get_drill(drill_id)

    def link_drill_preparation(self, drill_id: str, session_id: str) -> Drill:
        with self._engine.begin() as connection:
            row = self._check_drill_revision(connection, drill_id, self.get_drill(drill_id).revision)
            preparation_ids = _loads(row["preparation_ids_json"])
            if session_id not in preparation_ids:
                preparation_ids.append(session_id)
            connection.execute(
                update(decision_drills)
                .where(decision_drills.c.id == drill_id)
                .values(
                    preparation_ids_json=_json(preparation_ids),
                    revision=int(str(row["revision"])) + 1,
                    updated_at=_now(),
                )
            )
        return self.get_drill(drill_id)

    def unlink_drill_preparation(self, drill_id: str, session_id: str) -> Drill:
        with self._engine.begin() as connection:
            row = self._check_drill_revision(connection, drill_id, self.get_drill(drill_id).revision)
            preparation_ids = [item for item in _loads(row["preparation_ids_json"]) if item != session_id]
            connection.execute(
                update(decision_drills)
                .where(decision_drills.c.id == drill_id)
                .values(
                    preparation_ids_json=_json(preparation_ids),
                    revision=int(str(row["revision"])) + 1,
                    updated_at=_now(),
                )
            )
        return self.get_drill(drill_id)

    # --- Strategy Playbook ------------------------------------------------------------------

    def _strategy_links(self, raw: str) -> list[StrategyWorkspaceLink]:
        links: list[StrategyWorkspaceLink] = []
        for item in _loads(raw):
            try:
                workspace = self._workspaces.get(str(item["workspace_id"]))
                stale = workspace.revision != int(item["revision"]) or workspace.content_digest != str(
                    item["spec_digest"]
                )
                title = workspace.title
            except WorkspaceNotFoundError:
                stale = True
                title = str(item["title"])
            links.append(
                StrategyWorkspaceLink(
                    link_id=str(item["link_id"]),
                    workspace_id=str(item["workspace_id"]),
                    title=title,
                    revision=int(item["revision"]),
                    spec_digest=str(item["spec_digest"]),
                    scenario_id=str(item["scenario_id"]) if item.get("scenario_id") else None,
                    scenario_digest=(str(item["scenario_digest"]) if item.get("scenario_digest") else None),
                    stale=stale,
                    created_at=datetime.fromisoformat(str(item["created_at"]).replace("Z", "+00:00")),
                )
            )
        return links

    def _strategy_from_row(self, row: dict[str, object]) -> Strategy:
        return Strategy(
            strategy_id=str(row["id"]),
            revision=int(str(row["revision"])),
            data_mode="grid_metadata" if row["data_mode"] == "grid_metadata" else "synthetic",
            game=cast(GameId, str(row["game"])),
            title=str(row["title"]),
            category=str(row["category"]),
            description=str(row["description"]),
            tags=_loads(row["tags_json"]),
            objectives=_loads(row["objectives_json"]),
            execution_notes=str(row["execution_notes"]),
            alternatives=[StrategyAlternative.model_validate(item) for item in _loads(row["alternatives_json"])],
            workspace_links=self._strategy_links(str(row["workspace_links_json"])),
            finding_links=[StrategyFindingLink.model_validate(item) for item in _loads(row["finding_links_json"])],
            drill_links=[StrategyDrillLink.model_validate(item) for item in _loads(row["drill_links_json"])],
            map_annotations=[MapAnnotation.model_validate(item) for item in _loads(row["map_annotations_json"])],
            preparation_ids=_loads(row["preparation_ids_json"]),
            archived=bool(row["archived"]),
            created_at=datetime.fromisoformat(str(row["created_at"]).replace("Z", "+00:00")),
            updated_at=datetime.fromisoformat(str(row["updated_at"]).replace("Z", "+00:00")),
        )

    def _validate_annotations(self, game: str, annotations: list[MapAnnotation]) -> list[MapAnnotation]:
        if not annotations:
            return []
        if game != "valorant":
            raise CoachingConflictError("annotations_require_valorant_geometry")
        from matchbraid.analytics.synthetic_valorant import build_dataset

        dataset = build_dataset()
        maps = {map_.map_id: map_ for map_ in dataset.maps}
        validated: list[MapAnnotation] = []
        for annotation in annotations:
            map_ = maps.get(annotation.map_id)
            if map_ is None or annotation.x > map_.width or annotation.y > map_.height:
                raise CoachingConflictError("annotation_outside_synthetic_geometry")
            validated.append(
                annotation.model_copy(
                    update={
                        "map_name": map_.name,
                        "geometry_version": dataset.dataset_version,
                        "source": "coach_authored",
                    }
                )
            )
        return validated

    def _validate_alternatives(self, game: str, alternatives: list[StrategyAlternative]) -> None:
        for alternative in alternatives:
            if alternative.strategy_id is None:
                continue
            with self._engine.connect() as connection:
                row = connection.execute(
                    select(strategies.c.game).where(
                        and_(
                            strategies.c.id == alternative.strategy_id,
                            strategies.c.data_mode == self._data_mode,
                        )
                    )
                ).first()
            if row is None or str(row[0]) != game:
                raise CoachingConflictError("alternative_strategy_not_found")

    def create_strategy(self, request: StrategyCreateRequest) -> Strategy:
        self._validate_alternatives(request.game, request.alternatives)
        annotations = self._validate_annotations(request.game, request.map_annotations)
        strategy_id = uuid.uuid4().hex
        timestamp = _now()
        with self._engine.begin() as connection:
            connection.execute(
                insert(strategies).values(
                    id=strategy_id,
                    data_mode=self._data_mode,
                    game=request.game,
                    title=request.title,
                    category=request.category,
                    description=request.description,
                    tags_json=_json(request.tags),
                    objectives_json=_json(request.objectives),
                    execution_notes=request.execution_notes,
                    alternatives_json=_json([item.model_dump(mode="json") for item in request.alternatives]),
                    workspace_links_json="[]",
                    finding_links_json="[]",
                    drill_links_json="[]",
                    map_annotations_json=_json([item.model_dump(mode="json") for item in annotations]),
                    preparation_ids_json="[]",
                    archived=0,
                    revision=1,
                    created_at=timestamp,
                    updated_at=timestamp,
                )
            )
        return self.get_strategy(strategy_id)

    def get_strategy(self, strategy_id: str) -> Strategy:
        with self._engine.connect() as connection:
            row = (
                connection.execute(
                    select(strategies).where(
                        and_(
                            strategies.c.id == strategy_id,
                            strategies.c.data_mode == self._data_mode,
                        )
                    )
                )
                .mappings()
                .first()
            )
        if row is None:
            raise StrategyNotFoundError
        return self._strategy_from_row(dict(row))

    def list_strategies(
        self,
        *,
        game: str | None = None,
        query: str | None = None,
        tag: str | None = None,
        category: str | None = None,
        archived: bool = False,
    ) -> list[StrategySummary]:
        statement = select(strategies).where(
            and_(
                strategies.c.data_mode == self._data_mode,
                strategies.c.archived == (1 if archived else 0),
            )
        )
        if game is not None:
            statement = statement.where(strategies.c.game == game)
        if category is not None:
            statement = statement.where(strategies.c.category == category)
        with self._engine.connect() as connection:
            rows = (
                connection.execute(statement.order_by(strategies.c.updated_at.desc(), strategies.c.id.desc()))
                .mappings()
                .all()
            )
        needle = query.casefold().strip() if query else ""
        tag_needle = tag.casefold().strip() if tag else ""
        items: list[StrategySummary] = []
        for row in rows:
            tags = [str(item) for item in _loads(row["tags_json"])]
            haystack = f"{row['title']} {row['description']} {row['execution_notes']} {' '.join(tags)}".casefold()
            if needle and needle not in haystack:
                continue
            if tag_needle and tag_needle not in {item.casefold() for item in tags}:
                continue
            items.append(
                StrategySummary(
                    strategy_id=str(row["id"]),
                    revision=int(str(row["revision"])),
                    game=cast(GameId, str(row["game"])),
                    title=str(row["title"]),
                    category=str(row["category"]),
                    tags=tags,
                    archived=bool(row["archived"]),
                    updated_at=datetime.fromisoformat(str(row["updated_at"]).replace("Z", "+00:00")),
                )
            )
        return items

    def _check_strategy_revision(self, connection: Any, strategy_id: str, expected: int) -> dict[str, object]:
        row = (
            connection.execute(
                select(strategies).where(
                    and_(
                        strategies.c.id == strategy_id,
                        strategies.c.data_mode == self._data_mode,
                    )
                )
            )
            .mappings()
            .first()
        )
        if row is None:
            raise StrategyNotFoundError
        if int(str(row["revision"])) != expected:
            raise CoachingRevisionConflictError(int(str(row["revision"])))
        return dict(row)

    def update_strategy(self, strategy_id: str, request: StrategyUpdateRequest) -> Strategy:
        with self._engine.begin() as connection:
            row = self._check_strategy_revision(connection, strategy_id, request.expected_revision)
            changes = request.model_dump(exclude_none=True, exclude={"expected_revision"})
            if not changes:
                return self._strategy_from_row(row)
            if "alternatives" in changes:
                self._validate_alternatives(
                    str(row["game"]),
                    [StrategyAlternative.model_validate(item) for item in changes["alternatives"]],
                )
            if "map_annotations" in changes:
                annotations = self._validate_annotations(
                    str(row["game"]),
                    [MapAnnotation.model_validate(item) for item in changes["map_annotations"]],
                )
                changes["map_annotations_json"] = _json([item.model_dump(mode="json") for item in annotations])
                del changes["map_annotations"]
            for key in ("tags", "objectives", "alternatives"):
                if key in changes:
                    changes[f"{key}_json"] = _json(changes.pop(key))
            if "archived" in changes:
                changes["archived"] = 1 if changes["archived"] else 0
            changes["revision"] = request.expected_revision + 1
            changes["updated_at"] = _now()
            connection.execute(update(strategies).where(strategies.c.id == strategy_id).values(**changes))
        return self.get_strategy(strategy_id)

    def duplicate_strategy(self, strategy_id: str) -> Strategy:
        with self._engine.connect() as connection:
            row = (
                connection.execute(
                    select(strategies).where(
                        and_(
                            strategies.c.id == strategy_id,
                            strategies.c.data_mode == self._data_mode,
                        )
                    )
                )
                .mappings()
                .first()
            )
            if row is None:
                raise StrategyNotFoundError
            source = dict(row)
        new_id = uuid.uuid4().hex
        timestamp = _now()
        with self._engine.begin() as connection:
            connection.execute(
                insert(strategies).values(
                    id=new_id,
                    data_mode=source["data_mode"],
                    game=source["game"],
                    title=f"{str(source['title'])[:110]} copy",
                    category=source["category"],
                    description=source["description"],
                    tags_json=source["tags_json"],
                    objectives_json=source["objectives_json"],
                    execution_notes=source["execution_notes"],
                    alternatives_json=source["alternatives_json"],
                    workspace_links_json="[]",
                    finding_links_json="[]",
                    drill_links_json="[]",
                    map_annotations_json=source["map_annotations_json"],
                    preparation_ids_json="[]",
                    archived=0,
                    revision=1,
                    created_at=timestamp,
                    updated_at=timestamp,
                )
            )
        return self.get_strategy(new_id)

    def archive_strategy(self, strategy_id: str, expected_revision: int, archived: bool) -> Strategy:
        with self._engine.begin() as connection:
            self._check_strategy_revision(connection, strategy_id, expected_revision)
            connection.execute(
                update(strategies)
                .where(strategies.c.id == strategy_id)
                .values(archived=1 if archived else 0, revision=expected_revision + 1, updated_at=_now())
            )
        return self.get_strategy(strategy_id)

    def delete_strategy(self, strategy_id: str) -> None:
        with self._engine.begin() as connection:
            result = connection.execute(
                delete(strategies).where(
                    and_(
                        strategies.c.id == strategy_id,
                        strategies.c.data_mode == self._data_mode,
                    )
                )
            )
            if result.rowcount == 0:
                raise StrategyNotFoundError

    def link_strategy_workspace(self, strategy_id: str, workspace_id: str, scenario_id: str | None) -> Strategy:
        with self._engine.begin() as connection:
            row = self._check_strategy_revision(connection, strategy_id, self.get_strategy(strategy_id).revision)
            try:
                workspace = self._workspaces.get(workspace_id)
            except WorkspaceNotFoundError as error:
                raise CoachingConflictError("workspace_not_found") from error
            if workspace.game != str(row["game"]):
                raise CoachingConflictError("workspace_game_mismatch")
            scenario_digest = None
            if scenario_id is not None:
                scenario = next(
                    (item for item in workspace.spec.scenarios if item.scenario_id == scenario_id),
                    None,
                )
                if scenario is None:
                    raise CoachingConflictError("scenario_not_found")
                from matchbraid.draft_rules.codec import scenario_digest as digest_scenario

                scenario_digest = digest_scenario(scenario)
            links = _loads(row["workspace_links_json"])
            links = [
                item
                for item in links
                if not (item["workspace_id"] == workspace_id and item.get("scenario_id") == scenario_id)
            ]
            links.append(
                {
                    "link_id": uuid.uuid4().hex,
                    "workspace_id": workspace_id,
                    "title": workspace.title,
                    "revision": workspace.revision,
                    "spec_digest": workspace.content_digest,
                    "scenario_id": scenario_id,
                    "scenario_digest": scenario_digest,
                    "created_at": _now(),
                }
            )
            connection.execute(
                update(strategies)
                .where(strategies.c.id == strategy_id)
                .values(
                    workspace_links_json=_json(links),
                    revision=int(str(row["revision"])) + 1,
                    updated_at=_now(),
                )
            )
        return self.get_strategy(strategy_id)

    def unlink_strategy_workspace(self, strategy_id: str, link_id: str) -> Strategy:
        with self._engine.begin() as connection:
            row = self._check_strategy_revision(connection, strategy_id, self.get_strategy(strategy_id).revision)
            links = _loads(row["workspace_links_json"])
            remaining = [item for item in links if item["link_id"] != link_id]
            if len(remaining) == len(links):
                raise CoachingConflictError("workspace_link_not_found")
            connection.execute(
                update(strategies)
                .where(strategies.c.id == strategy_id)
                .values(
                    workspace_links_json=_json(remaining),
                    revision=int(str(row["revision"])) + 1,
                    updated_at=_now(),
                )
            )
        return self.get_strategy(strategy_id)

    def link_strategy_finding(self, strategy_id: str, finding: SavedFinding, session_id: str) -> Strategy:
        with self._engine.begin() as connection:
            row = self._check_strategy_revision(connection, strategy_id, self.get_strategy(strategy_id).revision)
            links = _loads(row["finding_links_json"])
            if any(item["finding_id"] == finding.finding_id for item in links):
                raise CoachingConflictError("finding_already_linked")
            links.append(
                {
                    "finding_id": finding.finding_id,
                    "session_id": session_id,
                    "title": finding.title,
                    "classification": finding.classification,
                    "evidence_ref": finding.evidence_ref,
                    "snapshot_digest": finding.snapshot_digest,
                    "snapshot": finding.snapshot.model_dump(mode="json"),
                    "created_at": _now(),
                }
            )
            connection.execute(
                update(strategies)
                .where(strategies.c.id == strategy_id)
                .values(
                    finding_links_json=_json(links),
                    revision=int(str(row["revision"])) + 1,
                    updated_at=_now(),
                )
            )
        return self.get_strategy(strategy_id)

    def unlink_strategy_finding(self, strategy_id: str, finding_id: str) -> Strategy:
        with self._engine.begin() as connection:
            row = self._check_strategy_revision(connection, strategy_id, self.get_strategy(strategy_id).revision)
            links = _loads(row["finding_links_json"])
            remaining = [item for item in links if item["finding_id"] != finding_id]
            if len(remaining) == len(links):
                raise CoachingConflictError("finding_link_not_found")
            connection.execute(
                update(strategies)
                .where(strategies.c.id == strategy_id)
                .values(
                    finding_links_json=_json(remaining),
                    revision=int(str(row["revision"])) + 1,
                    updated_at=_now(),
                )
            )
        return self.get_strategy(strategy_id)

    def link_strategy_drill(self, strategy_id: str, drill: Drill) -> Strategy:
        with self._engine.begin() as connection:
            row = self._check_strategy_revision(connection, strategy_id, self.get_strategy(strategy_id).revision)
            links = _loads(row["drill_links_json"])
            links = [item for item in links if item["drill_id"] != drill.drill_id]
            links.append(
                {
                    "drill_id": drill.drill_id,
                    "title": drill.title,
                    "game": drill.game,
                    "source_kind": drill.source_kind,
                    "created_at": _now(),
                }
            )
            connection.execute(
                update(strategies)
                .where(strategies.c.id == strategy_id)
                .values(
                    drill_links_json=_json(links),
                    revision=int(str(row["revision"])) + 1,
                    updated_at=_now(),
                )
            )
        return self.get_strategy(strategy_id)

    def unlink_strategy_drill(self, strategy_id: str, drill_id: str) -> Strategy:
        with self._engine.begin() as connection:
            row = self._check_strategy_revision(connection, strategy_id, self.get_strategy(strategy_id).revision)
            links = _loads(row["drill_links_json"])
            remaining = [item for item in links if item["drill_id"] != drill_id]
            if len(remaining) == len(links):
                raise CoachingConflictError("drill_link_not_found")
            connection.execute(
                update(strategies)
                .where(strategies.c.id == strategy_id)
                .values(
                    drill_links_json=_json(remaining),
                    revision=int(str(row["revision"])) + 1,
                    updated_at=_now(),
                )
            )
        return self.get_strategy(strategy_id)

    def link_strategy_preparation(self, strategy_id: str, session_id: str) -> Strategy:
        with self._engine.begin() as connection:
            row = self._check_strategy_revision(connection, strategy_id, self.get_strategy(strategy_id).revision)
            preparation_ids = _loads(row["preparation_ids_json"])
            if session_id not in preparation_ids:
                preparation_ids.append(session_id)
            connection.execute(
                update(strategies)
                .where(strategies.c.id == strategy_id)
                .values(
                    preparation_ids_json=_json(preparation_ids),
                    revision=int(str(row["revision"])) + 1,
                    updated_at=_now(),
                )
            )
        return self.get_strategy(strategy_id)

    def unlink_strategy_preparation(self, strategy_id: str, session_id: str) -> Strategy:
        with self._engine.begin() as connection:
            row = self._check_strategy_revision(connection, strategy_id, self.get_strategy(strategy_id).revision)
            preparation_ids = [item for item in _loads(row["preparation_ids_json"]) if item != session_id]
            connection.execute(
                update(strategies)
                .where(strategies.c.id == strategy_id)
                .values(
                    preparation_ids_json=_json(preparation_ids),
                    revision=int(str(row["revision"])) + 1,
                    updated_at=_now(),
                )
            )
        return self.get_strategy(strategy_id)

    # --- Preparation integration -------------------------------------------------------------

    def drill_links_for_session(self, session_id: str) -> list[dict[str, object]]:
        with self._engine.connect() as connection:
            rows = (
                connection.execute(select(decision_drills).where(decision_drills.c.data_mode == self._data_mode))
                .mappings()
                .all()
            )
        links: list[dict[str, object]] = []
        for row in rows:
            if session_id in _loads(row["preparation_ids_json"]):
                links.append(
                    {
                        "drill_id": str(row["id"]),
                        "title": str(row["title"]),
                        "game": str(row["game"]),
                        "source_kind": str(row["source_kind"]),
                        "source_type": str(row["source_type"]),
                    }
                )
        return links

    def strategy_links_for_session(self, session_id: str) -> list[dict[str, object]]:
        with self._engine.connect() as connection:
            rows = (
                connection.execute(select(strategies).where(strategies.c.data_mode == self._data_mode)).mappings().all()
            )
        links: list[dict[str, object]] = []
        for row in rows:
            if session_id in _loads(row["preparation_ids_json"]):
                links.append(
                    {
                        "strategy_id": str(row["id"]),
                        "title": str(row["title"]),
                        "game": str(row["game"]),
                        "category": str(row["category"]),
                        "archived": bool(row["archived"]),
                    }
                )
        return links
