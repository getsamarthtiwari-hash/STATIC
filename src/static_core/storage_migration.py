"""Explicit, non-destructive migration of legacy SQLite stores to encrypted payloads.

The source database is never modified. A verified encrypted copy is published only
when the destination does not already exist and the caller explicitly confirms.
"""

from __future__ import annotations

import os
import sqlite3
import tempfile
from contextlib import closing
from pathlib import Path
from typing import Literal

from static_core.storage_crypto import EncryptedPayloadCodec, StorageCryptoError

StoreKind = Literal["memory", "tasks"]


class StorageMigrationError(RuntimeError):
    """A legacy storage migration could not be completed safely."""


def migrate_sqlite_store(
    source_path: str | Path,
    destination_path: str | Path,
    *,
    store: StoreKind,
    codec: EncryptedPayloadCodec,
    confirmed: bool = False,
) -> int:
    """Create a verified encrypted copy, leaving the plaintext source untouched.

    Returns the number of payload records encrypted. The destination must not
    exist. Publication uses a same-volume hard link, which fails rather than
    replacing a destination created concurrently.
    """
    source = Path(source_path).expanduser().resolve()
    destination = Path(destination_path).expanduser().resolve()
    if not confirmed:
        raise StorageMigrationError("Explicit confirmation is required for migration.")
    if store not in {"memory", "tasks"}:
        raise StorageMigrationError("Unsupported storage type.")
    if source == destination:
        raise StorageMigrationError("Source and destination must be different files.")
    if not source.is_file():
        raise StorageMigrationError("The source database does not exist.")
    if destination.exists():
        raise StorageMigrationError("The destination already exists; it will not be replaced.")
    if not destination.parent.is_dir():
        raise StorageMigrationError("The destination directory must already exist.")

    descriptor, temporary_name = tempfile.mkstemp(
        prefix=f".{destination.name}.", suffix=".migration", dir=destination.parent
    )
    os.close(descriptor)
    temporary = Path(temporary_name)
    count = 0
    try:
        with closing(sqlite3.connect(source)) as source_db:
            integrity = source_db.execute("PRAGMA integrity_check").fetchone()
            if integrity is None or integrity[0] != "ok":
                raise StorageMigrationError("The source database failed its integrity check.")
            with closing(sqlite3.connect(temporary)) as target_db:
                source_db.backup(target_db)
                target_db.execute("PRAGMA journal_mode=DELETE")
                target_db.execute("BEGIN IMMEDIATE")
                if store == "tasks":
                    count = _migrate_tasks(target_db, codec)
                else:
                    count = _migrate_memory(target_db, codec)
                target_db.commit()
                _verify_encrypted_copy(target_db, store, codec)
                target_integrity = target_db.execute("PRAGMA integrity_check").fetchone()
                if target_integrity is None or target_integrity[0] != "ok":
                    raise StorageMigrationError("The encrypted copy failed its integrity check.")

        with temporary.open("r+b") as stream:
            stream.flush()
            os.fsync(stream.fileno())
        try:
            if os.name == "nt":
                # Windows rename is atomic on the same volume and refuses an
                # existing destination instead of replacing it.
                os.rename(temporary, destination)
            else:
                # POSIX rename may replace an existing file; hard-link creation
                # is atomic and fails if the destination already exists.
                os.link(temporary, destination)
        except FileExistsError as exc:
            raise StorageMigrationError(
                "The destination appeared during migration; no existing file was replaced."
            ) from exc
        # On Windows os.rename moves the temporary path; on POSIX the hard link
        # leaves it in place. Cleanup is therefore intentionally idempotent.
        temporary.unlink(missing_ok=True)
        return count
    except StorageMigrationError:
        raise
    except (OSError, sqlite3.Error, StorageCryptoError, ValueError, TypeError) as exc:
        message = "Encrypted migration failed; the source was preserved."
        raise StorageMigrationError(message) from exc
    finally:
        try:
            temporary.unlink(missing_ok=True)
        except OSError:
            pass


