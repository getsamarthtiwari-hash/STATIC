import base64
import io

import httpx
import pytest
from PIL import Image

from static_core.api import app, assistant_service, model_manager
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
    assert {"planning", "coding", "computer_assistance", "research_synthesis"} <= set(
        response.json()["task_agents"]
    )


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


@pytest.mark.asyncio
async def test_emergency_stop_blocks_capabilities_and_allows_recovery(
    client: httpx.AsyncClient, monkeypatch: pytest.MonkeyPatch, tmp_path
) -> None:
    from static_core.desktop_api import desktop_controller
    from static_core.safety import safety_controller
    from static_core.system_api import activity_log

    monkeypatch.setattr(safety_controller, "flag_path", tmp_path / "emergency.flag")
    monkeypatch.setattr(activity_log, "path", tmp_path / "activity.jsonl")
    try:
        stopped = await client.post("/v1/system/emergency-stop", json={})
        assert stopped.status_code == 200
        assert stopped.json()["emergency_stop"] is True

        blocked = await client.post(
            "/v1/chat", json={"messages": [{"role": "user", "content": "Hello"}]}
        )
        assert blocked.status_code == 423

        # Emergency stop must never prevent a user from ending an active voice session.
        voice_stop = await client.post(
            "/v1/voice/session/00000000-0000-0000-0000-000000000000/stop"
        )
        assert voice_stop.status_code == 409

        resumed = await client.post("/v1/system/resume", json={"confirmed": True})
        assert resumed.status_code == 200
        assert resumed.json()["emergency_stop"] is False
        assert not safety_controller.stopped
        assert not desktop_controller._stopped
    finally:
        if safety_controller.stopped:
            safety_controller.resume(confirmed=True)
            desktop_controller.reset_stop()


@pytest.mark.asyncio
async def test_assistant_endpoint_saves_only_with_explicit_opt_in(
    client: httpx.AsyncClient, monkeypatch: pytest.MonkeyPatch, tmp_path
) -> None:
    from static_core.memory import SQLiteMemoryStore
    from static_core.providers.base import ChatResult

    async def fake_chat(messages):
        return ChatResult(content="Local reply", model="test-model", provider="fake")

    store = SQLiteMemoryStore(str(tmp_path / "assistant.db"))
    monkeypatch.setattr(assistant_service.coordinator, "chat", fake_chat)
    monkeypatch.setattr(assistant_service, "memory_store", store)

    response = await client.post(
        "/v1/assistant/respond",
        json={
            "messages": [{"role": "user", "content": "Hello STATIC"}],
            "persist": True,
        },
    )
    assert response.status_code == 200
    payload = response.json()
    assert payload["content"] == "Local reply"
    assert payload["saved"] is True
    assert payload["session_id"]
    assert store.get_conversation(payload["session_id"]) is not None


