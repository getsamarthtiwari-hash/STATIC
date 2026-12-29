import json
import sqlite3
import sys

import pytest

from static_core.storage_crypto import EncryptedPayloadCodec, StorageCryptoError
from static_core.storage_migrate_cli import main as migration_cli_main
from static_core.storage_migration import StorageMigrationError, migrate_sqlite_store


class _TestKeyProvider:
    def __init__(self, key: bytes):
        self.key = key

    def load_or_create(self) -> bytes:
        return self.key


def _codec(key: bytes = b"m" * 32) -> EncryptedPayloadCodec:
    return EncryptedPayloadCodec(_TestKeyProvider(key))


def test_task_migration_creates_verified_encrypted_copy_and_preserves_source(tmp_path):
    source = tmp_path / "tasks.db"
    destination = tmp_path / "tasks-encrypted.db"
    payload = json.dumps({"task_id": "abc", "title": "private task"})
    with sqlite3.connect(source) as db:
        db.execute(
            "CREATE TABLE tasks (task_id TEXT PRIMARY KEY, created_at TEXT NOT NULL, "
            "updated_at TEXT NOT NULL, payload TEXT NOT NULL)"
        )
        db.execute(
            "INSERT INTO tasks VALUES (?, ?, ?, ?)",
            ("abc", "2026-01-01", "2026-01-01", payload),
        )

    assert (
        migrate_sqlite_store(source, destination, store="tasks", codec=_codec(), confirmed=True)
        == 1
    )
    with sqlite3.connect(source) as db:
        assert db.execute("SELECT payload FROM tasks").fetchone()[0] == payload
    with sqlite3.connect(destination) as db:
        encrypted = db.execute("SELECT payload FROM tasks").fetchone()[0]
    assert "private task" not in encrypted
    assert (
        _codec().decrypt(encrypted, store="tasks", schema_version=1, record_id="abc").decode()
        == payload
    )


def test_memory_migration_encrypts_memory_and_conversation_fields(tmp_path):
    source = tmp_path / "memory.db"
    destination = tmp_path / "memory-encrypted.db"
    with sqlite3.connect(source) as db:
        db.execute(
            "CREATE TABLE memories (id TEXT PRIMARY KEY, title TEXT NOT NULL, "
            "content TEXT NOT NULL, tags TEXT NOT NULL, created_at TEXT NOT NULL, "
            "updated_at TEXT NOT NULL)"
        )
        db.execute(
            "CREATE TABLE conversations (session_id TEXT PRIMARY KEY, title TEXT NOT NULL, "
            "messages TEXT NOT NULL, updated_at TEXT NOT NULL)"
        )
        db.execute(
            "INSERT INTO memories VALUES (?, ?, ?, ?, ?, ?)",
            ("mem-1", "private title", "private content", '["secret-tag"]', "now", "now"),
        )
        db.execute(
            "INSERT INTO conversations VALUES (?, ?, ?, ?)",
            ("session-1", "private chat", '[{"role":"user","content":"secret message"}]', "now"),
        )

    codec = _codec()
    assert (
        migrate_sqlite_store(source, destination, store="memory", codec=codec, confirmed=True) == 2
    )
    with sqlite3.connect(destination) as db:
        memory = db.execute("SELECT title, content, tags FROM memories").fetchone()
        conversation = db.execute("SELECT title, messages FROM conversations").fetchone()
    assert all("private" not in value and "secret" not in value for value in memory)
    assert all("private" not in value and "secret" not in value for value in conversation)
    assert (
        codec.decrypt(
            memory[1], store="memories", schema_version=1, record_id="mem-1:content"
        ).decode()
        == "private content"
    )
    assert json.loads(
        codec.decrypt(
            conversation[1],
            store="conversations",
            schema_version=1,
            record_id="session-1:messages",
        )
    ) == [{"role": "user", "content": "secret message"}]


def test_migration_requires_confirmation_and_never_overwrites_destination(tmp_path):
    source = tmp_path / "tasks.db"
    destination = tmp_path / "already-there.db"
    with sqlite3.connect(source) as db:
        db.execute(
            "CREATE TABLE tasks (task_id TEXT PRIMARY KEY, created_at TEXT NOT NULL, "
            "updated_at TEXT NOT NULL, payload TEXT NOT NULL)"
        )
    with pytest.raises(StorageMigrationError, match="confirmation"):
        migrate_sqlite_store(source, destination, store="tasks", codec=_codec())
    destination.write_bytes(b"preserve me")
    with pytest.raises(StorageMigrationError, match="already exists"):
        migrate_sqlite_store(source, destination, store="tasks", codec=_codec(), confirmed=True)
    assert destination.read_bytes() == b"preserve me"


def test_migration_rejects_wrong_key_and_keeps_source(tmp_path):
    source = tmp_path / "tasks.db"
    destination = tmp_path / "encrypted.db"
    with sqlite3.connect(source) as db:
        db.execute(
            "CREATE TABLE tasks (task_id TEXT PRIMARY KEY, created_at TEXT NOT NULL, "
            "updated_at TEXT NOT NULL, payload TEXT NOT NULL)"
        )
        db.execute("INSERT INTO tasks VALUES (?, ?, ?, ?)", ("x", "now", "now", '{"safe":true}'))
    migrate_sqlite_store(source, destination, store="tasks", codec=_codec(), confirmed=True)
    with sqlite3.connect(destination) as db:
        encrypted = db.execute("SELECT payload FROM tasks").fetchone()[0]
    with pytest.raises(StorageCryptoError):
        _codec(b"w" * 32).decrypt(encrypted, store="tasks", schema_version=1, record_id="x")
    with sqlite3.connect(source) as db:
        assert db.execute("SELECT payload FROM tasks").fetchone()[0] == '{"safe":true}'


def test_migration_cli_requires_explicit_confirmation(monkeypatch, capsys):
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "static-storage-migrate",
            "--store",
            "tasks",
            "--source",
            "source.db",
            "--destination",
            "destination.db",
        ],
    )
    assert migration_cli_main() == 2
    assert "--confirm-migration" in capsys.readouterr().err
