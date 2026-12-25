import pytest

from static_core.coordinator import Coordinator
from static_core.providers.base import ChatMessage, ChatResult


class FakeProvider:
    async def chat(self, messages: list[ChatMessage], *, model: str | None = None) -> ChatResult:
        return ChatResult(content="test response", model=model or "fake", provider="fake")


@pytest.mark.asyncio
async def test_coordinator_routes_chat_to_provider() -> None:
    coordinator = Coordinator(provider=FakeProvider())
    result = await coordinator.chat([ChatMessage(role="user", content="hello")])
    assert result.content == "test response"


@pytest.mark.asyncio
async def test_coordinator_requires_provider() -> None:
    coordinator = Coordinator()
    with pytest.raises(RuntimeError):
        await coordinator.chat([ChatMessage(role="user", content="hello")])
