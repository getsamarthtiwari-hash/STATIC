"""Provider protocol and provider-specific errors."""

from typing import Literal, Protocol

from pydantic import BaseModel, ConfigDict, Field


class ChatMessage(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    role: Literal["user", "assistant"]
    content: str = Field(min_length=1, max_length=32000)


class ChatResult(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    content: str
    model: str
    provider: str
    done: bool = True
    context_budget: dict[str, object] | None = None


class ProviderError(RuntimeError):
    """A safe-to-report model-provider failure."""


class ModelProvider(Protocol):
    async def chat(self, messages: list[ChatMessage], *, model: str | None = None) -> ChatResult:
        """Generate text only; this interface has no tool execution method."""

    async def list_models(self) -> list[dict[str, object]]:
        """Return metadata for models installed in the local provider."""

    async def chat_with_image(
        self, messages: list[ChatMessage], image_data: bytes, *, model: str | None = None
    ) -> ChatResult:
        """Analyze one user-selected image without exposing tool execution."""
