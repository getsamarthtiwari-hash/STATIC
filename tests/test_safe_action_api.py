from datetime import UTC, datetime, timedelta
from types import SimpleNamespace

import httpx
import pytest

from static_core.api import app
from static_core.safe_actions import SafeActionExecutor


class FakeDesktop:
    def __init__(self):
        self.executed = []

    def preview(self, app_id, *, now=None):
        return SimpleNamespace(
            token="inner-preview-token-which-is-long-enough",
            description=f"Open {app_id}",
            expires_at=(now or datetime.now(UTC)) + timedelta(seconds=30),
        )

    def execute(self, token, *, now=None):
        self.executed.append(token)
        return {"launched": "calculator"}


class FakeSafety:
    stopped = False


@pytest.fixture
async def client():
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as value:
        yield value


@pytest.mark.asyncio
async def test_action_api_requires_confirmation_and_rejects_replay(client, monkeypatch):
    desktop = FakeDesktop()
    executor = SafeActionExecutor(desktop, FakeSafety())
    monkeypatch.setattr("static_core.api.safe_action_executor", executor)
    action = {
        "capability": "desktop.launch",
        "operation": "launch",
        "resource": "app:calculator",
        "risk": "medium",
    }
    preview = await client.post("/v1/actions/preview", json={"action": action})
    assert preview.status_code == 200
    token = preview.json()["token"]
    assert preview.json()["execution_started"] is False
    assert desktop.executed == []

    denied = await client.post(
        "/v1/actions/execute", json={"token": token, "confirmed": False}
    )
    assert denied.status_code == 403
    assert desktop.executed == []

    accepted = await client.post(
        "/v1/actions/execute", json={"token": token, "confirmed": True}
    )
    assert accepted.status_code == 200
    assert accepted.json() == {"launched": "calculator"}
    replay = await client.post(
        "/v1/actions/execute", json={"token": token, "confirmed": True}
    )
    assert replay.status_code == 403
    assert desktop.executed == ["inner-preview-token-which-is-long-enough"]


@pytest.mark.asyncio
async def test_action_api_rejects_unregistered_capabilities(client, monkeypatch):
    executor = SafeActionExecutor(FakeDesktop(), FakeSafety())
    monkeypatch.setattr("static_core.api.safe_action_executor", executor)
    response = await client.post(
        "/v1/actions/preview",
        json={
            "action": {
                "capability": "shell",
                "operation": "run",
                "resource": "local-machine",
                "risk": "low",
            }
        },
    )
    assert response.status_code == 403