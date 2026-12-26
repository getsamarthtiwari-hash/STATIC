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
    response = await client.get("/v1/models/capabilities", params={"name": "vision-model"})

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
    response = await client.get("/v1/models/capabilities", params={"name": "missing-model"})

    assert response.status_code == 422


@pytest.mark.asyncio
async def test_model_capabilities_endpoint_reports_provider_unavailable(
    client: httpx.AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    from static_core.providers.base import ProviderError

    async def fake_profile(_: str) -> ModelCapabilityProfile:
        raise ProviderError("Provider unavailable.")

    monkeypatch.setattr(model_manager, "capability_profile", fake_profile)
    response = await client.get("/v1/models/capabilities", params={"name": "model"})

    assert response.status_code == 503


@pytest.mark.asyncio
async def test_model_recommendations_are_advisory_and_do_not_change_selection(
    client: httpx.AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    profiles = [
        ModelCapabilityProfile(provider="ollama", model_name="short", context_window_tokens=4096),
        ModelCapabilityProfile(provider="ollama", model_name="long", context_window_tokens=32768),
    ]

    async def fake_profiles() -> list[ModelCapabilityProfile]:
        return profiles

    monkeypatch.setattr(model_manager, "capability_profiles", fake_profiles)
    selected_before = model_manager.selected_model

    response = await client.get("/v1/models/recommendations", params={"task": "coding"})

    assert response.status_code == 200
    payload = response.json()
    assert [item["model_name"] for item in payload["recommendations"]] == ["long", "short"]
    assert payload["selected_model"] == selected_before
    assert payload["selection_changed"] is False
    assert model_manager.selected_model == selected_before


@pytest.mark.asyncio
async def test_model_recommendations_require_reported_vision_capability(
    client: httpx.AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    profiles = [
        ModelCapabilityProfile(provider="ollama", model_name="text"),
        ModelCapabilityProfile(provider="ollama", model_name="vision", supports_vision=True),
    ]

    async def fake_profiles() -> list[ModelCapabilityProfile]:
        return profiles

    monkeypatch.setattr(model_manager, "capability_profiles", fake_profiles)

    response = await client.get("/v1/models/recommendations", params={"task": "vision"})

    assert response.status_code == 200
    assert [item["model_name"] for item in response.json()["recommendations"]] == ["vision"]


@pytest.mark.asyncio
async def test_model_recommendations_exclude_unknown_vram_when_budget_is_set(
    client: httpx.AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    async def fake_profiles() -> list[ModelCapabilityProfile]:
        return [ModelCapabilityProfile(provider="ollama", model_name="unknown-vram")]

    monkeypatch.setattr(model_manager, "capability_profiles", fake_profiles)

    response = await client.get("/v1/models/recommendations", params={"max_vram_gb": 16})

    assert response.status_code == 200
    assert response.json()["recommendations"] == []
    assert "Unknown VRAM estimates are excluded" in response.json()["note"]


@pytest.mark.asyncio
async def test_model_recommendations_reject_invalid_task(
    client: httpx.AsyncClient,
) -> None:
    response = await client.get("/v1/models/recommendations", params={"task": "unknown-task"})

    assert response.status_code == 422


@pytest.mark.asyncio
async def test_context_budget_endpoint_previews_without_sending_message_content(
    client: httpx.AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    async def fake_profile(name: str) -> ModelCapabilityProfile:
        return ModelCapabilityProfile(
            provider="ollama",
            model_name=name,
            context_window_tokens=100,
        )

    monkeypatch.setattr(model_manager, "capability_profile", fake_profile)
    response = await client.post(
        "/v1/models/context-budget",
        json={
            "messages": [
                {"role": "user", "content": "earlier " * 30},
                {"role": "assistant", "content": "old answer " * 30},
                {"role": "user", "content": "latest"},
            ],
            "reserved_output_tokens": 10,
            "system_overhead_tokens": 10,
        },
    )

    assert response.status_code == 200
    payload = response.json()
    assert payload["preview_only"] is True
    assert payload["messages_sent"] is False
    assert payload["budget"]["kept_message_indices"] == [2]
    assert payload["budget"]["dropped_message_count"] == 2
    assert "latest" not in str(payload)


@pytest.mark.asyncio
async def test_context_budget_endpoint_rejects_unknown_context_window(
    client: httpx.AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    async def fake_profile(name: str) -> ModelCapabilityProfile:
        return ModelCapabilityProfile(provider="ollama", model_name=name)

    monkeypatch.setattr(model_manager, "capability_profile", fake_profile)
    response = await client.post(
        "/v1/models/context-budget",
        json={"messages": [{"role": "user", "content": "Hello"}]},
    )

    assert response.status_code == 409


@pytest.mark.asyncio
async def test_context_budget_endpoint_rejects_oversized_latest_user_message(
    client: httpx.AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    async def fake_profile(name: str) -> ModelCapabilityProfile:
        return ModelCapabilityProfile(
            provider="ollama",
            model_name=name,
            context_window_tokens=50,
        )

    monkeypatch.setattr(model_manager, "capability_profile", fake_profile)
    response = await client.post(
        "/v1/models/context-budget",
        json={
            "messages": [{"role": "user", "content": "too long " * 100}],
            "reserved_output_tokens": 10,
            "system_overhead_tokens": 10,
        },
    )

    assert response.status_code == 422
