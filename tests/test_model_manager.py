import pytest

from static_core.model_manager import ModelInfo, ModelManager


class FakeProvider:
    async def list_models(self) -> list[ModelInfo]:
        return [ModelInfo(name="qwen2.5:7b"), ModelInfo(name="llama3.2")]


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
