import pytest

from static_core.coordinator import Coordinator
from static_core.model_capabilities import ModelCapabilityProfile
from static_core.providers.base import ChatMessage, ChatResult, ProviderError


class FakeProvider:
    def __init__(self):
        self.messages = None

    async def chat(self, messages: list[ChatMessage], *, model: str | None = None) -> ChatResult:
        self.messages = messages
        return ChatResult(content="test response", model=model or "fake", provider="fake")


class FakeModelManager:
    selected_model = "local-model"

    def __init__(self, context_window=10000):
        self.context_window = context_window

    async def capability_profile(self, name):
        return ModelCapabilityProfile(
            provider="ollama",
            model_name=name,
            context_window_tokens=self.context_window,
        )


@pytest.mark.asyncio
async def test_coordinator_routes_chat_to_provider() -> None:
    provider = FakeProvider()
    coordinator = Coordinator(provider=provider, model_manager=FakeModelManager())
    result = await coordinator.chat([ChatMessage(role="user", content="hello")])
    assert result.content == "test response"
    assert result.context_budget is not None
    assert result.context_budget["dropped_message_count"] == 0


@pytest.mark.asyncio
async def test_coordinator_budgets_old_history_and_reports_exact_indices() -> None:
    provider = FakeProvider()
    coordinator = Coordinator(provider=provider, model_manager=FakeModelManager(2100))
    messages = [
        ChatMessage(role="user", content="old question " * 100),
        ChatMessage(role="assistant", content="old answer " * 100),
        ChatMessage(role="user", content="latest request"),
    ]

    result = await coordinator.chat(messages)

    assert provider.messages == [messages[-1]]
    assert result.context_budget is not None
    assert result.context_budget["kept_message_indices"] == [2]
    assert result.context_budget["dropped_message_count"] == 2


@pytest.mark.asyncio
async def test_coordinator_fails_closed_when_context_window_is_unknown() -> None:
    provider = FakeProvider()
    coordinator = Coordinator(provider=provider, model_manager=FakeModelManager(None))
    with pytest.raises(ProviderError, match="will not guess"):
        await coordinator.chat([ChatMessage(role="user", content="hello")])
    assert provider.messages is None


@pytest.mark.asyncio
async def test_coordinator_requires_provider() -> None:
    coordinator = Coordinator()
    with pytest.raises(RuntimeError):
        await coordinator.chat([ChatMessage(role="user", content="hello")])
