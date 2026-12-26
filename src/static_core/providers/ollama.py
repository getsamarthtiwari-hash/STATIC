"""Ollama HTTP adapter. Tool calling is deliberately not exposed."""

import httpx

from static_core.config import Settings
from static_core.prompts import build_ollama_messages
from static_core.providers.base import ChatMessage, ChatResult, ProviderError


class OllamaProvider:
    def __init__(self, settings: Settings, *, client: httpx.AsyncClient | None = None) -> None:
        self._settings = settings
        self._client = client

    async def _request(self, method: str, path: str, **kwargs: object) -> httpx.Response:
        owns_client = self._client is None
        client = self._client or httpx.AsyncClient(
            base_url=self._settings.ollama_base_url,
            timeout=self._settings.request_timeout_seconds,
        )
        try:
            response = await client.request(method, path, **kwargs)
            response.raise_for_status()
            return response
        except (httpx.HTTPError, ValueError) as exc:
            raise ProviderError(
                "The local model service is unavailable or returned an invalid response."
            ) from exc
        finally:
            if owns_client:
                await client.aclose()

    async def list_models(self) -> list[dict[str, object]]:
        response = await self._request("GET", "/api/tags")
        try:
            models = response.json()["models"]
            if not isinstance(models, list):
                raise ValueError("Invalid model list")
            result: list[dict[str, object]] = []
            for item in models:
                if not isinstance(item, dict) or not isinstance(item.get("name"), str):
                    continue
                details = item.get("details") or {}
                if not isinstance(details, dict):
                    details = {}
                result.append(
                    {
                        "name": item["name"],
                        "size_bytes": item.get("size"),
                        "parameter_size": details.get("parameter_size"),
                        "quantization": details.get("quantization_level"),
                        "family": details.get("family"),
                    }
                )
            return result
        except (KeyError, TypeError, ValueError) as exc:
            message = "The local model service returned an unexpected model list."
            raise ProviderError(message) from exc

    async def show_model(self, name: str) -> dict[str, object]:
        """Return Ollama's descriptive metadata for one installed model."""
        if not name or len(name) > 200:
            raise ProviderError("A valid local model name is required.")
        response = await self._request("POST", "/api/show", json={"model": name})
        try:
            data = response.json()
            if not isinstance(data, dict):
                raise ValueError("Invalid model description")
            return data
        except (TypeError, ValueError) as exc:
            raise ProviderError(
                "The local model service returned an unexpected model description."
            ) from exc

    async def chat(self, messages: list[ChatMessage], *, model: str | None = None) -> ChatResult:
        if not messages:
            raise ProviderError("At least one chat message is required.")
        payload = {
            "model": model or self._settings.ollama_model,
            "messages": build_ollama_messages(messages),
            "stream": False,
        }
        response = await self._request("POST", "/api/chat", json=payload)
        try:
            data = response.json()
            content = data["message"]["content"]
            returned_model = data.get("model", payload["model"])
            valid_content = isinstance(content, str) and bool(content.strip())
            if not valid_content or not isinstance(returned_model, str):
                raise ValueError("Invalid model response")
        except (KeyError, TypeError, ValueError) as exc:
            raise ProviderError("The local model service returned an unexpected response.") from exc
        return ChatResult(content=content, model=returned_model, provider="ollama")
    async def chat_with_image(
        self,
        messages: list[ChatMessage],
        image_data: bytes,
        *,
        model: str | None = None,
    ) -> ChatResult:
        """Send one normalized image to the selected local Ollama vision model."""
        import base64

        if not messages or messages[-1].role != "user":
            raise ProviderError("An image must be attached to the latest user message.")
        if not image_data:
            raise ProviderError("The normalized image is empty.")

        ollama_messages = build_ollama_messages(messages)
        ollama_messages[-1]["images"] = [base64.b64encode(image_data).decode("ascii")]
        payload = {
            "model": model or self._settings.ollama_model,
            "messages": ollama_messages,
            "stream": False,
        }
        response = await self._request("POST", "/api/chat", json=payload)
        try:
            data = response.json()
            content = data["message"]["content"]
            returned_model = data.get("model", payload["model"])
            if not isinstance(content, str) or not content.strip():
                raise ValueError("Invalid model response")
            if not isinstance(returned_model, str):
                raise ValueError("Invalid returned model")
        except (KeyError, TypeError, ValueError) as exc:
            raise ProviderError("The local vision model returned an unexpected response.") from exc
        return ChatResult(content=content, model=returned_model, provider="ollama")

