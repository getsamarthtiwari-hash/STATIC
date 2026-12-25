import json

import httpx
import pytest

from static_core.config import Settings
from static_core.providers.base import ChatMessage, ProviderError
from static_core.providers.ollama import OllamaProvider


@pytest.mark.asyncio
async def test_ollama_provider_returns_chat_result() -> None:
    async def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.path == "/api/chat"
        assert request.read().decode().find('"stream":false') >= 0
        return httpx.Response(
            200,
            json={"model": "test-model", "message": {"content": "Hello from local model"}},
        )

    client = httpx.AsyncClient(
        base_url="http://ollama.test",
        transport=httpx.MockTransport(handler),
    )
    provider = OllamaProvider(Settings(), client=client)
    result = await provider.chat([ChatMessage(role="user", content="Hello")])
    await client.aclose()
    assert result.content == "Hello from local model"
    assert result.model == "test-model"
    assert result.provider == "ollama"


@pytest.mark.asyncio
async def test_ollama_provider_rejects_empty_messages() -> None:
    with pytest.raises(ProviderError):
        await OllamaProvider(Settings()).chat([])


@pytest.mark.asyncio
async def test_ollama_provider_handles_unavailable_service() -> None:
    async def handler(_: httpx.Request) -> httpx.Response:
        return httpx.Response(503)

    client = httpx.AsyncClient(
        base_url="http://ollama.test",
        transport=httpx.MockTransport(handler),
    )
    provider = OllamaProvider(Settings(), client=client)
    with pytest.raises(ProviderError):
        await provider.chat([ChatMessage(role="user", content="Hi")])
    await client.aclose()
