"""SQLite persistence for preparation sessions, workspace links, and saved evidence."""

from __future__ import annotations

import hashlib
import json
import uuid
from dataclasses import dataclass
from datetime import UTC, date, datetime
from typing import Any, Literal, cast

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

from matchbraid.preparation.models import (
    CoachBrief,
    FindingKind,
    PreparationCreateRequest,
    PreparationSession,
    PreparationStatus,
    PreparationSummary,
    PreparationUpdateRequest,
    SavedEvidenceSnapshot,
    SavedFinding,
    WorkspaceLink,
    WorkspaceRole,
)
from matchbraid.registries import DataMode, EvidenceClassification, GameId
from matchbraid.workspaces.spec import canonical_json
from matchbraid.workspaces.store import WorkspaceNotFoundError, WorkspaceStore

metadata = MetaData()

match_preparation_sessions = Table(
    "match_preparation_sessions",
    metadata,
    Column("id", String(32), primary_key=True),
    Column("game", String(16), nullable=False),
    Column("title", String(120), nullable=False),
    Column("our_team", String(80), nullable=False),
    Column("opponent", String(80), nullable=False),
    Column("planned_match_date", String(10), nullable=False),
    Column("best_of", Integer, nullable=False),
    Column("coach_notes", Text, nullable=False),
    Column("historical_period", String(160), nullable=False),
    Column("tournament_context", String(160), nullable=False),
    Column("objectives_json", Text, nullable=False),
    Column("status", String(16), nullable=False),
    Column("revision", Integer, nullable=False),
    Column("brief_json", Text, nullable=False),
    Column("data_mode", String(16), nullable=False, server_default="synthetic"),
    Column("created_at", String(32), nullable=False),
    Column("updated_at", String(32), nullable=False),
)

match_preparation_workspace_links = Table(
    "match_preparation_workspace_links",
    metadata,
    Column("id", String(32), primary_key=True),
    Column(
        "session_id",
        String(32),
        ForeignKey("match_preparation_sessions.id", ondelete="CASCADE"),
        nullable=False,
    ),
    Column(
        "workspace_id",
        String(32),
        ForeignKey("workspaces.id", ondelete="CASCADE"),
        nullable=False,
    ),
    Column("role", String(16), nullable=False),
    Column("title", String(120), nullable=False),
    Column("workspace_revision", Integer, nullable=False),
    Column("spec_digest", String(71), nullable=False),
    Column("scenario_id", String(64), nullable=True),
    Column("scenario_digest", String(71), nullable=True),
    Column("created_at", String(32), nullable=False),
)

saved_findings = Table(
    "saved_findings",
    metadata,
    Column("id", String(32), primary_key=True),
    Column(
        "session_id",
        String(32),
        ForeignKey("match_preparation_sessions.id", ondelete="CASCADE"),
        nullable=False,
    ),
    Column("evidence_ref", String(43), nullable=False),
    Column("kind", String(32), nullable=False),
    Column("source_instance_id", String(64), nullable=True),
    Column("presentation_instance_id", String(64), nullable=True),
    Column("title", String(160), nullable=False),
    Column("classification", String(48), nullable=False),
    Column("note", Text, nullable=False),
    Column("snapshot_json", Text, nullable=False),
    Column("snapshot_digest", String(71), nullable=False),
    Column("created_at", String(32), nullable=False),
)


class PreparationNotFoundError(Exception):
    pass


class PreparationRevisionConflictError(Exception):
    def __init__(self, current_revision: int) -> None:
        super().__init__("revision conflict")
        self.current_revision = current_revision


class PreparationConflictError(Exception):
    def __init__(self, code: str) -> None:
        super().__init__(code)
        self.code = code


class EvidenceSnapshotUnavailableError(Exception):
    pass


@dataclass(frozen=True)
class StoredPreparation:
    session: PreparationSession


def _now() -> str:
    return datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%S.%fZ")


def _digest(value: object) -> str:
    return "sha256:" + hashlib.sha256(canonical_json(value).encode("utf-8")).hexdigest()


def _json(value: object) -> str:
    return canonical_json(value)


