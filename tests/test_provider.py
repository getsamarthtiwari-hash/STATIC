import json

import httpx
import pytest

from static_core.config import Settings
from static_core.providers.base import ChatMessage, ProviderError
from static_core.providers.ollama import OllamaProvider


@pytest.mark.asyncio
async def test_ollama_provider_returns_chat_result_and_trusted_prompt() -> None:
    async def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.path == "/api/chat"
        payload = json.loads(request.content)
        assert payload["stream"] is False
        assert payload["messages"][0]["role"] == "system"
        assert "STATIC" in payload["messages"][0]["content"]
        assert payload["messages"][1]["content"] == "Hello"
        assert payload["model"] == "test-model"
        return httpx.Response(
            200,
            json={"model": "test-model", "message": {"content": "Hello from local model"}},
        )

    client = httpx.AsyncClient(
        base_url="http://ollama.test",
        transport=httpx.MockTransport(handler),
    )
    provider = OllamaProvider(Settings(), client=client)
    result = await provider.chat([ChatMessage(role="user", content="Hello")], model="test-model")
    await client.aclose()
    assert result.content == "Hello from local model"
    assert result.model == "test-model"
    assert result.provider == "ollama"


@pytest.mark.asyncio
async def test_ollama_provider_lists_model_metadata() -> None:
    async def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.path == "/api/tags"
        return httpx.Response(
            200,
            json={
                "models": [
                    {
                        "name": "qwen2.5:7b",
                        "size": 1234,
                        "details": {
                            "parameter_size": "7B",
                            "quantization_level": "Q4_K_M",
                            "family": "qwen2",
                        },
                    }
                ]
            },
        )

    client = httpx.AsyncClient(
        base_url="http://ollama.test",
        transport=httpx.MockTransport(handler),
    )
    models = await OllamaProvider(Settings(), client=client).list_models()
    await client.aclose()
    assert models[0]["name"] == "qwen2.5:7b"
    assert models[0]["parameter_size"] == "7B"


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


@pytest.mark.asyncio
async def test_ollama_provider_reads_model_description() -> None:
    async def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.path == "/api/show"
        assert json.loads(request.content) == {"model": "vision-model"}
        return httpx.Response(
            200,
            json={
                "capabilities": ["completion", "vision"],
                "model_info": {"llama.context_length": 32768},
            },
        )

    client = httpx.AsyncClient(
        base_url="http://ollama.test",
        transport=httpx.MockTransport(handler),
    )
    result = await OllamaProvider(Settings(), client=client).show_model("vision-model")
    await client.aclose()

    assert result["capabilities"] == ["completion", "vision"]
    assert result["model_info"]["llama.context_length"] == 32768


@pytest.mark.asyncio
async def test_ollama_provider_rejects_invalid_model_description() -> None:
    async def handler(_: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json=[])

    client = httpx.AsyncClient(
        base_url="http://ollama.test",
        transport=httpx.MockTransport(handler),
    )
    with pytest.raises(ProviderError):
        await OllamaProvider(Settings(), client=client).show_model("model")
    await client.aclose()


@pytest.mark.asyncio
async def test_ollama_provider_sends_base64_image_only_with_explicit_vision_call() -> None:
    import base64

    image = b"normalized-image-bytes"

    async def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.path == "/api/chat"
        payload = json.loads(request.content)
        assert payload["model"] == "vision-model"
        assert payload["stream"] is False
        assert payload["messages"][-1]["content"] == "Describe this image."
        assert payload["messages"][-1]["images"] == [base64.b64encode(image).decode("ascii")]
        assert "images" not in payload["messages"][0]
        return httpx.Response(
            200,
            json={"model": "vision-model", "message": {"content": "A test image."}},
        )

    client = httpx.AsyncClient(
        base_url="http://ollama.test",
        transport=httpx.MockTransport(handler),
    )
    provider = OllamaProvider(Settings(), client=client)
    result = await provider.chat_with_image(
        [ChatMessage(role="user", content="Describe this image.")],
        image,
        model="vision-model",
    )
    await client.aclose()

    assert result.content == "A test image."
    assert result.model == "vision-model"
    assert result.provider == "ollama"


@pytest.mark.asyncio
async def test_ollama_provider_rejects_image_without_latest_user_message() -> None:
    with pytest.raises(ProviderError, match="latest user"):
        await OllamaProvider(Settings()).chat_with_image(
            [ChatMessage(role="assistant", content="not a user turn")],
            b"image",
        )
