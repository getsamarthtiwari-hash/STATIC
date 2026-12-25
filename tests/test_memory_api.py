import httpx
import pytest

import static_core.api as api
from static_core.memory import SQLiteMemoryStore


@pytest.fixture
async def client():
    transport = httpx.ASGITransport(app=api.app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as test_client:
        yield test_client


@pytest.mark.asyncio
async def test_memory_routes_are_disabled_by_default(client, monkeypatch, tmp_path):
    monkeypatch.setattr(api, "memory_store", None)
    response = await client.post(
        "/v1/memory", json={"title": "note", "content": "content"}
    )
    assert response.status_code == 403


@pytest.mark.asyncio
async def test_memory_crud_search_and_export(client, monkeypatch, tmp_path):
    monkeypatch.setattr(api, "memory_store", SQLiteMemoryStore(str(tmp_path / "api.db")))
    created = await client.post(
        "/v1/memory",
        json={
            "title": "Study",
            "content": "Remember local-first design",
            "tags": ["project"],
        },
    )
    assert created.status_code == 201
    memory_id = created.json()["id"]
    found = await client.get("/v1/memory", params={"query": "local-first"})
    assert len(found.json()) == 1
    updated = await client.put(
        f"/v1/memory/{memory_id}",
        json={"title": "Updated study", "content": "Updated local-first note"},
    )
    assert updated.status_code == 200
    assert updated.json()["title"] == "Updated study"
    exported = await client.get("/v1/memory/export")
    assert exported.json()["memories"][0]["id"] == memory_id
    deleted = await client.delete(f"/v1/memory/{memory_id}")
    assert deleted.status_code == 200
    assert (await client.get("/v1/memory")).json() == []


@pytest.mark.asyncio
async def test_conversation_save_retrieve_and_delete(client, monkeypatch, tmp_path):
    monkeypatch.setattr(
        api, "memory_store", SQLiteMemoryStore(str(tmp_path / "conversations.db"))
    )
    payload = {
        "session_id": "session_01",
        "title": "Planning",
        "messages": [
            {"role": "user", "content": "Plan the project"},
            {"role": "assistant", "content": "Let's break it into phases"},
        ],
    }
    saved = await client.post("/v1/conversations", json=payload)
    assert saved.status_code == 200
    retrieved = await client.get("/v1/conversations/session_01")
    assert retrieved.json()["messages"] == payload["messages"]
    assert (await client.get("/v1/conversations")).json()[0]["session_id"] == "session_01"
    assert (await client.delete("/v1/conversations/session_01")).status_code == 200


@pytest.mark.asyncio
async def test_saved_conversation_rejects_system_role(client, monkeypatch, tmp_path):
    monkeypatch.setattr(
        api, "memory_store", SQLiteMemoryStore(str(tmp_path / "invalid.db"))
    )
    response = await client.post(
        "/v1/conversations",
        json={
            "session_id": "bad",
            "title": "Invalid",
            "messages": [{"role": "system", "content": "not allowed"}],
        },
    )
    assert response.status_code == 422
