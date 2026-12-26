import pytest

from static_core.model_manager import ModelInfo, ModelManager


class FakeProvider:
    async def list_models(self) -> list[ModelInfo]:
        return [ModelInfo(name="qwen2.5:7b"), ModelInfo(name="llama3.2")]

    async def show_model(self, name: str) -> dict[str, object]:
        assert name == "qwen2.5:7b"
        return {
            "capabilities": ["completion", "vision"],
            "model_info": {
                "qwen.context_length": 32768,
                "qwen.other_context_length": 65536,
            },
        }


@pytest.mark.asyncio
async def test_model_manager_lists_and_selects_installed_model() -> None:
    manager = ModelManager(FakeProvider(), "llama3.2")  # type: ignore[arg-type]
    assert len(await manager.list_models()) == 2
    assert await manager.select_model("qwen2.5:7b") == "qwen2.5:7b"
    assert manager.selected_model == "qwen2.5:7b"


@pytest.mark.asyncio
async def test_model_manager_rejects_uninstalled_model() -> None:
    manager = ModelManager(FakeProvider(), "llama3.2")  # type: ignore[arg-type]
    with pytest.raises(ValueError):
        await manager.select_model("not-installed")


@pytest.mark.asyncio
async def test_model_manager_rejects_invalid_provider_metadata() -> None:
    from static_core.providers.base import ProviderError

    class InvalidProvider:
        async def list_models(self):
            return [{"name": "broken-model", "size_bytes": -1}]

    manager = ModelManager(InvalidProvider(), "llama3.2")  # type: ignore[arg-type]
    with pytest.raises(ProviderError):
        await manager.list_models()


@pytest.mark.asyncio
async def test_model_manager_builds_conservative_provider_reported_profile() -> None:
    manager = ModelManager(FakeProvider(), "llama3.2")  # type: ignore[arg-type]

    profile = await manager.capability_profile("qwen2.5:7b")

    assert profile.provider == "ollama"
    assert profile.model_name == "qwen2.5:7b"
    assert profile.local is True
    assert profile.context_window_tokens == 32768
    assert profile.supports_vision is True
    assert profile.supports_structured_output is False
    assert profile.estimated_vram_gb is None


@pytest.mark.asyncio
async def test_model_manager_does_not_inspect_uninstalled_model() -> None:
    provider = FakeProvider()
    provider.show_model = fail_if_called  # type: ignore[method-assign]
    manager = ModelManager(provider, "llama3.2")  # type: ignore[arg-type]

    with pytest.raises(ValueError, match="not installed"):
        await manager.capability_profile("not-installed")


async def fail_if_called(_: str) -> dict[str, object]:
    raise AssertionError("show_model must not be called for an uninstalled model")


@pytest.mark.asyncio
async def test_model_manager_ignores_malformed_or_unknown_capability_metadata() -> None:
    class MalformedProvider(FakeProvider):
        async def show_model(self, name: str) -> dict[str, object]:
            return {
                "capabilities": ["vision", 42],
                "model_info": {
                    "llama.context_length": "32768",
                    "other.context_length": True,
                },
            }

    manager = ModelManager(MalformedProvider(), "llama3.2")  # type: ignore[arg-type]
    profile = await manager.capability_profile("qwen2.5:7b")

    assert profile.context_window_tokens is None
    assert profile.supports_vision is False
    assert profile.supports_structured_output is False


@pytest.mark.asyncio
async def test_model_manager_caches_profile_until_model_selection_changes() -> None:
    class CountingProvider(FakeProvider):
        def __init__(self):
            self.show_calls = 0

        async def show_model(self, name: str) -> dict[str, object]:
            self.show_calls += 1
            return await super().show_model(name)

    provider = CountingProvider()
    manager = ModelManager(provider, "llama3.2")  # type: ignore[arg-type]

    await manager.capability_profile("qwen2.5:7b")
    await manager.capability_profile("qwen2.5:7b")
    assert provider.show_calls == 1

    await manager.select_model("llama3.2")
    await manager.capability_profile("qwen2.5:7b")
    assert provider.show_calls == 2
