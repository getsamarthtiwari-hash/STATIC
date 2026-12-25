from fastapi.testclient import TestClient

from static_core.api import app

client = TestClient(app)


def test_health() -> None:
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_status_does_not_expose_secrets() -> None:
    response = client.get("/v1/status")
    assert response.status_code == 200
    assert response.json()["provider"] == "ollama"
    assert "api_key" not in response.json()


def test_policy_endpoint_fails_closed_without_grant() -> None:
    response = client.post(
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


def test_chat_endpoint_validates_payload() -> None:
    response = client.post("/v1/chat", json={"messages": []})
    assert response.status_code == 422
