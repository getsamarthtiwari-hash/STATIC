from static_core.assistant import AssistantError, AssistantService
from static_core.memory import SQLiteMemoryStore
from static_core.providers.base import ChatMessage, ChatResult


class FakeCoordinator:
    async def chat(self, messages):
        return ChatResult(content="reply", model="local-model", provider="fake")


async def test_assistant_responds_without_implicit_persistence(tmp_path) -> None:
    store = SQLiteMemoryStore(str(tmp_path / "memory.db"))
    service = AssistantService(FakeCoordinator(), store)
    result = await service.respond([ChatMessage(role="user", content="Hello")])
    assert result.content == "reply"
    assert result.saved is False
    assert store.list_conversations() == []


async def test_assistant_persists_only_when_explicitly_requested(tmp_path) -> None:
    store = SQLiteMemoryStore(str(tmp_path / "memory.db"))
    service = AssistantService(FakeCoordinator(), store)
    messages = [
        ChatMessage(role="user", content="Remember this conversation"),
        ChatMessage(role="assistant", content="Previous reply"),
        ChatMessage(role="user", content="One more question"),
    ]
    result = await service.respond(messages, persist=True)
    assert result.saved is True
    assert result.session_id is not None
    saved = store.get_conversation(result.session_id)
    assert saved is not None
    assert len(saved["messages"]) == 4


async def test_assistant_refuses_persistence_when_memory_disabled() -> None:
    service = AssistantService(FakeCoordinator())
    try:
        await service.respond([ChatMessage(role="user", content="Hello")], persist=True)
    except AssistantError as exc:
        assert "disabled" in str(exc)
    else:
        raise AssertionError("Persistence must fail closed when memory is disabled.")
