import httpx
import pytest

from static_core.api import app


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
async def test_chat_endpoint_validates_payload(client: httpx.AsyncClient) -> None:
    response = await client.post("/v1/chat", json={"messages": []})
    assert response.status_code == 422
