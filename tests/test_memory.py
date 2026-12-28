import pytest
from pydantic import ValidationError

from static_core.memory import ConversationSave, MemoryCreate, SQLiteMemoryStore


def test_memory_create_search_delete_and_export(tmp_path):
    store = SQLiteMemoryStore(str(tmp_path / "memory.db"))
    record = store.create(
        MemoryCreate(title="Project", content="STATIC uses local storage", tags=["Work"])
    )
    assert record.tags == ["work"]
    assert store.list(query="local")[0].id == record.id
    updated = store.update(
        record.id, MemoryCreate(title="Project updated", content="New local details")
    )
    assert updated is not None
    assert updated.title == "Project updated"
    exported = store.export()
    assert exported["memories"][0]["title"] == "Project updated"
    assert store.delete(record.id)
    assert not store.delete(record.id)


def test_clear_only_removes_memories_not_conversations(tmp_path):
    store = SQLiteMemoryStore(str(tmp_path / "memory.db"))
    store.create(MemoryCreate(title="Note", content="Keep this"))
    store.save_conversation(
        ConversationSave(
            session_id="session_1",
            title="Chat",
            messages=[{"role": "user", "content": "hello"}],
        )
    )
    assert store.clear() == 1
    assert store.get_conversation("session_1") is not None
    assert store.list() == []


def test_conversation_round_trip_and_delete(tmp_path):
    store = SQLiteMemoryStore(str(tmp_path / "memory.db"))
    payload = ConversationSave(
        session_id="chat-1",
        title="A chat",
        messages=[
            {"role": "user", "content": "hello"},
            {"role": "assistant", "content": "hi"},
        ],
    )
    store.save_conversation(payload)
    assert store.get_conversation("chat-1")["messages"][1]["content"] == "hi"
    assert store.list_conversations()[0]["session_id"] == "chat-1"
    assert store.delete_conversation("chat-1")
    assert store.get_conversation("chat-1") is None


def test_rejects_invalid_roles_and_extra_message_fields():
    with pytest.raises(ValidationError):
        ConversationSave(session_id="s", title="t", messages=[{"role": "system", "content": "x"}])
    with pytest.raises(ValidationError):
        ConversationSave(
            session_id="s",
            title="t",
            messages=[{"role": "user", "content": "x", "extra": "y"}],
        )


def test_rejects_blank_memory_and_invalid_tags():
    with pytest.raises(ValidationError):
        MemoryCreate(title=" ", content="x")
    with pytest.raises(ValidationError):
        MemoryCreate(title="x", content="y", tags=[" "])


class MemoryKeyProvider:
    def __init__(self, key: bytes) -> None:
        self.key = key

    def load_or_create(self) -> bytes:
        return self.key


def test_encrypted_memory_and_conversations_hide_plaintext_and_reopen(tmp_path):
    from static_core.storage_crypto import EncryptedPayloadCodec

    path = tmp_path / "private.db"
    codec = EncryptedPayloadCodec(MemoryKeyProvider(b"m" * 32))
    store = SQLiteMemoryStore(str(path), codec=codec)
    record = store.create(
        MemoryCreate(title="Confidential title", content="Confidential content", tags=["private"])
    )
    store.save_conversation(
        ConversationSave(
            session_id="private-chat",
            title="Confidential conversation",
            messages=[{"role": "user", "content": "Secret message body"}],
        )
    )
    raw = path.read_bytes()
    for secret in (b"Confidential title", b"Confidential content", b"Secret message body"):
        assert secret not in raw

    reopened = SQLiteMemoryStore(
        str(path), codec=EncryptedPayloadCodec(MemoryKeyProvider(b"m" * 32))
    )
    assert reopened.list(query="Confidential")[0].id == record.id
    conversation = reopened.get_conversation("private-chat")
    assert conversation["messages"][0]["content"] == "Secret message body"
    assert reopened.export()["conversations"][0]["title"] == "Confidential conversation"


def test_encrypted_memory_rejects_wrong_key_and_legacy_plaintext(tmp_path):
    from static_core.storage_crypto import EncryptedPayloadCodec

    path = tmp_path / "memory.db"
    SQLiteMemoryStore(str(path)).create(MemoryCreate(title="Legacy", content="Plaintext"))
    with pytest.raises(ValueError, match="explicit migration"):
        SQLiteMemoryStore(str(path), codec=EncryptedPayloadCodec(MemoryKeyProvider(b"x" * 32)))

    encrypted_path = tmp_path / "encrypted.db"
    SQLiteMemoryStore(
        str(encrypted_path), codec=EncryptedPayloadCodec(MemoryKeyProvider(b"a" * 32))
    ).create(MemoryCreate(title="Protected", content="Protected body"))
    with pytest.raises(ValueError, match="explicit migration"):
        SQLiteMemoryStore(
            str(encrypted_path), codec=EncryptedPayloadCodec(MemoryKeyProvider(b"b" * 32))
        )
