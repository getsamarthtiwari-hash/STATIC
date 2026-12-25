import httpx
import pytest

from static_core.api import app, model_manager
from static_core.model_manager import ModelInfo


@pytest.fixture
async def client():
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as test_client:
        yield test_client


@pytest.mark.asyncio
async def test_health(client: httpx.AsyncClient) -> None:
    response = await client.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"


@pytest.mark.asyncio
async def test_status_does_not_expose_secrets(client: httpx.AsyncClient) -> None:
    response = await client.get("/v1/status")
    assert response.status_code == 200
    assert response.json()["provider"] == "ollama"
    assert "api_key" not in response.json()


@pytest.mark.asyncio
async def test_policy_endpoint_fails_closed_without_grant(client: httpx.AsyncClient) -> None:
    response = await client.post(
        "/v1/policy/evaluate",
        json={
            "action": {
                "capability": "files.read",
                "operation": "read",
                "resource": "workspace/docs",
                "risk": "low",
            },
            "confirmed": True,
        },
    )
    assert response.status_code == 200
    assert response.json()["allowed"] is False


@pytest.mark.asyncio
async def test_agent_directory_is_explicit_about_disabled_features(
    client: httpx.AsyncClient,
) -> None:
    response = await client.get("/v1/agents")
    assert response.status_code == 200
    assert response.json()["available"] == []


@pytest.mark.asyncio
async def test_research_returns_disabled_agent_status_without_network(
    client: httpx.AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    from static_core.agents import AgentManager

    monkeypatch.setattr("static_core.api.agent_manager", AgentManager([]))
    response = await client.post("/v1/research", json={"query": "STATIC research"})
    assert response.status_code == 200
    assert {agent["status"] for agent in response.json()["agents"]} == {"disabled"}
    assert response.json()["sources"] == []


@pytest.mark.asyncio
async def test_research_rejects_short_query(client: httpx.AsyncClient) -> None:
    response = await client.post("/v1/research", json={"query": "x"})
    assert response.status_code == 422


@pytest.mark.asyncio
async def test_chat_endpoint_validates_payload(client: httpx.AsyncClient) -> None:
    response = await client.post("/v1/chat", json={"messages": []})
    assert response.status_code == 422


@pytest.mark.asyncio
async def test_chat_requires_user_to_speak_last(client: httpx.AsyncClient) -> None:
    response = await client.post(
        "/v1/chat", json={"messages": [{"role": "assistant", "content": "I am speaking first"}]}
    )
    assert response.status_code == 422


@pytest.mark.asyncio
async def test_chat_rejects_repeated_roles(client: httpx.AsyncClient) -> None:
    response = await client.post(
        "/v1/chat",
        json={
            "messages": [
                {"role": "user", "content": "first"},
                {"role": "user", "content": "second"},
            ]
        },
    )
    assert response.status_code == 422


@pytest.mark.asyncio
async def test_understand_endpoint_returns_heuristic_intent(client: httpx.AsyncClient) -> None:
    response = await client.post("/v1/understand", json={"text": "Help me debug Python code"})
    assert response.status_code == 200
    assert response.json()["intent"] == "coding"


@pytest.mark.asyncio
async def test_model_selection_rejects_uninstalled_model(
    client: httpx.AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    async def fake_list_models() -> list[ModelInfo]:
        return [ModelInfo(name="installed-model")]

    monkeypatch.setattr(model_manager, "list_models", fake_list_models)
    response = await client.post("/v1/models/select", json={"name": "missing-model"})
    assert response.status_code == 422


@pytest.mark.asyncio
async def test_model_selection_accepts_installed_model(
    client: httpx.AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    async def fake_list_models() -> list[ModelInfo]:
        return [ModelInfo(name="installed-model")]

    monkeypatch.setattr(model_manager, "list_models", fake_list_models)
    response = await client.post("/v1/models/select", json={"name": "installed-model"})
    assert response.status_code == 200
    assert response.json()["selected"] == "installed-model"
    monkeypatch.setattr(model_manager, "_selected_model", "llama3.2")


@pytest.mark.asyncio
async def test_voice_status_is_disabled_by_default(client: httpx.AsyncClient) -> None:
    response = await client.get("/v1/voice/status")
    assert response.status_code == 200
    assert response.json()["enabled"] is False
    assert response.json()["capture_mode"] == "push_to_talk"
    assert response.json()["audio_retention"] is False


@pytest.mark.asyncio
async def test_voice_session_start_rejects_disabled_voice(
    client: httpx.AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr("static_core.api.settings.voice_enabled", False)
    response = await client.post("/v1/voice/session/start")
    assert response.status_code == 503
