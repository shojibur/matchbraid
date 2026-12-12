"""Workspace persistence in the application SQLite database.

Retention model (approved for M1): single local user, workspaces are kept until explicitly deleted;
deletion is permanent. Updates use optimistic revision checks so concurrent edits never silently
overwrite each other, and the revision only advances when the content digest changes.
"""

from __future__ import annotations

import base64
import binascii
import json
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime

from sqlalchemy import (
    Column,
    Engine,
    Integer,
    MetaData,
    String,
    Table,
    Text,
    and_,
    delete,
    insert,
    or_,
    select,
    update,
)

from matchbraid.registries import DataMode
from matchbraid.workspaces.spec import WorkspaceSpec, canonical_json, spec_digest

metadata = MetaData()
workspaces = Table(
    "workspaces",
    metadata,
    Column("id", String(32), primary_key=True),
    Column("title", String(120), nullable=False),
    Column("game", String(16), nullable=False),
    Column("schema_version", Integer, nullable=False),
    Column("revision", Integer, nullable=False),
    Column("content_digest", String(71), nullable=False),
    Column("spec_json", Text, nullable=False),
    Column("data_mode", String(16), nullable=False, server_default="synthetic"),
    Column("created_at", String(32), nullable=False),
    Column("updated_at", String(32), nullable=False),
)


class WorkspaceNotFoundError(Exception):
    pass


class RevisionConflictError(Exception):
    def __init__(self, current_revision: int) -> None:
        super().__init__("revision conflict")
        self.current_revision = current_revision


class CursorInvalidError(Exception):
    pass


@dataclass(frozen=True)
class StoredWorkspace:
    id: str
    title: str
    game: str
    schema_version: int
    revision: int
    content_digest: str
    spec: WorkspaceSpec
    data_mode: DataMode
    created_at: str
    updated_at: str


def _now() -> str:
    return datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%S.%fZ")


def _with_identity(spec: WorkspaceSpec, workspace_id: str, revision: int) -> WorkspaceSpec:
    meta = spec.workspace.model_copy(update={"id": workspace_id, "revision": revision})
    return spec.model_copy(update={"workspace": meta})


def _encode_cursor(updated_at: str, workspace_id: str) -> str:
    raw = json.dumps([updated_at, workspace_id], separators=(",", ":")).encode("utf-8")
    return base64.urlsafe_b64encode(raw).decode("ascii").rstrip("=")


def _decode_cursor(cursor: str) -> tuple[str, str]:
    try:
        padded = cursor + "=" * (-len(cursor) % 4)
        value = json.loads(base64.urlsafe_b64decode(padded.encode("ascii")))
    except (ValueError, binascii.Error, UnicodeError) as error:
        raise CursorInvalidError from error
    if not (isinstance(value, list) and len(value) == 2 and all(isinstance(item, str) for item in value)):
        raise CursorInvalidError
    return value[0], value[1]


class WorkspaceStore:
    def __init__(self, engine: Engine, *, data_mode: DataMode = "synthetic") -> None:
        self._engine = engine
        self._data_mode = data_mode

    @staticmethod
    def _row_to_workspace(row: dict[str, object]) -> StoredWorkspace:
        spec = WorkspaceSpec.model_validate_json(str(row["spec_json"]), strict=True)
        return StoredWorkspace(
            id=str(row["id"]),
            title=str(row["title"]),
            game=str(row["game"]),
            schema_version=int(str(row["schema_version"])),
            revision=int(str(row["revision"])),
            content_digest=str(row["content_digest"]),
            spec=spec,
            data_mode="grid_metadata" if row["data_mode"] == "grid_metadata" else "synthetic",
            created_at=str(row["created_at"]),
            updated_at=str(row["updated_at"]),
        )

    def create(self, spec: WorkspaceSpec) -> StoredWorkspace:
        workspace_id = uuid.uuid4().hex
        stored = _with_identity(spec, workspace_id, 1)
        timestamp = _now()
        with self._engine.begin() as connection:
            connection.execute(
                insert(workspaces).values(
                    id=workspace_id,
                    title=stored.workspace.title,
                    game=stored.workspace.game,
                    schema_version=stored.schema_version,
                    revision=1,
                    content_digest=spec_digest(stored),
                    spec_json=canonical_json(stored.model_dump(mode="json")),
                    data_mode=self._data_mode,
                    created_at=timestamp,
                    updated_at=timestamp,
                )
            )
        return self.get(workspace_id)

    def get(self, workspace_id: str) -> StoredWorkspace:
        with self._engine.connect() as connection:
            row = (
                connection.execute(
                    select(workspaces).where(
                        and_(workspaces.c.id == workspace_id, workspaces.c.data_mode == self._data_mode)
                    )
                )
                .mappings()
                .first()
            )
        if row is None:
            raise WorkspaceNotFoundError
        return self._row_to_workspace(dict(row))

    def list(
        self, *, game: str | None, query: str | None, page_size: int, cursor: str | None
    ) -> tuple[list[StoredWorkspace], str | None]:
        statement = select(workspaces).where(workspaces.c.data_mode == self._data_mode)
        if game is not None:
            statement = statement.where(workspaces.c.game == game)
        if query:
            escaped = query.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
            statement = statement.where(workspaces.c.title.ilike(f"%{escaped}%", escape="\\"))
        if cursor is not None:
            updated_at, workspace_id = _decode_cursor(cursor)
            statement = statement.where(
                or_(
                    workspaces.c.updated_at < updated_at,
                    and_(workspaces.c.updated_at == updated_at, workspaces.c.id < workspace_id),
                )
            )
        statement = statement.order_by(workspaces.c.updated_at.desc(), workspaces.c.id.desc()).limit(page_size + 1)
        with self._engine.connect() as connection:
            rows = [dict(row) for row in connection.execute(statement).mappings()]
        items = [self._row_to_workspace(row) for row in rows[:page_size]]
        next_cursor = _encode_cursor(items[-1].updated_at, items[-1].id) if len(rows) > page_size else None
        return items, next_cursor

    def update(self, workspace_id: str, expected_revision: int, spec: WorkspaceSpec) -> StoredWorkspace:
        current = self.get(workspace_id)
        if current.revision != expected_revision:
            raise RevisionConflictError(current.revision)
        if spec_digest(spec) == current.content_digest:
            return current
        new_revision = expected_revision + 1
        stored = _with_identity(spec, workspace_id, new_revision)
        with self._engine.begin() as connection:
            result = connection.execute(
                update(workspaces)
                .where(and_(workspaces.c.id == workspace_id, workspaces.c.revision == expected_revision))
                .values(
                    title=stored.workspace.title,
                    game=stored.workspace.game,
                    schema_version=stored.schema_version,
                    revision=new_revision,
                    content_digest=spec_digest(stored),
                    spec_json=canonical_json(stored.model_dump(mode="json")),
                    updated_at=_now(),
                )
            )
        if result.rowcount != 1:
            raise RevisionConflictError(self.get(workspace_id).revision)
        return self.get(workspace_id)

    def delete(self, workspace_id: str) -> None:
        with self._engine.begin() as connection:
            result = connection.execute(delete(workspaces).where(workspaces.c.id == workspace_id))
        if result.rowcount != 1:
            raise WorkspaceNotFoundError