def _migrate_tasks(db: sqlite3.Connection, codec: EncryptedPayloadCodec) -> int:
    count = 0
    rows = db.execute("SELECT task_id, payload FROM tasks").fetchall()
    for task_id, payload in rows:
        encrypted = codec.encrypt(
            payload.encode("utf-8"),
            store="tasks",
            schema_version=1,
            record_id=task_id,
        )
        if (
            codec.decrypt(encrypted, store="tasks", schema_version=1, record_id=task_id).decode(
                "utf-8"
            )
            != payload
        ):
            raise StorageMigrationError("Task payload verification failed.")
        db.execute("UPDATE tasks SET payload = ? WHERE task_id = ?", (encrypted, task_id))
        count += 1
    return count


def _migrate_memory(db: sqlite3.Connection, codec: EncryptedPayloadCodec) -> int:
    count = 0
    for memory_id, title, content, tags in db.execute(
        "SELECT id, title, content, tags FROM memories"
    ).fetchall():
        values = {
            "title": title,
            "content": content,
            "tags": tags,
        }
        encrypted = {
            field: codec.encrypt(
                value.encode("utf-8"),
                store="memories",
                schema_version=1,
                record_id=f"{memory_id}:{field}",
            )
            for field, value in values.items()
        }
        for field, value in values.items():
            recovered = codec.decrypt(
                encrypted[field],
                store="memories",
                schema_version=1,
                record_id=f"{memory_id}:{field}",
            ).decode("utf-8")
            if recovered != value:
                raise StorageMigrationError("Memory payload verification failed.")
        db.execute(
            "UPDATE memories SET title = ?, content = ?, tags = ? WHERE id = ?",
            (encrypted["title"], encrypted["content"], encrypted["tags"], memory_id),
        )
        count += 1

    for session_id, title, messages in db.execute(
        "SELECT session_id, title, messages FROM conversations"
    ).fetchall():
        encrypted_title = codec.encrypt(
            title.encode("utf-8"),
            store="conversations",
            schema_version=1,
            record_id=f"{session_id}:title",
        )
        encrypted_messages = codec.encrypt(
            messages.encode("utf-8"),
            store="conversations",
            schema_version=1,
            record_id=f"{session_id}:messages",
        )
        if (
            codec.decrypt(
                encrypted_title,
                store="conversations",
                schema_version=1,
                record_id=f"{session_id}:title",
            ).decode("utf-8")
            != title
        ):
            raise StorageMigrationError("Conversation title verification failed.")
        if (
            codec.decrypt(
                encrypted_messages,
                store="conversations",
                schema_version=1,
                record_id=f"{session_id}:messages",
            ).decode("utf-8")
            != messages
        ):
            raise StorageMigrationError("Conversation messages verification failed.")
        db.execute(
            "UPDATE conversations SET title = ?, messages = ? WHERE session_id = ?",
            (encrypted_title, encrypted_messages, session_id),
        )
        count += 1
    return count


def _verify_encrypted_copy(
    db: sqlite3.Connection, store: StoreKind, codec: EncryptedPayloadCodec
) -> None:
    if store == "tasks":
        rows = db.execute("SELECT task_id, payload FROM tasks").fetchall()
        for task_id, payload in rows:
            codec.decrypt(payload, store="tasks", schema_version=1, record_id=task_id)
        return
    for memory_id, title, content, tags in db.execute(
        "SELECT id, title, content, tags FROM memories"
    ):
        for field, value in (("title", title), ("content", content), ("tags", tags)):
            codec.decrypt(
                value,
                store="memories",
                schema_version=1,
                record_id=f"{memory_id}:{field}",
            )
    for session_id, title, messages in db.execute(
        "SELECT session_id, title, messages FROM conversations"
    ):
        for field, value in (("title", title), ("messages", messages)):
            codec.decrypt(
                value,
                store="conversations",
                schema_version=1,
                record_id=f"{session_id}:{field}",
            )