@pytest.mark.asyncio
async def test_vision_chat_normalizes_image_and_returns_local_processing_metadata(
    client: httpx.AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    from static_core.providers.base import ChatResult

    output = io.BytesIO()
    Image.new("RGB", (40, 30), color=(20, 40, 60)).save(output, format="PNG")

    async def fake_vision_chat(messages, image_data):
        assert messages[-1].content == "Describe this image."
        with Image.open(io.BytesIO(image_data)) as normalized:
            assert normalized.format == "JPEG"
            assert not normalized.getexif()
        return ChatResult(
            content="A simple test image.",
            model="local-vision-model",
            provider="ollama",
        )

    monkeypatch.setattr("static_core.api.coordinator.chat_with_image", fake_vision_chat)
    response = await client.post(
        "/v1/vision/chat",
        json={
            "messages": [{"role": "user", "content": "Describe this image."}],
            "image_base64": base64.b64encode(output.getvalue()).decode("ascii"),
        },
    )

    assert response.status_code == 200
    payload = response.json()
    assert payload["content"] == "A simple test image."
    assert payload["model"] == "local-vision-model"
    assert payload["image"]["metadata_stripped"] is True
    assert payload["image"]["persisted"] is False
    assert payload["image"]["external_transfer"] is False


@pytest.mark.asyncio
async def test_vision_chat_rejects_invalid_base64(client: httpx.AsyncClient) -> None:
    response = await client.post(
        "/v1/vision/chat",
        json={
            "messages": [{"role": "user", "content": "Describe this image."}],
            "image_base64": "not base64!",
        },
    )
    assert response.status_code == 422


@pytest.mark.asyncio
async def test_vision_chat_is_blocked_by_emergency_stop(
    client: httpx.AsyncClient, monkeypatch: pytest.MonkeyPatch, tmp_path
) -> None:
    from static_core.safety import safety_controller
    from static_core.system_api import activity_log

    monkeypatch.setattr(safety_controller, "flag_path", tmp_path / "emergency.flag")
    monkeypatch.setattr(activity_log, "path", tmp_path / "activity.jsonl")
    safety_controller.stop()
    try:
        response = await client.post(
            "/v1/vision/chat",
            json={
                "messages": [{"role": "user", "content": "Describe this image."}],
                "image_base64": "aGVsbG8=",
            },
        )
        assert response.status_code == 423
    finally:
        if safety_controller.stopped:
            safety_controller.resume(confirmed=True)


@pytest.mark.asyncio
async def test_document_extract_returns_local_text_and_non_persistence_metadata(
    client: httpx.AsyncClient,
) -> None:
    response = await client.post(
        "/v1/documents/extract",
        json={
            "filename": "notes.txt",
            "content_base64": base64.b64encode(b"Local document text.").decode("ascii"),
        },
    )

    assert response.status_code == 200
    payload = response.json()
    assert payload["filename"] == "notes.txt"
    assert payload["format"] == "txt"
    assert payload["text"] == "Local document text."
    assert payload["character_count"] == len(payload["text"])
    assert payload["persisted"] is False
    assert payload["external_transfer"] is False


@pytest.mark.asyncio
async def test_document_extract_rejects_invalid_base64(client: httpx.AsyncClient) -> None:
    response = await client.post(
        "/v1/documents/extract",
        json={"filename": "notes.txt", "content_base64": "not base64!"},
    )
    assert response.status_code == 422


@pytest.mark.asyncio
async def test_document_extract_is_blocked_by_emergency_stop(
    client: httpx.AsyncClient, monkeypatch: pytest.MonkeyPatch, tmp_path
) -> None:
    from static_core.safety import safety_controller
    from static_core.system_api import activity_log

    monkeypatch.setattr(safety_controller, "flag_path", tmp_path / "emergency.flag")
    monkeypatch.setattr(activity_log, "path", tmp_path / "activity.jsonl")
    safety_controller.stop()
    try:
        response = await client.post(
            "/v1/documents/extract",
            json={
                "filename": "notes.txt",
                "content_base64": base64.b64encode(b"Local text").decode("ascii"),
            },
        )
        assert response.status_code == 423
    finally:
        if safety_controller.stopped:
            safety_controller.resume(confirmed=True)


@pytest.mark.asyncio
async def test_task_api_creates_runs_and_lists_checkpoints(
    client: httpx.AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    from static_core.agents import AgentOutput
    from static_core.task_engine import TaskEngine

    class StubAgent:
        name = "web_research"

        async def run(self, request):
            return AgentOutput(agent=self.name, status="completed", summary=request.query)

    monkeypatch.setattr("static_core.api.task_engine", TaskEngine([StubAgent()]))
    created = await client.post(
        "/v1/tasks",
        json={
            "title": "Research",
            "steps": [{"step_id": "web", "agent": "web_research", "query": "STATIC architecture"}],
        },
    )
    assert created.status_code == 201
    task_id = created.json()["task_id"]
    executed = await client.post(f"/v1/tasks/{task_id}/run")
    assert executed.status_code == 200
    assert executed.json()["status"] == "completed"
    assert executed.json()["checkpoint"] == 1
    fetched = await client.get(f"/v1/tasks/{task_id}")
    listed = await client.get("/v1/tasks")
    assert fetched.json()["status"] == "completed"
    assert listed.json()[0]["task_id"] == task_id


@pytest.mark.asyncio
async def test_task_api_requires_explicit_checkpoint_approval(
    client: httpx.AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    from static_core.agents import AgentOutput
    from static_core.task_engine import TaskEngine

    class StubAgent:
        name = "web_research"

        async def run(self, request):
            return AgentOutput(agent=self.name, status="completed", summary=request.query)

    monkeypatch.setattr("static_core.api.task_engine", TaskEngine([StubAgent()]))
    created = await client.post(
        "/v1/tasks",
        json={
            "title": "Approval",
            "steps": [
                {
                    "step_id": "web",
                    "agent": "web_research",
                    "query": "STATIC security",
                    "requires_approval": True,
                }
            ],
        },
    )
    task_id = created.json()["task_id"]
    waiting = await client.post(f"/v1/tasks/{task_id}/run")
    assert waiting.json()["status"] == "awaiting_approval"
    denied = await client.post(f"/v1/tasks/{task_id}/approve/web", json={"confirmed": False})
    assert denied.status_code == 409
    approved = await client.post(f"/v1/tasks/{task_id}/approve/web", json={"confirmed": True})
    assert approved.status_code == 200
    completed = await client.post(f"/v1/tasks/{task_id}/run")
    assert completed.json()["status"] == "completed"


@pytest.mark.asyncio
async def test_task_execution_is_blocked_by_emergency_stop(
    client: httpx.AsyncClient, monkeypatch: pytest.MonkeyPatch, tmp_path
) -> None:
    from static_core.agents import AgentOutput
    from static_core.safety import safety_controller
    from static_core.system_api import activity_log
    from static_core.task_engine import TaskEngine

    class StubAgent:
        name = "web_research"

        async def run(self, request):
            return AgentOutput(agent=self.name, status="completed", summary=request.query)

    monkeypatch.setattr("static_core.api.task_engine", TaskEngine([StubAgent()]))
    monkeypatch.setattr(safety_controller, "flag_path", tmp_path / "emergency.flag")
    monkeypatch.setattr(activity_log, "path", tmp_path / "activity.jsonl")
    created = await client.post(
        "/v1/tasks",
        json={
            "title": "Protected",
            "steps": [{"step_id": "web", "agent": "web_research", "query": "STATIC controls"}],
        },
    )
    task_id = created.json()["task_id"]
    safety_controller.stop()
    try:
        blocked = await client.post(f"/v1/tasks/{task_id}/run")
        assert blocked.status_code == 423
    finally:
        if safety_controller.stopped:
            safety_controller.resume(confirmed=True)


@pytest.mark.asyncio
async def test_task_history_can_be_cleared_explicitly(
    client: httpx.AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    from static_core.agents import AgentOutput
    from static_core.task_engine import TaskEngine

    class StubAgent:
        name = "planning"

        async def run(self, request):
            return AgentOutput(agent=self.name, status="completed", summary=request.query)

    monkeypatch.setattr("static_core.api.task_engine", TaskEngine([StubAgent()]))
    created = await client.post(
        "/v1/tasks",
        json={
            "title": "Clearable",
            "steps": [{"step_id": "plan", "agent": "planning", "query": "Plan this task"}],
        },
    )
    assert created.status_code == 201
    cleared = await client.delete("/v1/tasks")
    assert cleared.status_code == 200
    assert cleared.json() == {"deleted": 1}
    missing = await client.get(f"/v1/tasks/{created.json()['task_id']}")
    assert missing.status_code == 404


@pytest.mark.asyncio
async def test_task_plan_endpoint_returns_preview_without_creating_or_running_task(
    client: httpx.AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    from static_core.task_engine import TaskPlan

    async def fake_propose(goal, *, available_agents):
        assert goal == "Plan a STATIC milestone"
        assert "planning" in available_agents
        return TaskPlan(
            title="Preview only",
            steps=[{"step_id": "plan", "agent": "planning", "query": "Outline the milestone"}],
        )

    monkeypatch.setattr("static_core.api.task_planner.propose", fake_propose)
    response = await client.post("/v1/tasks/plan", json={"goal": "Plan a STATIC milestone"})
    assert response.status_code == 200
    assert response.json()["plan"]["title"] == "Preview only"
    assert response.json()["execution_started"] is False
    assert response.json()["persisted"] is False
    tasks = await client.get("/v1/tasks")
    assert tasks.json() == []


@pytest.mark.asyncio
async def test_task_plan_endpoint_rejects_invalid_goal(client: httpx.AsyncClient) -> None:
    response = await client.post("/v1/tasks/plan", json={"goal": "x"})
    assert response.status_code == 422


@pytest.mark.asyncio
async def test_emergency_stop_cancels_in_flight_task_and_prevents_followup_steps(
    client: httpx.AsyncClient, monkeypatch: pytest.MonkeyPatch, tmp_path
) -> None:
    import asyncio

    from static_core.agents import AgentOutput
    from static_core.desktop_api import desktop_controller
    from static_core.safety import safety_controller
    from static_core.system_api import activity_log
    from static_core.task_engine import TaskEngine

    started = asyncio.Event()
    release = asyncio.Event()

    class WaitingAgent:
        name = "planning"

        async def run(self, request):
            started.set()
            await release.wait()
            return AgentOutput(agent=self.name, status="completed", summary=request.query)

    monkeypatch.setattr("static_core.api.task_engine", TaskEngine([WaitingAgent()]))
    monkeypatch.setattr(safety_controller, "flag_path", tmp_path / "emergency.flag")
    monkeypatch.setattr(activity_log, "path", tmp_path / "activity.jsonl")
    created = await client.post(
        "/v1/tasks",
        json={
            "title": "Stop test",
            "steps": [
                {"step_id": "first", "agent": "planning", "query": "First task"},
                {
                    "step_id": "second",
                    "agent": "planning",
                    "query": "Second task",
                    "depends_on": ["first"],
                },
            ],
        },
    )
    task_id = created.json()["task_id"]
    running = asyncio.create_task(client.post(f"/v1/tasks/{task_id}/run"))
    try:
        await started.wait()
        stopped = await client.post("/v1/system/emergency-stop", json={})
        assert stopped.status_code == 200
        release.set()
        result = await running
        assert result.json()["status"] == "cancelled"
        assert result.json()["steps"][0]["status"] == "cancelled"
        assert result.json()["steps"][1]["status"] == "skipped"
    finally:
        release.set()
        if safety_controller.stopped:
            await client.post("/v1/system/resume", json={"confirmed": True})
        if desktop_controller._stopped:
            desktop_controller.reset_stop()


@pytest.mark.asyncio
async def test_windows_intelligence_status_is_disabled_by_default(
    client: httpx.AsyncClient,
) -> None:
    response = await client.get("/v1/windows/status")
    assert response.status_code == 200
    assert response.json()["enabled"] is False
    assert response.json()["available"] is False
    assert response.json()["automatic_monitoring"] is False
    assert response.json()["persistence"] is False


@pytest.mark.asyncio
async def test_windows_inspection_requires_opt_in(client: httpx.AsyncClient) -> None:
    response = await client.post("/v1/windows/inspect", json={})
    assert response.status_code == 403


@pytest.mark.asyncio
async def test_windows_inspection_returns_user_requested_snapshot(
    client: httpx.AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    class StubWindowsIntelligence:
        def status(self):
            return {"enabled": True, "supported": True, "available": True}

        def inspect(self):
            return {
                "active_window_title": "Editor",
                "windows": [
                    {"title": "Editor", "class_name": "EditorWindow", "is_foreground": True}
                ],
                "window_count": 1,
                "truncated": False,
                "read_only": True,
                "persisted": False,
                "automatic_monitoring": False,
            }

    monkeypatch.setattr("static_core.api.windows_intelligence", StubWindowsIntelligence())
    status = await client.get("/v1/windows/status")
    response = await client.post("/v1/windows/inspect", json={})
    assert status.json()["available"] is True
    assert response.status_code == 200
    assert response.json()["active_window_title"] == "Editor"
    assert response.json()["persisted"] is False


@pytest.mark.asyncio
async def test_windows_inspection_is_blocked_by_emergency_stop(
    client: httpx.AsyncClient, monkeypatch: pytest.MonkeyPatch, tmp_path
) -> None:
    from static_core.safety import safety_controller
    from static_core.system_api import activity_log

    monkeypatch.setattr("static_core.api.windows_intelligence.enabled", True)
    monkeypatch.setattr(safety_controller, "flag_path", tmp_path / "emergency.flag")
    monkeypatch.setattr(activity_log, "path", tmp_path / "activity.jsonl")
    safety_controller.stop()
    try:
        response = await client.post("/v1/windows/inspect", json={})
        assert response.status_code == 423
    finally:
        if safety_controller.stopped:
            safety_controller.resume(confirmed=True)


@pytest.mark.asyncio
async def test_task_context_preview_endpoint_exposes_only_completed_declared_evidence(
    client: httpx.AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    from static_core.agents import AgentOutput
    from static_core.research import ResearchSource
    from static_core.task_engine import TaskEngine, TaskPlan

    class EvidenceAgent:
        name = "web_research"

        async def run(self, request):
            return AgentOutput(
                agent=self.name,
                status="completed",
                summary="One source was found.",
                sources=[
                    ResearchSource(
                        source_type="web",
                        title="Architecture",
                        uri="https://example.com/architecture",
                        snippet="Local-first architecture.",
                    )
                ],
            )

    engine = TaskEngine([EvidenceAgent()])
    task = engine.create(
        TaskPlan(
            title="Research",
            steps=[
                {"step_id": "first", "agent": "web_research", "query": "Architecture"},
                {
                    "step_id": "second",
                    "agent": "web_research",
                    "query": "Follow-up",
                    "depends_on": ["first"],
                },
            ],
        )
    )
    monkeypatch.setattr("static_core.api.task_engine", engine)

    blocked = await client.get(f"/v1/tasks/{task.task_id}/steps/second/context")
    assert blocked.status_code == 409

    await engine.run(task.task_id)
    response = await client.get(f"/v1/tasks/{task.task_id}/steps/second/context")
    assert response.status_code == 200
    payload = response.json()
    assert payload["preview_only"] is True
    assert payload["execution_started"] is False
    assert payload["untrusted_evidence"] is True
    assert payload["prior_results"][0]["step_id"] == "first"
    assert payload["prior_results"][0]["sources"][0]["uri"] == "https://example.com/architecture"


@pytest.mark.asyncio
async def test_desktop_api_requires_the_active_session_token(client, monkeypatch):
    from static_core import api

    monkeypatch.setattr(api.settings, "environment", "development")
    previous_token = getattr(app.state, "api_token", None)
    app.state.api_token = "test-session-secret"
    try:
        denied = await client.get("/v1/status")
        assert denied.status_code == 401

        allowed = await client.get(
            "/v1/status", headers={"Authorization": "Bearer test-session-secret"}
        )
        assert allowed.status_code == 200

        health = await client.get("/health")
        assert health.status_code == 200
    finally:
        app.state.api_token = previous_token


@pytest.mark.asyncio
async def test_production_api_fails_closed_without_a_session_token(client, monkeypatch):
    from static_core import api

    monkeypatch.setattr(api.settings, "environment", "production")
    previous_token = getattr(app.state, "api_token", None)
    app.state.api_token = None
    try:
        response = await client.get("/v1/status")
        assert response.status_code == 503
    finally:
        app.state.api_token = previous_token


@pytest.mark.asyncio
async def test_non_ascii_authorization_header_is_rejected_cleanly(client, monkeypatch):
    from static_core import api

    monkeypatch.setattr(api.settings, "environment", "development")
    previous_token = getattr(app.state, "api_token", None)
    app.state.api_token = "test-session-secret"
    try:
        response = await client.get("/v1/status", headers=[(b"authorization", b"Bearer \xff")])
        assert response.status_code == 401
    finally:
        app.state.api_token = previous_token


@pytest.mark.asyncio
async def test_system_metrics_endpoint_returns_bounded_local_telemetry(client, monkeypatch):
    monkeypatch.setattr(
        "static_core.system_api.collect_system_metrics",
        lambda: {
            "platform": "nt",
            "cpu": {"logical_cores": 20, "usage_percent": 12.5},
            "memory": {
                "total_bytes": 32 * 1024**3,
                "used_bytes": 16 * 1024**3,
                "available_bytes": 16 * 1024**3,
                "usage_percent": 50.0,
            },
            "system_disk": {
                "total_bytes": 100 * 1024**3,
                "used_bytes": 25 * 1024**3,
                "free_bytes": 75 * 1024**3,
                "usage_percent": 25.0,
            },
            "nvidia_gpu": {"available": False, "reason": "NVIDIA telemetry utility not found."},
        },
    )
    response = await client.get("/v1/system/metrics")
    assert response.status_code == 200
    payload = response.json()
    assert payload["cpu"]["logical_cores"] == 20
    assert payload["memory"]["usage_percent"] == 50.0
    assert payload["nvidia_gpu"]["available"] is False
    assert "hostname" not in payload
    assert "username" not in payload


@pytest.mark.asyncio
async def test_windows_desktop_preview_and_execution_are_confirmation_gated(
    client: httpx.AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    from unittest.mock import patch

    from static_core.desktop_api import desktop_controller

    monkeypatch.setattr(desktop_controller, "enabled", True)
    with (
        patch("static_core.desktop.sys.platform", "win32"),
        patch("static_core.desktop.subprocess.Popen") as launch,
    ):
        status = await client.get("/v1/desktop/status")
        assert status.status_code == 200
        assert status.json()["confirmation_required"] is True
        assert "calculator" in status.json()["available_apps"]

        preview = await client.post("/v1/desktop/preview", json={"app_id": "calculator"})
        assert preview.status_code == 200
        preview_payload = preview.json()
        assert preview_payload["app_id"] == "calculator"
        assert preview_payload["token"]
        launch.assert_not_called()

        executed = await client.post(
            "/v1/desktop/execute", json={"token": preview_payload["token"]}
        )
        assert executed.status_code == 200
        assert executed.json() == {"launched": "calculator"}
        launch.assert_called_once_with(["calc.exe"], shell=False, close_fds=True)

        replay = await client.post("/v1/desktop/execute", json={"token": preview_payload["token"]})
        assert replay.status_code == 403


@pytest.mark.asyncio
async def test_emergency_stop_invalidates_pending_desktop_preview(
    client: httpx.AsyncClient,
    monkeypatch: pytest.MonkeyPatch,
    tmp_path,
) -> None:
    from unittest.mock import patch

    from static_core.desktop_api import desktop_controller
    from static_core.safety import safety_controller
    from static_core.system_api import activity_log

    monkeypatch.setattr(desktop_controller, "enabled", True)
    monkeypatch.setattr(safety_controller, "flag_path", tmp_path / "emergency.flag")
    monkeypatch.setattr(activity_log, "path", tmp_path / "activity.jsonl")
    with patch("static_core.desktop.sys.platform", "win32"):
        try:
            preview = await client.post("/v1/desktop/preview", json={"app_id": "notepad"})
            assert preview.status_code == 200
            token = preview.json()["token"]

            stopped = await client.post("/v1/system/emergency-stop", json={})
            assert stopped.status_code == 200

            execute = await client.post("/v1/desktop/execute", json={"token": token})
            assert execute.status_code == 423

            # Re-arming is an explicit, separate action and cannot revive the old token.
            resumed = await client.post("/v1/system/resume", json={"confirmed": True})
            assert resumed.status_code == 200
            replay = await client.post("/v1/desktop/execute", json={"token": token})
            assert replay.status_code == 403
        finally:
            if safety_controller.stopped:
                safety_controller.resume(confirmed=True)
            desktop_controller.reset_stop()
            desktop_controller._pending.clear()


@pytest.mark.asyncio
async def test_assistant_plan_is_blocked_by_emergency_stop(
    client: httpx.AsyncClient, monkeypatch: pytest.MonkeyPatch, tmp_path
) -> None:
    from static_core.safety import safety_controller
    from static_core.system_api import activity_log

    monkeypatch.setattr(safety_controller, "flag_path", tmp_path / "emergency.flag")
    monkeypatch.setattr(activity_log, "path", tmp_path / "activity.jsonl")
    safety_controller.stop()
    try:
        response = await client.post(
            "/v1/assistant/plan", json={"goal": "Organize my project research"}
        )
        assert response.status_code == 423
    finally:
        if safety_controller.stopped:
            safety_controller.resume(confirmed=True)


@pytest.mark.asyncio
async def test_assistant_plan_is_natural_language_preview_only(
    client: httpx.AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    from static_core.task_engine import TaskPlan

    class StubPlanner:
        async def propose(self, goal: str, *, available_agents: list[str]):
            assert goal == "Organize my project research"
            assert "planning" in available_agents
            return TaskPlan(
                title="Organize project research",
                steps=[
                    {
                        "step_id": "outline",
                        "agent": "planning",
                        "query": "Outline the research workflow",
                    }
                ],
            )

    monkeypatch.setattr("static_core.api.task_planner", StubPlanner())
    response = await client.post(
        "/v1/assistant/plan", json={"goal": "Organize my project research"}
    )
    assert response.status_code == 200
    payload = response.json()
    assert payload["understanding"]["intent"] == "planning"
    assert payload["plan"]["title"] == "Organize project research"
    assert payload["preview_only"] is True
    assert payload["task_created"] is False
    assert payload["execution_started"] is False
    assert payload["persisted"] is False
    assert payload["permission_granted"] is False


@pytest.mark.asyncio
async def test_assistant_plan_fails_closed_when_no_specialist_is_available(
    client: httpx.AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    from static_core.task_planner import TaskPlannerError

    class StubPlanner:
        async def propose(self, goal: str, *, available_agents: list[str]):
            raise TaskPlannerError("No specialist agents are currently available.")

    monkeypatch.setattr("static_core.api.task_planner", StubPlanner())
    response = await client.post(
        "/v1/assistant/plan", json={"goal": "Organize my project research"}
    )
    assert response.status_code == 422
    assert "No specialist agents" in response.json()["detail"]


@pytest.mark.asyncio
async def test_understand_endpoint_returns_extracted_context_and_clarification(
    client: httpx.AsyncClient,
) -> None:
    response = await client.post(
        "/v1/understand",
        json={"text": 'Open "Quarterly report" in Excel under 20 items'},
    )
    assert response.status_code == 200
    payload = response.json()
    assert payload["intent"] == "conversation"
    assert any(
        entity["kind"] == "quoted_target" and entity["value"] == "Quarterly report"
        for entity in payload["entities"]
    )
    assert any(
        entity["kind"] == "application" and entity["value"] == "Excel"
        for entity in payload["entities"]
    )
    assert "under 20 items" in payload["constraints"]
    assert payload["needs_clarification"] is False
    assert payload["clarifying_question"] is None

    ambiguous = await client.post("/v1/understand", json={"text": "Open that file"})
    assert ambiguous.status_code == 200
    assert ambiguous.json()["needs_clarification"] is True
    assert ambiguous.json()["clarifying_question"]
    assert ambiguous.json()["missing_information"] == ["the specific target"]


@pytest.mark.asyncio
async def test_task_progress_endpoint_is_read_only_and_reports_dependency_readiness(
    client: httpx.AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    from static_core.task_engine import TaskEngine, TaskPlan

    class PlanningAgent:
        name = "planning"

        async def run(self, request):
            raise AssertionError("progress endpoint must not invoke agents")

    engine = TaskEngine([PlanningAgent()])
    task = engine.create(
        TaskPlan(
            title="Progress API",
            steps=[
                {"step_id": "first", "agent": "planning", "query": "First step"},
                {
                    "step_id": "second",
                    "agent": "planning",
                    "query": "Second step",
                    "depends_on": ["first"],
                },
            ],
        )
    )
    monkeypatch.setattr("static_core.api.task_engine", engine)
    before = engine.get(task.task_id).model_dump(mode="json")

    response = await client.get(f"/v1/tasks/{task.task_id}/progress")

    assert response.status_code == 200
    payload = response.json()
    assert payload["task_id"] == str(task.task_id)
    assert payload["status"] == "planned"
    assert payload["ready_step_ids"] == ["first"]
    assert payload["blocked_step_ids"] == ["second"]
    assert payload["progress_percent"] == 0
    assert engine.get(task.task_id).model_dump(mode="json") == before


@pytest.mark.asyncio
async def test_failed_task_retry_endpoint_prepares_but_does_not_execute(
    client: httpx.AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    from static_core.agents import AgentOutput
    from static_core.task_engine import TaskEngine

    class FlakyAgent:
        name = "planning"

        def __init__(self):
            self.calls = 0

        async def run(self, request):
            self.calls += 1
            if self.calls == 1:
                raise RuntimeError("private failure")
            return AgentOutput(agent=self.name, status="completed", summary=request.query)

    agent = FlakyAgent()
    engine = TaskEngine([agent])
    monkeypatch.setattr("static_core.api.task_engine", engine)
    created = await client.post(
        "/v1/tasks",
        json={
            "title": "Retry API",
            "steps": [{"step_id": "research", "agent": "planning", "query": "Research safely"}],
        },
    )
    task_id = created.json()["task_id"]
    failed = await client.post(f"/v1/tasks/{task_id}/run")
    assert failed.json()["status"] == "failed"

    denied = await client.post(f"/v1/tasks/{task_id}/retry/research?confirmed=false")
    assert denied.status_code == 409
    assert agent.calls == 1

    prepared = await client.post(f"/v1/tasks/{task_id}/retry/research?confirmed=true")
    assert prepared.status_code == 200
    assert prepared.json()["status"] == "planned"
    assert prepared.json()["steps"][0]["status"] == "pending"
    assert agent.calls == 1  # retry endpoint only prepares; /run is separate

    completed = await client.post(f"/v1/tasks/{task_id}/run")
    assert completed.json()["status"] == "completed"
    assert agent.calls == 2
