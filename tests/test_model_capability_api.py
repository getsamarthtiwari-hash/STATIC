import httpx
import pytest

from static_core.api import app, model_manager
from static_core.model_capabilities import ModelCapabilityProfile


@pytest.fixture
async def client():
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as test_client:
        yield test_client


@pytest.mark.asyncio
async def test_model_capabilities_endpoint_returns_advisory_profile(
    client: httpx.AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    async def fake_profile(name: str) -> ModelCapabilityProfile:
        assert name == "vision-model"
        return ModelCapabilityProfile(
            provider="ollama",
            model_name=name,
            context_window_tokens=32768,
            supports_vision=True,
        )

    monkeypatch.setattr(model_manager, "capability_profile", fake_profile)
    response = await client.get(
        "/v1/models/capabilities", params={"name": "vision-model"}
    )

    assert response.status_code == 200
    payload = response.json()
    assert payload["profile"]["supports_vision"] is True
    assert payload["profile"]["estimated_vram_gb"] is None
    assert payload["capabilities_are_advisory"] is True
    assert payload["source"] == "ollama_reported_metadata"


@pytest.mark.asyncio
async def test_model_capabilities_endpoint_rejects_uninstalled_model(
    client: httpx.AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    async def fake_profile(_: str) -> ModelCapabilityProfile:
        raise ValueError("That model is not installed.")

    monkeypatch.setattr(model_manager, "capability_profile", fake_profile)
    response = await client.get(
        "/v1/models/capabilities", params={"name": "missing-model"}
    )

    assert response.status_code == 422


@pytest.mark.asyncio
async def test_model_capabilities_endpoint_reports_provider_unavailable(
    client: httpx.AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    from static_core.providers.base import ProviderError

    async def fake_profile(_: str) -> ModelCapabilityProfile:
        raise ProviderError("Provider unavailable.")

    monkeypatch.setattr(model_manager, "capability_profile", fake_profile)
    response = await client.get(
        "/v1/models/capabilities", params={"name": "model"}
    )

    assert response.status_code == 503
