"""Opt-in SQLite persistence for bounded STATIC task history."""

from __future__ import annotations

import json
import sqlite3
from contextlib import closing
from pathlib import Path
from threading import RLock
from typing import TYPE_CHECKING
from uuid import UUID

from static_core.storage_crypto import EncryptedPayloadCodec, StorageCryptoError

if TYPE_CHECKING:
    from static_core.task_engine import TaskRecord


class TaskStoreError(RuntimeError):
    """Task history could not be read or written safely."""


class SQLiteTaskStore:
    """Store task records locally; enabled only through explicit configuration."""

    def __init__(
        self,
        path: str,
        *,
        max_tasks: int = 100,
        codec: EncryptedPayloadCodec | None = None,
    ) -> None:
        if max_tasks < 1:
            raise ValueError("max_tasks must be positive.")
        self.path = Path(path).expanduser()
        self.max_tasks = max_tasks
        self.codec = codec
        self._lock = RLock()
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            with closing(self._connect()) as connection, connection:
                connection.execute(
                    """
                    CREATE TABLE IF NOT EXISTS tasks (
                        task_id TEXT PRIMARY KEY,
                        created_at TEXT NOT NULL,
                        updated_at TEXT NOT NULL,
                        payload TEXT NOT NULL
                    )
                    """
                )
                connection.execute(
                    "CREATE INDEX IF NOT EXISTS idx_tasks_created ON tasks(created_at)"
                )
                if self.codec is not None:
                    rows = connection.execute("SELECT task_id, payload FROM tasks").fetchall()
                    for row in rows:
                        self._decode_payload(row["payload"], row["task_id"])
        except (OSError, sqlite3.Error, StorageCryptoError, ValueError) as exc:
            raise TaskStoreError("Task history storage could not be initialized safely.") from exc

    def save(self, record: TaskRecord) -> None:
        raw_payload = json.dumps(record.model_dump(mode="json"), separators=(",", ":"))
        payload = (
            self.codec.encrypt(
                raw_payload.encode("utf-8"),
                store="tasks",
                schema_version=1,
                record_id=str(record.task_id),
            )
            if self.codec is not None
            else raw_payload
        )
        try:
            with self._lock, closing(self._connect()) as connection, connection:
                connection.execute(
                    """
                    INSERT INTO tasks(task_id, created_at, updated_at, payload)
                    VALUES (?, ?, ?, ?)
                    ON CONFLICT(task_id) DO UPDATE SET
                        updated_at=excluded.updated_at,
                        payload=excluded.payload
                    """,
                    (
                        str(record.task_id),
                        record.created_at.isoformat(),
                        record.updated_at.isoformat(),
                        payload,
                    ),
                )
                connection.execute(
                    """
                    DELETE FROM tasks
                    WHERE task_id IN (
                        SELECT task_id FROM tasks
                        ORDER BY created_at DESC, task_id DESC
                        LIMIT -1 OFFSET ?
                    )
                    """,
                    (self.max_tasks,),
                )
        except (OSError, sqlite3.Error, TypeError, ValueError, StorageCryptoError) as exc:
            raise TaskStoreError("Task history could not be saved safely.") from exc

    def load(self, *, limit: int = 100) -> list[TaskRecord]:
        from static_core.task_engine import TaskRecord

        try:
            with self._lock, closing(self._connect()) as connection, connection:
                rows = connection.execute(
                    "SELECT task_id, payload FROM tasks "
                    "ORDER BY created_at ASC, task_id ASC LIMIT ?",
                    (limit,),
                ).fetchall()
            return [
                TaskRecord.model_validate(
                    json.loads(self._decode_payload(row["payload"], row["task_id"]))
                )
                for row in rows
            ]
        except (OSError, sqlite3.Error, TypeError, ValueError, StorageCryptoError) as exc:
            raise TaskStoreError("Task history could not be loaded safely.") from exc

    def delete(self, task_id: UUID) -> bool:
        try:
            with self._lock, closing(self._connect()) as connection, connection:
                cursor = connection.execute("DELETE FROM tasks WHERE task_id = ?", (str(task_id),))
                return cursor.rowcount > 0
        except (OSError, sqlite3.Error) as exc:
            raise TaskStoreError("Task history entry could not be deleted.") from exc

    def clear(self) -> int:
        try:
            with self._lock, closing(self._connect()) as connection, connection:
                cursor = connection.execute("DELETE FROM tasks")
                return cursor.rowcount
        except (OSError, sqlite3.Error) as exc:
            raise TaskStoreError("Task history could not be cleared.") from exc

    def _decode_payload(self, payload: str, task_id: str) -> str:
        if self.codec is None:
            return payload
        return self.codec.decrypt(
            payload,
            store="tasks",
            schema_version=1,
            record_id=task_id,
        ).decode("utf-8")

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.path, timeout=5.0)
        connection.row_factory = sqlite3.Row
        return connection