class PreparationStore:
    def __init__(
        self,
        engine: Engine,
        workspaces: WorkspaceStore | None = None,
        *,
        data_mode: DataMode = "synthetic",
    ) -> None:
        self._engine = engine
        self._workspaces = workspaces
        self._data_mode = data_mode

    def _links(self, session_id: str, connection: Any) -> list[WorkspaceLink]:
        rows = (
            connection.execute(
                select(match_preparation_workspace_links)
                .where(match_preparation_workspace_links.c.session_id == session_id)
                .order_by(
                    match_preparation_workspace_links.c.created_at,
                    match_preparation_workspace_links.c.id,
                )
            )
            .mappings()
            .all()
        )
        links: list[WorkspaceLink] = []
        for row in rows:
            stale = False
            if self._workspaces is not None:
                try:
                    workspace = self._workspaces.get(str(row["workspace_id"]))
                    stale = workspace.revision != int(
                        str(row["workspace_revision"])
                    ) or workspace.content_digest != str(row["spec_digest"])
                except WorkspaceNotFoundError:
                    stale = True
            links.append(
                WorkspaceLink(
                    link_id=str(row["id"]),
                    workspace_id=str(row["workspace_id"]),
                    role=cast(WorkspaceRole, str(row["role"])),
                    title=str(row["title"]),
                    revision=int(str(row["workspace_revision"])),
                    spec_digest=str(row["spec_digest"]),
                    scenario_id=str(row["scenario_id"]) if row["scenario_id"] else None,
                    scenario_digest=(str(row["scenario_digest"]) if row["scenario_digest"] else None),
                    stale=stale,
                    created_at=datetime.fromisoformat(str(row["created_at"]).replace("Z", "+00:00")),
                )
            )
        return links

    def _findings(self, session_id: str, connection: Any) -> list[SavedFinding]:
        rows = (
            connection.execute(
                select(saved_findings)
                .where(saved_findings.c.session_id == session_id)
                .order_by(saved_findings.c.created_at, saved_findings.c.id)
            )
            .mappings()
            .all()
        )
        findings: list[SavedFinding] = []
        for row in rows:
            snapshot = SavedEvidenceSnapshot.model_validate_json(str(row["snapshot_json"]))
            findings.append(
                SavedFinding(
                    finding_id=str(row["id"]),
                    evidence_ref=str(row["evidence_ref"]),
                    kind=cast(FindingKind, str(row["kind"])),
                    source_instance_id=(str(row["source_instance_id"]) if row["source_instance_id"] else None),
                    presentation_instance_id=(
                        str(row["presentation_instance_id"]) if row["presentation_instance_id"] else None
                    ),
                    title=str(row["title"]),
                    classification=cast(EvidenceClassification, str(row["classification"])),
                    note=str(row["note"]),
                    snapshot=snapshot,
                    snapshot_digest=str(row["snapshot_digest"]),
                    created_at=datetime.fromisoformat(str(row["created_at"]).replace("Z", "+00:00")),
                )
            )
        return findings

    def _row_to_session(self, row: dict[str, object], connection: Any) -> PreparationSession:
        return PreparationSession(
            schema_version=1,
            session_id=str(row["id"]),
            revision=int(str(row["revision"])),
            data_mode="grid_metadata" if row["data_mode"] == "grid_metadata" else "synthetic",
            game=cast(GameId, str(row["game"])),
            our_team=str(row["our_team"]),
            opponent=str(row["opponent"]),
            planned_match_date=date.fromisoformat(str(row["planned_match_date"])),
            best_of=cast(Literal[1, 3, 5], int(str(row["best_of"]))),
            title=str(row["title"]),
            coach_notes=str(row["coach_notes"]),
            historical_period=str(row["historical_period"]),
            tournament_context=str(row["tournament_context"]),
            objectives=json.loads(str(row["objectives_json"])),
            status=cast(PreparationStatus, str(row["status"])),
            workspace_links=self._links(str(row["id"]), connection),
            findings=self._findings(str(row["id"]), connection),
            brief=CoachBrief.model_validate_json(str(row["brief_json"])),
            created_at=datetime.fromisoformat(str(row["created_at"]).replace("Z", "+00:00")),
            updated_at=datetime.fromisoformat(str(row["updated_at"]).replace("Z", "+00:00")),
        )

    def create(self, request: PreparationCreateRequest) -> PreparationSession:
        session_id = uuid.uuid4().hex
        timestamp = _now()
        brief = CoachBrief()
        with self._engine.begin() as connection:
            connection.execute(
                insert(match_preparation_sessions).values(
                    id=session_id,
                    game=request.game,
                    title=request.title,
                    our_team=request.our_team,
                    opponent=request.opponent,
                    planned_match_date=request.planned_match_date.isoformat(),
                    best_of=request.best_of,
                    coach_notes=request.coach_notes,
                    historical_period=request.historical_period,
                    tournament_context=request.tournament_context,
                    objectives_json=_json(request.objectives),
                    status="draft",
                    revision=1,
                    brief_json=brief.model_dump_json(),
                    data_mode=self._data_mode,
                    created_at=timestamp,
                    updated_at=timestamp,
                )
            )
        return self.get(session_id)

    def get(self, session_id: str) -> PreparationSession:
        with self._engine.connect() as connection:
            row = (
                connection.execute(
                    select(match_preparation_sessions).where(
                        and_(
                            match_preparation_sessions.c.id == session_id,
                            match_preparation_sessions.c.data_mode == self._data_mode,
                        )
                    )
                )
                .mappings()
                .first()
            )
            if row is None:
                raise PreparationNotFoundError
            return self._row_to_session(dict(row), connection)

    def list(self, *, game: str | None = None) -> list[PreparationSummary]:
        statement = select(match_preparation_sessions).where(match_preparation_sessions.c.data_mode == self._data_mode)
        if game is not None:
            statement = statement.where(match_preparation_sessions.c.game == game)
        with self._engine.connect() as connection:
            rows = (
                connection.execute(
                    statement.order_by(
                        match_preparation_sessions.c.updated_at.desc(),
                        match_preparation_sessions.c.id.desc(),
                    )
                )
                .mappings()
                .all()
            )
        return [
            PreparationSummary(
                session_id=str(row["id"]),
                revision=int(str(row["revision"])),
                data_mode="grid_metadata" if row["data_mode"] == "grid_metadata" else "synthetic",
                game=cast(GameId, str(row["game"])),
                title=str(row["title"]),
                our_team=str(row["our_team"]),
                opponent=str(row["opponent"]),
                planned_match_date=date.fromisoformat(str(row["planned_match_date"])),
                best_of=cast(Literal[1, 3, 5], int(str(row["best_of"]))),
                status=cast(PreparationStatus, str(row["status"])),
                updated_at=datetime.fromisoformat(str(row["updated_at"]).replace("Z", "+00:00")),
            )
            for row in rows
        ]

    def _check_revision(self, connection: Any, session_id: str, expected: int) -> dict[str, object]:
        row = (
            connection.execute(
                select(match_preparation_sessions).where(
                    and_(
                        match_preparation_sessions.c.id == session_id,
                        match_preparation_sessions.c.data_mode == self._data_mode,
                    )
                )
            )
            .mappings()
            .first()
        )
        if row is None:
            raise PreparationNotFoundError
        if int(str(row["revision"])) != expected:
            raise PreparationRevisionConflictError(int(str(row["revision"])))
        return dict(row)

    def update(self, session_id: str, request: PreparationUpdateRequest) -> PreparationSession:
        with self._engine.begin() as connection:
            row = self._check_revision(connection, session_id, request.expected_revision)
            changes = request.model_dump(exclude_none=True, exclude={"expected_revision"})
            if not changes:
                return self._row_to_session(row, connection)
            our_team = str(changes.get("our_team", row["our_team"]))
            opponent = str(changes.get("opponent", row["opponent"]))
            if our_team.strip().casefold() == opponent.strip().casefold():
                raise PreparationConflictError("teams_must_be_distinct")
            values = {
                ("objectives_json" if key == "objectives" else key): (
                    _json(value) if key == "objectives" else value.isoformat() if key == "planned_match_date" else value
                )
                for key, value in changes.items()
            }
            values["revision"] = request.expected_revision + 1
            values["updated_at"] = _now()
            connection.execute(
                update(match_preparation_sessions).where(match_preparation_sessions.c.id == session_id).values(**values)
            )
        return self.get(session_id)

    def update_brief(self, session_id: str, expected_revision: int, brief: CoachBrief) -> PreparationSession:
        with self._engine.begin() as connection:
            self._check_revision(connection, session_id, expected_revision)
            connection.execute(
                update(match_preparation_sessions)
                .where(match_preparation_sessions.c.id == session_id)
                .values(
                    brief_json=brief.model_dump_json(),
                    revision=expected_revision + 1,
                    updated_at=_now(),
                )
            )
        return self.get(session_id)

    def add_workspace_link(
        self,
        *,
        session_id: str,
        expected_revision: int,
        workspace_store: WorkspaceStore,
        workspace_id: str,
        role: str,
        scenario_id: str | None,
    ) -> PreparationSession:
        with self._engine.begin() as connection:
            row = self._check_revision(connection, session_id, expected_revision)
            if len(self._links(session_id, connection)) >= 12:
                raise PreparationConflictError("workspace_link_limit_reached")
            try:
                workspace = workspace_store.get(workspace_id)
            except WorkspaceNotFoundError as error:
                raise PreparationConflictError("workspace_not_found") from error
            if workspace.game != str(row["game"]):
                raise PreparationConflictError("workspace_game_mismatch")
            if workspace.data_mode != self._data_mode:
                raise PreparationConflictError("workspace_data_mode_mismatch")
            scenario_digest = None
            if scenario_id is not None:
                scenario = next(
                    (item for item in workspace.spec.scenarios if item.scenario_id == scenario_id),
                    None,
                )
                if scenario is None:
                    raise PreparationConflictError("scenario_not_found")
                from matchbraid.draft_rules.codec import scenario_digest as digest_scenario

                scenario_digest = digest_scenario(scenario)
            for link in self._links(session_id, connection):
                if link.workspace_id == workspace_id and link.scenario_id == scenario_id:
                    raise PreparationConflictError("workspace_already_linked")
            connection.execute(
                insert(match_preparation_workspace_links).values(
                    id=uuid.uuid4().hex,
                    session_id=session_id,
                    workspace_id=workspace_id,
                    role=role,
                    title=workspace.title,
                    workspace_revision=workspace.revision,
                    spec_digest=workspace.content_digest,
                    scenario_id=scenario_id,
                    scenario_digest=scenario_digest,
                    created_at=_now(),
                )
            )
            connection.execute(
                update(match_preparation_sessions)
                .where(match_preparation_sessions.c.id == session_id)
                .values(revision=expected_revision + 1, updated_at=_now())
            )
        return self.get(session_id)

    def remove_workspace_link(self, *, session_id: str, link_id: str, expected_revision: int) -> PreparationSession:
        with self._engine.begin() as connection:
            self._check_revision(connection, session_id, expected_revision)
            result = connection.execute(
                delete(match_preparation_workspace_links).where(
                    match_preparation_workspace_links.c.id == link_id,
                    match_preparation_workspace_links.c.session_id == session_id,
                )
            )
            if result.rowcount == 0:
                raise PreparationConflictError("workspace_link_not_found")
            connection.execute(
                update(match_preparation_sessions)
                .where(match_preparation_sessions.c.id == session_id)
                .values(revision=expected_revision + 1, updated_at=_now())
            )
        return self.get(session_id)

    def save_finding(
        self,
        *,
        session_id: str,
        expected_revision: int,
        evidence_ref: str,
        workspace_id: str,
        instance_id: str | None,
        note: str,
        evidence_store: Any,
    ) -> PreparationSession:
        with self._engine.begin() as connection:
            self._check_revision(connection, session_id, expected_revision)
            links = self._links(session_id, connection)
            link = next((item for item in links if item.workspace_id == workspace_id), None)
            if link is None:
                raise PreparationConflictError("workspace_not_linked")
            if link.stale:
                raise PreparationConflictError("workspace_link_stale")
            entry = evidence_store.get_with_result(evidence_ref)
            if entry is None:
                raise EvidenceSnapshotUnavailableError
            record, result = entry
            if record.workspace_id == "0" * 32 or self._workspaces is None:
                raise PreparationConflictError("evidence_workspace_unverified")
            if record.workspace_id != workspace_id:
                raise PreparationConflictError("evidence_workspace_mismatch")
            if record.data_mode != self._data_mode:
                raise PreparationConflictError("evidence_data_mode_mismatch")
            if record.workspace_revision != link.revision or record.spec_digest != link.spec_digest:
                raise PreparationConflictError("evidence_workspace_stale")
            try:
                workspace = self._workspaces.get(workspace_id)
            except WorkspaceNotFoundError as error:
                raise PreparationConflictError("workspace_not_found") from error
            if workspace.data_mode != self._data_mode:
                raise PreparationConflictError("workspace_data_mode_mismatch")
            component = next(
                (item for item in workspace.spec.components if item.instance_id == record.instance_id),
                None,
            )
            if component is None:
                raise PreparationConflictError("evidence_component_unverified")
            if record.comparison_context is not None:
                kind = "scenario_comparison"
                if not record.comparison_context.scenario_persisted:
                    raise PreparationConflictError("evidence_scenario_unpersisted")
                if component.component_id != "draft.selection-board":
                    raise PreparationConflictError("evidence_component_mismatch")
            elif record.rule_context is not None:
                kind = "analytical"
                if not record.rule_context.scenario_persisted:
                    raise PreparationConflictError("evidence_scenario_unpersisted")
                if component.component_id not in {
                    "draft.selection-board",
                    "draft.validation-summary",
                }:
                    raise PreparationConflictError("evidence_component_mismatch")
            else:
                kind = "analytical"
                if component.metric_id != record.metric_id or component.component_id != record.component_id:
                    raise PreparationConflictError("evidence_component_mismatch")

            # `instance_id` on the save request is the presentation instance: the component from
            # which the coach saved the finding. The evidence source instance is always taken from
            # the server-side evidence record. They normally coincide; the only distinct presentation
            # supported by the current UI is a rule assessment rendered by validation-summary.
            presentation_instance_id = instance_id or record.instance_id
            presentation_component = next(
                (item for item in workspace.spec.components if item.instance_id == presentation_instance_id),
                None,
            )
            if presentation_component is None:
                raise PreparationConflictError("evidence_presentation_instance_unverified")
            if presentation_instance_id != record.instance_id:
                allowed_rule_summary = (
                    record.rule_context is not None
                    and presentation_component.component_id == "draft.validation-summary"
                    and component.component_id == "draft.selection-board"
                )
                if not allowed_rule_summary:
                    raise PreparationConflictError("evidence_presentation_instance_mismatch")

            classification = record.classification
            snapshot = SavedEvidenceSnapshot(
                captured_at=datetime.now(UTC),
                evidence=record.model_dump(mode="json"),
                result=result,
            )
            snapshot_json = _json(snapshot.model_dump(mode="json"))
            connection.execute(
                insert(saved_findings).values(
                    id=uuid.uuid4().hex,
                    session_id=session_id,
                    evidence_ref=evidence_ref,
                    kind=kind,
                    source_instance_id=record.instance_id,
                    presentation_instance_id=presentation_instance_id,
                    title=record.metric_name,
                    classification=classification,
                    note=note,
                    snapshot_json=snapshot_json,
                    snapshot_digest=_digest(snapshot.model_dump(mode="json")),
                    created_at=_now(),
                )
            )
            connection.execute(
                update(match_preparation_sessions)
                .where(match_preparation_sessions.c.id == session_id)
                .values(revision=expected_revision + 1, updated_at=_now())
            )
        return self.get(session_id)

    def update_finding_note(
        self,
        *,
        session_id: str,
        finding_id: str,
        expected_revision: int,
        note: str,
    ) -> PreparationSession:
        with self._engine.begin() as connection:
            self._check_revision(connection, session_id, expected_revision)
            result = connection.execute(
                update(saved_findings)
                .where(
                    saved_findings.c.id == finding_id,
                    saved_findings.c.session_id == session_id,
                )
                .values(note=note)
            )
            if result.rowcount == 0:
                raise PreparationConflictError("finding_not_found")
            connection.execute(
                update(match_preparation_sessions)
                .where(match_preparation_sessions.c.id == session_id)
                .values(revision=expected_revision + 1, updated_at=_now())
            )
        return self.get(session_id)

    def delete_finding(self, *, session_id: str, finding_id: str, expected_revision: int) -> PreparationSession:
        with self._engine.begin() as connection:
            self._check_revision(connection, session_id, expected_revision)
            result = connection.execute(
                delete(saved_findings).where(
                    saved_findings.c.id == finding_id,
                    saved_findings.c.session_id == session_id,
                )
            )
            if result.rowcount == 0:
                raise PreparationConflictError("finding_not_found")
            connection.execute(
                update(match_preparation_sessions)
                .where(match_preparation_sessions.c.id == session_id)
                .values(revision=expected_revision + 1, updated_at=_now())
            )
        return self.get(session_id)

    def delete(self, session_id: str) -> None:
        with self._engine.begin() as connection:
            result = connection.execute(
                delete(match_preparation_sessions).where(match_preparation_sessions.c.id == session_id)
            )
            if result.rowcount == 0:
                raise PreparationNotFoundError
