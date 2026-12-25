"""Ollama HTTP adapter. Tool calling is deliberately not exposed."""

import httpx

from static_core.config import Settings
from static_core.providers.base import ChatMessage, ChatResult, ProviderError


class OllamaProvider:
    def __init__(self, settings: Settings, *, client: httpx.AsyncClient | None = None) -> None:
        self._settings = settings
        self._client = client

    async def chat(self, messages: list[ChatMessage]) -> ChatResult:
        if not messages:
            raise ProviderError("At least one chat message is required.")
        payload = {
            "model": self._settings.ollama_model,
            "messages": [message.model_dump() for message in messages],
            "stream": False,
        }
        owns_client = self._client is None
        client = self._client or httpx.AsyncClient(
            base_url=self._settings.ollama_base_url,
            timeout=self._settings.request_timeout_seconds,
        )
        try:
            response = await client.post("/api/chat", json=payload)
            response.raise_for_status()
            data = response.json()
        except (httpx.HTTPError, ValueError) as exc:
            raise ProviderError(
                "The local model service is unavailable or returned an invalid response."
            ) from exc
        finally:
            if owns_client:
                await client.aclose()
        try:
            content = data["message"]["content"]
            model = data.get("model", self._settings.ollama_model)
            if not isinstance(content, str) or not content.strip() or not isinstance(model, str):
                raise ValueError("Invalid model response")
        except (KeyError, TypeError, ValueError) as exc:
            raise ProviderError("The local model service returned an unexpected response.") from exc
        return ChatResult(content=content, model=model, provider="ollama")
