"""Runtime model discovery and explicit model selection for Ollama."""

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from static_core.model_capabilities import ModelCapabilityProfile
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
        self._profile_cache: dict[str, ModelCapabilityProfile] = {}

    @property
    def selected_model(self) -> str:
        return self._selected_model

    async def list_models(self) -> list[ModelInfo]:
        raw_models = await self._provider.list_models()
        try:
            return [ModelInfo.model_validate(item) for item in raw_models]
        except ValidationError as exc:
            raise ProviderError("The local model service returned invalid model metadata.") from exc

    async def capability_profile(self, name: str) -> ModelCapabilityProfile:
        """Build or reuse a conservative profile for one exact installed model."""
        if not name or len(name) > 200:
            raise ValueError("A valid installed model name is required.")
        installed = await self.list_models()
        if name not in {model.name for model in installed}:
            self._profile_cache.pop(name, None)
            raise ValueError("That model is not installed in the local Ollama instance.")
        cached = self._profile_cache.get(name)
        if cached is not None:
            return cached
        profile = await self._profile_for_installed(name)
        self._profile_cache[name] = profile
        return profile

    async def capability_profiles(self) -> list[ModelCapabilityProfile]:
        """Inspect all installed models after fetching the installed list only once."""
        installed = await self.list_models()
        profiles = []
        for model in installed:
            profile = self._profile_cache.get(model.name)
            if profile is None:
                profile = await self._profile_for_installed(model.name)
                self._profile_cache[model.name] = profile
            profiles.append(profile)
        return profiles

    async def _profile_for_installed(self, name: str) -> ModelCapabilityProfile:
        """Build a profile from provider metadata after the caller verified installation.

        Ollama-reported capabilities are advisory declarations, not runtime proof.
        Context length is accepted only from positive integer model_info entries.
        VRAM and structured-output support remain unknown unless STATIC later gains
        a reliable, independently validated source for those properties.
        """
        raw = await self._provider.show_model(name)
        capabilities = raw.get("capabilities", [])
        if not isinstance(capabilities, list) or any(
            not isinstance(item, str) for item in capabilities
        ):
            capabilities = []

        model_info = raw.get("model_info", {})
        if not isinstance(model_info, dict):
            model_info = {}
        context_lengths = [
            value
            for key, value in model_info.items()
            if isinstance(key, str)
            and key.endswith(".context_length")
            and isinstance(value, int)
            and not isinstance(value, bool)
            and value > 0
        ]
        context_window = min(context_lengths) if context_lengths else None

        return ModelCapabilityProfile(
            provider="ollama",
            model_name=name,
            local=True,
            context_window_tokens=context_window,
            supports_vision="vision" in capabilities,
            supports_structured_output=False,
            estimated_vram_gb=None,
        )

    async def select_model(self, name: str) -> str:
        if not name or len(name) > 200:
            raise ValueError("A valid installed model name is required.")
        installed = await self.list_models()
        if name not in {model.name for model in installed}:
            raise ValueError("That model is not installed in the local Ollama instance.")
        self._selected_model = name
        self._profile_cache.clear()
        return name
