"""Runtime model discovery and explicit model selection for Ollama."""

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from static_core.providers.base import ProviderError
from static_core.providers.ollama import OllamaProvider


class ModelInfo(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    name: str = Field(min_length=1, max_length=200)
    size_bytes: int | None = Field(default=None, ge=0)
    parameter_size: str | None = None
    quantization: str | None = None
    family: str | None = None


class ModelManager:
    """Lists locally installed models and selects only exact installed names."""

    def __init__(self, provider: OllamaProvider, default_model: str) -> None:
        self._provider = provider
        self._selected_model = default_model

    @property
    def selected_model(self) -> str:
        return self._selected_model

    async def list_models(self) -> list[ModelInfo]:
        raw_models = await self._provider.list_models()
        try:
            return [ModelInfo.model_validate(item) for item in raw_models]
        except ValidationError as exc:
            raise ProviderError("The local model service returned invalid model metadata.") from exc

    async def select_model(self, name: str) -> str:
        if not name or len(name) > 200:
            raise ValueError("A valid installed model name is required.")
        installed = await self.list_models()
        if name not in {model.name for model in installed}:
            raise ValueError("That model is not installed in the local Ollama instance.")
        self._selected_model = name
        return name
