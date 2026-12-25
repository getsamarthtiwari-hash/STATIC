"""Opt-in, local SQLite memory and conversation-history storage.

Only explicitly submitted user content is persisted. Model outputs are never
automatically promoted into durable memory.
"""

from __future__ import annotations

import json
import os
import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import UTC, datetime
from pathlib import Path
from uuid import UUID, uuid4

from pydantic import BaseModel, ConfigDict, Field, field_validator


class MemoryCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    title: str = Field(min_length=1, max_length=160)
    content: str = Field(min_length=1, max_length=12000)
    tags: list[str] = Field(default_factory=list, max_length=20)

    @field_validator("title", "content")
    @classmethod
    def nonblank(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("value must not be blank")
        return value.strip()

    @field_validator("tags")
    @classmethod
    def normalize_tags(cls, values: list[str]) -> list[str]:
        normalized = list(dict.fromkeys(tag.strip().lower() for tag in values))
        if any(not tag or len(tag) > 40 for tag in normalized):
            raise ValueError("tags must be non-empty and at most 40 characters")
        return normalized


class MemoryRecord(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    id: UUID
    title: str
    content: str
    tags: list[str]
    created_at: datetime
    updated_at: datetime


class ConversationSave(BaseModel):
    model_config = ConfigDict(extra="forbid")
    session_id: str = Field(min_length=1, max_length=80, pattern=r"^[A-Za-z0-9_-]+$")
    title: str = Field(min_length=1, max_length=160)
    messages: list[dict[str, str]] = Field(min_length=1, max_length=100)

    @field_validator("messages")
    @classmethod
    def validate_messages(cls, messages: list[dict[str, str]]) -> list[dict[str, str]]:
        total = 0
        for message in messages:
            if set(message) != {"role", "content"}:
                raise ValueError("each message must contain only role and content")
            if message["role"] not in {"user", "assistant"}:
                raise ValueError("conversation roles must be user or assistant")
            if not message["content"].strip() or len(message["content"]) > 16000:
                raise ValueError("message content must be non-empty and at most 16,000 characters")
            total += len(message["content"])
        if total > 64000:
            raise ValueError("conversation content cannot exceed 64,000 characters")
        return messages


class SQLiteMemoryStore:
    """Small synchronous store; callers must explicitly enable it."""

    def __init__(self, database_path: str) -> None:
        self.path = Path(database_path).expanduser()
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._initialize()

    @contextmanager
    def _connect(self) -> Iterator[sqlite3.Connection]:
        connection = sqlite3.connect(self.path, timeout=5)
        connection.row_factory = sqlite3.Row
        try:
            yield connection
            connection.commit()
        except Exception:
            connection.rollback()
            raise
        finally:
            connection.close()

    def _initialize(self) -> None:
        with self._connect() as db:
            db.execute("PRAGMA journal_mode=WAL")
            db.execute("""CREATE TABLE IF NOT EXISTS memories (
                id TEXT PRIMARY KEY, title TEXT NOT NULL, content TEXT NOT NULL,
                tags TEXT NOT NULL, created_at TEXT NOT NULL, updated_at TEXT NOT NULL
            )""")
            db.execute("""CREATE TABLE IF NOT EXISTS conversations (
                session_id TEXT PRIMARY KEY, title TEXT NOT NULL, messages TEXT NOT NULL,
                updated_at TEXT NOT NULL
            )""")
        try:
            os.chmod(self.path, 0o600)
        except OSError:
            # Windows permissions are governed by the directory's ACL.
            pass

    @staticmethod
    def _now() -> str:
        return datetime.now(UTC).isoformat()

    @staticmethod
    def _memory(row: sqlite3.Row) -> MemoryRecord:
        return MemoryRecord(
            id=UUID(row["id"]),
            title=row["title"],
            content=row["content"],
            tags=json.loads(row["tags"]),
            created_at=row["created_at"],
            updated_at=row["updated_at"],
        )

    def create(self, payload: MemoryCreate) -> MemoryRecord:
        now, memory_id = self._now(), str(uuid4())
        with self._connect() as db:
            db.execute(
                "INSERT INTO memories VALUES (?, ?, ?, ?, ?, ?)",
                (memory_id, payload.title, payload.content, json.dumps(payload.tags), now, now),
            )
            row = db.execute("SELECT * FROM memories WHERE id = ?", (memory_id,)).fetchone()
        return self._memory(row)

    def list(self, query: str | None = None, limit: int = 50) -> list[MemoryRecord]:
        with self._connect() as db:
            if query:
                needle = f"%{query.strip()}%"
                rows = db.execute(
                    """SELECT * FROM memories WHERE title LIKE ? OR content LIKE ? OR tags LIKE ?
                    ORDER BY updated_at DESC LIMIT ?""",
                    (needle, needle, needle, limit),
                ).fetchall()
            else:
                rows = db.execute(
                    "SELECT * FROM memories ORDER BY updated_at DESC LIMIT ?", (limit,)
                ).fetchall()
        return [self._memory(row) for row in rows]

    def update(self, memory_id: UUID, payload: MemoryCreate) -> MemoryRecord | None:
        now = self._now()
        with self._connect() as db:
            cursor = db.execute(
                """UPDATE memories SET title = ?, content = ?, tags = ?, updated_at = ?
                WHERE id = ?""",
                (payload.title, payload.content, json.dumps(payload.tags), now, str(memory_id)),
            )
            if cursor.rowcount == 0:
                return None
            row = db.execute("SELECT * FROM memories WHERE id = ?", (str(memory_id),)).fetchone()
        return self._memory(row)

    def delete(self, memory_id: UUID) -> bool:
        with self._connect() as db:
            cursor = db.execute("DELETE FROM memories WHERE id = ?", (str(memory_id),))
        return cursor.rowcount > 0

    def clear(self) -> int:
        with self._connect() as db:
            cursor = db.execute("DELETE FROM memories")
        return cursor.rowcount

    def save_conversation(self, payload: ConversationSave) -> dict[str, object]:
        now = self._now()
        encoded = json.dumps(payload.messages, ensure_ascii=False)
        with self._connect() as db:
            db.execute(
                """INSERT INTO conversations VALUES (?, ?, ?, ?)
                ON CONFLICT(session_id) DO UPDATE SET title=excluded.title,
                messages=excluded.messages, updated_at=excluded.updated_at""",
                (payload.session_id, payload.title, encoded, now),
            )
        return {"session_id": payload.session_id, "title": payload.title, "updated_at": now}

    def get_conversation(self, session_id: str) -> dict[str, object] | None:
        with self._connect() as db:
            row = db.execute(
                "SELECT * FROM conversations WHERE session_id = ?", (session_id,)
            ).fetchone()
        if row is None:
            return None
        return {
            "session_id": row["session_id"],
            "title": row["title"],
            "messages": json.loads(row["messages"]),
            "updated_at": row["updated_at"],
        }

    def list_conversations(self, limit: int = 50) -> list[dict[str, str]]:
        with self._connect() as db:
            rows = db.execute(
                "SELECT session_id, title, updated_at FROM conversations "
                "ORDER BY updated_at DESC LIMIT ?",
                (limit,),
            ).fetchall()
        return [dict(row) for row in rows]

    def delete_conversation(self, session_id: str) -> bool:
        with self._connect() as db:
            cursor = db.execute("DELETE FROM conversations WHERE session_id = ?", (session_id,))
        return cursor.rowcount > 0

    def clear_conversations(self) -> int:
        with self._connect() as db:
            cursor = db.execute("DELETE FROM conversations")
        return cursor.rowcount

    def export(self) -> dict[str, object]:
        with self._connect() as db:
            memories = db.execute("SELECT * FROM memories ORDER BY created_at").fetchall()
            conversations = db.execute("SELECT * FROM conversations ORDER BY updated_at").fetchall()
        return {
            "format_version": 1,
            "exported_at": self._now(),
            "memories": [self._memory(row).model_dump(mode="json") for row in memories],
            "conversations": [
                {
                    "session_id": row["session_id"],
                    "title": row["title"],
                    "messages": json.loads(row["messages"]),
                    "updated_at": row["updated_at"],
                }
                for row in conversations
            ],
        }
