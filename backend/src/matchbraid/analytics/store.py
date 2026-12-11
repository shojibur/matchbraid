"""In-memory DuckDB analytical store that only executes queries registered in application code.

There is no code path that accepts SQL from a request, a WorkspaceSpec, or a future AI response:
callers pass a `RegisteredQuery` constant plus typed parameters bound by DuckDB. External file
access is disabled, nothing is written to disk, and application-state SQLite stays separate.
"""

from __future__ import annotations

import threading
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from typing import Any

import duckdb


@dataclass(frozen=True)
class RegisteredQuery:
    query_id: str
    sql: str


@dataclass(frozen=True)
class TableDefinition:
    name: str
    columns: tuple[tuple[str, str], ...]  # (column name, DuckDB type), defined in code only


class AnalyticsStore:
    def __init__(self) -> None:
        self._connection = duckdb.connect(
            ":memory:", config={"enable_external_access": False, "autoinstall_known_extensions": False}
        )
        self._lock = threading.Lock()

    def create_table(self, table: TableDefinition, rows: Iterable[Sequence[Any]]) -> None:
        columns = ", ".join(f"{name} {column_type}" for name, column_type in table.columns)
        placeholders = ", ".join("?" for _ in table.columns)
        values = [tuple(row) for row in rows]
        with self._lock:
            self._connection.execute(f"CREATE TABLE {table.name} ({columns})")
            if values:
                self._connection.executemany(f"INSERT INTO {table.name} VALUES ({placeholders})", values)  # noqa: S608

    def fetch(self, query: RegisteredQuery, parameters: Mapping[str, object]) -> list[tuple[Any, ...]]:
        with self._lock:
            return self._connection.execute(query.sql, dict(parameters)).fetchall()

    def close(self) -> None:
        with self._lock:
            self._connection.close()
