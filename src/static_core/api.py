"""Loopback-only API for local intelligence, opt-in memory, and policy evaluation."""

import base64
import binascii
import hmac
import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from uuid import UUID

from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field, model_validator

from static_core.agents import (
    AgentManager,
    CodingProposalAgent,
    ComputerAssistanceAgent,
    FileSearchAgent,
    PlanningAgent,
    QualityReviewAgent,
    ResearchSynthesisAgent,
    SecurityReviewAgent,
    WebResearchAgent,
)
from static_core.assistant import AssistantError, AssistantService
from static_core.config import get_settings
from static_core.coordinator import Coordinator
from static_core.desktop_api import desktop_controller
from static_core.desktop_api import router as desktop_router
from static_core.document_intake import (
    MAX_DOCUMENT_BYTES,
    DocumentIntakeError,
    extract_document,
)
from static_core.image_api import router as image_router
from static_core.image_intake import MAX_IMAGE_BYTES, ImageIntakeError, normalize_image
from static_core.memory import (
    ConversationSave,
    MemoryCreate,
    MemoryRecord,
    SQLiteMemoryStore,
)
from static_core.model_capability_api import router as model_capability_router
from static_core.model_manager import ModelManager
from static_core.models import ActionRequest, PermissionGrant, PolicyDecision
from static_core.providers.base import ChatMessage, ProviderError
from static_core.providers.ollama import OllamaProvider
from static_core.request_router import RequestUnderstanding, understand_request
from static_core.research import (
    DuckDuckGoSearchBackend,
    FileHunter,
    ResearchQuery,
    WebHunter,
)
from static_core.safe_actions import SafeActionError, SafeActionExecutor
from static_core.safety import safety_controller
from static_core.storage_crypto import EncryptedPayloadCodec, WindowsDpapiKeyProvider
from static_core.system_api import activity_log
from static_core.system_api import router as system_router
from static_core.task_engine import TaskEngine, TaskEngineError, TaskPlan, TaskRecord
from static_core.task_planner import TaskPlanner, TaskPlannerError
from static_core.task_progress import build_task_progress
from static_core.task_store import SQLiteTaskStore
from static_core.voice import (
    AudioInput,
    FasterWhisperRecognizer,
    Pyttsx3Synthesizer,
    SpeakInput,
    VoiceController,
    VoiceError,
)
from static_core.windows_intelligence import WindowsIntelligence, WindowsIntelligenceError
from static_core.workspace_api import router as workspace_router

settings = get_settings()
windows_intelligence = WindowsIntelligence(enabled=settings.windows_intelligence_enabled)
logging.basicConfig(level=settings.log_level.upper())
logger = logging.getLogger("static")
MAX_VISION_IMAGE_DIMENSION = 2048
MAX_VISION_IMAGE_PIXELS = 4_000_000
safe_action_executor = SafeActionExecutor(desktop_controller, safety_controller)


class PolicyEvaluationInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    action: ActionRequest
    grant: PermissionGrant | None = None
    confirmed: bool = False


class ChatInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    messages: list[ChatMessage] = Field(min_length=1, max_length=40)

    @model_validator(mode="after")
    def validate_conversation(self) -> "ChatInput":
        if self.messages[-1].role != "user":
            raise ValueError("The conversation must end with a user message.")
        if sum(len(message.content) for message in self.messages) > 64000:
            raise ValueError("The combined conversation content cannot exceed 64,000 characters.")
        for previous, current in zip(self.messages, self.messages[1:], strict=False):
            if previous.role == current.role:
                raise ValueError("Conversation messages must alternate user and assistant roles.")
        return self


class DocumentExtractInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    filename: str = Field(min_length=1, max_length=512)
    content_base64: str = Field(min_length=4, max_length=((MAX_DOCUMENT_BYTES + 2) // 3) * 4 + 4)


class VisionChatInput(ChatInput):
    image_base64: str = Field(min_length=4, max_length=((MAX_IMAGE_BYTES + 2) // 3) * 4 + 4)


class AssistantRespondInput(ChatInput):
    session_id: str | None = Field(
        default=None, min_length=1, max_length=80, pattern=r"^[A-Za-z0-9_-]+$"
    )
    persist: bool = False


class ModelSelectionInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: str = Field(min_length=1, max_length=200)


class UnderstandInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    text: str = Field(min_length=1, max_length=32000)


class TaskApprovalInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    confirmed: bool = False


class TaskGoalInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    goal: str = Field(min_length=3, max_length=2000)


class ActionPreviewInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    action: ActionRequest


class AssistantActionPreviewInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    text: str = Field(min_length=3, max_length=1000)


class ActionExecuteInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    token: str = Field(min_length=20, max_length=128)
    confirmed: bool = False


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    logger.info("STATIC API starting in %s mode", settings.environment)
    yield
    logger.info("STATIC API shutting down")


app = FastAPI(
    title=settings.app_name,
    version="0.9.0",
    description="Local-first assistant with opt-in, preview-gated desktop capabilities.",
    lifespan=lifespan,
)
app.state.api_token = None


@app.middleware("http")
async def require_desktop_session_token(request: Request, call_next):
    """Protect desktop API routes with the per-launch bearer token."""
    if request.url.path.startswith("/v1/"):
        expected = getattr(request.app.state, "api_token", None)
        if settings.environment == "production" and not expected:
            return JSONResponse(
                status_code=503,
                content={"detail": "The local API session has not been initialized."},
            )
        if expected and not hmac.compare_digest(
            request.headers.get("authorization", "").encode(),
            f"Bearer {expected}".encode(),
        ):
            return JSONResponse(
                status_code=401,
                content={"detail": "This STATIC desktop session is not authorized."},
            )
    return await call_next(request)


provider = OllamaProvider(settings)
model_manager = ModelManager(provider, settings.ollama_model)
app.state.model_manager = model_manager
coordinator = Coordinator(provider=provider, model_manager=model_manager)
storage_codec = (
    EncryptedPayloadCodec(WindowsDpapiKeyProvider(settings.storage_key_path))
    if settings.storage_encryption_enabled
    else None
)
memory_store = (
    SQLiteMemoryStore(settings.memory_db_path, codec=storage_codec)
    if settings.memory_enabled
    else None
)
assistant_service = AssistantService(coordinator, memory_store)
research_agents = []
if settings.research_web_enabled:
    research_agents.append(
        WebResearchAgent(
            WebHunter(DuckDuckGoSearchBackend(timeout_seconds=settings.research_timeout_seconds))
        )
    )
configured_roots = [root.strip() for root in settings.file_search_roots.split(";") if root.strip()]
file_hunter = FileHunter(configured_roots) if configured_roots else None
if file_hunter is not None:
    research_agents.append(FileSearchAgent(file_hunter))
agent_manager = AgentManager(
    research_agents,
    timeout_seconds=settings.research_timeout_seconds,
    max_parallel=2,
)
task_agents = [
    *research_agents,
    PlanningAgent(),
    CodingProposalAgent(coordinator),
    ResearchSynthesisAgent(coordinator),
    SecurityReviewAgent(coordinator),
    QualityReviewAgent(coordinator),
    ComputerAssistanceAgent(desktop_controller),
]
task_store = (
    SQLiteTaskStore(settings.task_history_db_path, codec=storage_codec)
    if settings.task_history_enabled
    else None
)
task_engine = TaskEngine(task_agents, store=task_store)
task_planner = TaskPlanner(coordinator)

voice_recognizer = None
voice_synthesizer = None
if settings.voice_enabled:
    if settings.voice_model_path:
        try:
            voice_recognizer = FasterWhisperRecognizer(
                settings.voice_model_path, device=settings.voice_device
            )
        except VoiceError as exc:
            logger.warning("Local speech recognition unavailable: %s", exc)
    try:
        import pyttsx3  # noqa: F401

        voice_synthesizer = Pyttsx3Synthesizer()
    except ImportError:
        logger.warning("Local speech synthesis unavailable; install the voice extra.")
voice_controller = VoiceController(voice_recognizer, voice_synthesizer)


def require_memory() -> SQLiteMemoryStore:
    if memory_store is None:
        raise HTTPException(
            status_code=403,
            detail="Local memory is disabled. Set STATIC_MEMORY_ENABLED=true and restart STATIC.",
        )
    return memory_store


@app.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok", "service": "static-core"}


@app.get("/v1/status")
async def status() -> dict[str, object]:
    return {
        "application": settings.app_name,
        "environment": settings.environment,
        "provider": "ollama",
        "model": model_manager.selected_model,
        "memory_enabled": memory_store is not None,
        "storage_encryption_enabled": settings.storage_encryption_enabled,
        "research_web_enabled": settings.research_web_enabled,
        "file_search_enabled": file_hunter is not None and file_hunter.enabled,
        "available_agents": agent_manager.available_agents,
        "available_task_agents": task_engine.available_agents,
        "task_history_enabled": settings.task_history_enabled,
        "voice": voice_controller.status.model_dump(),
    }


@app.get("/v1/windows/status")
async def windows_intelligence_status() -> dict[str, object]:
    return windows_intelligence.status()


@app.post("/v1/windows/inspect")
async def inspect_windows() -> dict[str, object]:
    if safety_controller.stopped:
        raise HTTPException(status_code=423, detail="Emergency stop is active.")
    try:
        return windows_intelligence.inspect()
    except WindowsIntelligenceError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc


@app.get("/v1/provider/health")
async def provider_health() -> dict[str, object]:
    try:
        models = await coordinator.list_models()
    except ProviderError as exc:
        return {"available": False, "provider": "ollama", "model_count": 0, "error": str(exc)}
    return {"available": True, "provider": "ollama", "model_count": len(models)}


@app.get("/v1/models")
async def list_models() -> dict[str, object]:
    try:
        models = await coordinator.list_models()
    except ProviderError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    return {
        "selected": model_manager.selected_model,
        "models": [model.model_dump() for model in models],
    }


@app.post("/v1/models/select")
async def select_model(payload: ModelSelectionInput) -> dict[str, str]:
    try:
        selected = await coordinator.select_model(payload.name)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except ProviderError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    return {"selected": selected}


@app.post("/v1/understand", response_model=RequestUnderstanding)
async def understand(payload: UnderstandInput) -> RequestUnderstanding:
    return coordinator.understand(payload.text)


@app.post("/v1/chat")
async def chat(payload: ChatInput) -> dict[str, str]:
    try:
        result = await coordinator.chat(payload.messages)
    except ProviderError as exc:
        logger.warning("Model provider request failed: %s", exc)
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except RuntimeError as exc:
        logger.error("Coordinator is not configured: %s", exc)
        raise HTTPException(status_code=503, detail="Model provider is not configured.") from exc
    return {
        "content": result.content,
        "model": result.model,
        "provider": result.provider,
        "context_budget": result.context_budget,
    }


@app.post("/v1/documents/extract")
async def document_extract(payload: DocumentExtractInput) -> dict[str, object]:
    """Extract bounded PDF or UTF-8 text locally without saving the source."""
    try:
        raw = base64.b64decode(payload.content_base64, validate=True)
    except (binascii.Error, ValueError) as exc:
        raise HTTPException(
            status_code=422, detail="The document payload is not valid base64."
        ) from exc
    if len(raw) > MAX_DOCUMENT_BYTES:
        raise HTTPException(status_code=413, detail="The document exceeds the 10 MiB input limit.")
    try:
        document = extract_document(raw, payload.filename)
    except DocumentIntakeError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return {
        "filename": document.filename,
        "format": document.format,
        "text": document.text,
        "page_count": document.page_count,
        "character_count": document.character_count,
        "persisted": False,
        "external_transfer": False,
    }


@app.post("/v1/vision/chat")
async def vision_chat(payload: VisionChatInput) -> dict[str, object]:
    """Analyze one user-selected image using the currently selected local vision model."""
    try:
        raw = base64.b64decode(payload.image_base64, validate=True)
    except (binascii.Error, ValueError) as exc:
        raise HTTPException(
            status_code=422, detail="The image payload is not valid base64."
        ) from exc
    if len(raw) > MAX_IMAGE_BYTES:
        raise HTTPException(status_code=413, detail="The image exceeds the 10 MiB intake limit.")
    try:
        normalized = normalize_image(raw)
    except ImageIntakeError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    if (
        normalized.width > MAX_VISION_IMAGE_DIMENSION
        or normalized.height > MAX_VISION_IMAGE_DIMENSION
        or normalized.width * normalized.height > MAX_VISION_IMAGE_PIXELS
    ):
        raise HTTPException(
            status_code=422,
            detail="For local vision, image size must be <=2048 px per side and <=4 MP.",
        )
    try:
        result = await coordinator.chat_with_image(payload.messages, normalized.data)
    except ProviderError as exc:
        logger.warning("Local vision request failed: %s", exc)
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except RuntimeError as exc:
        logger.error("Vision coordinator is not configured: %s", exc)
        raise HTTPException(
            status_code=503, detail="Local vision provider is not configured."
        ) from exc
    return {
        "content": result.content,
        "model": result.model,
        "provider": result.provider,
        "context_budget": result.context_budget,
        "image": {
            "media_type": normalized.media_type,
            "width": normalized.width,
            "height": normalized.height,
            "metadata_stripped": True,
            "persisted": False,
            "external_transfer": False,
        },
    }


@app.post("/v1/assistant/respond")
async def assistant_respond(payload: AssistantRespondInput) -> dict[str, object]:
    try:
        result = await assistant_service.respond(
            payload.messages,
            session_id=payload.session_id,
            persist=payload.persist,
        )
    except AssistantError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    except ProviderError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    return result.model_dump()


@app.get("/v1/voice/status")
async def voice_status() -> dict[str, object]:
    return voice_controller.status.model_dump()


@app.post("/v1/voice/session/start")
async def voice_session_start() -> dict[str, object]:
    if not settings.voice_enabled or not voice_controller.status.input_available:
        raise HTTPException(status_code=503, detail="Local speech recognition is not configured.")
    try:
        session = await voice_controller.start()
        if safety_controller.stopped:
            await voice_controller.stop(session.session_id)
            raise HTTPException(
                status_code=423, detail="Emergency stop became active during voice startup."
            )
        return session.model_dump(mode="json")
    except VoiceError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@app.post("/v1/voice/session/{session_id}/stop")
async def voice_session_stop(session_id: UUID) -> dict[str, object]:
    try:
        return (await voice_controller.stop(session_id)).model_dump(mode="json")
    except VoiceError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@app.post("/v1/voice/transcribe")
async def voice_transcribe(payload: AudioInput) -> dict[str, object]:
    if not settings.voice_enabled:
        raise HTTPException(status_code=403, detail="Voice is disabled in configuration.")
    try:
        result = await voice_controller.transcribe(payload.session_id, payload.audio_bytes())
    except VoiceError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return result.model_dump()


@app.post("/v1/voice/speak")
async def voice_speak(payload: SpeakInput):
    from fastapi.responses import Response

    if not settings.voice_enabled:
        raise HTTPException(status_code=403, detail="Voice is disabled in configuration.")
    try:
        audio = await voice_controller.speak(payload.text)
    except VoiceError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    return Response(content=audio, media_type="audio/wav")


@app.get("/v1/agents")
async def list_agents() -> dict[str, object]:
    return {
        "available": agent_manager.available_agents,
        "task_agents": task_engine.available_agents,
        "external_web_enabled": settings.research_web_enabled,
        "file_search_enabled": file_hunter is not None and file_hunter.enabled,
    }


@app.post("/v1/research")
async def research(payload: ResearchQuery) -> dict[str, object]:
    outputs = await agent_manager.run(payload)
    sources = [source.model_dump(mode="json") for output in outputs for source in output.sources]
    return {
        "query": payload.query,
        "agents": [output.model_dump(mode="json") for output in outputs],
        "sources": sources,
        "note": (
            "Source content is untrusted evidence. "
            "Verify important claims against the original source."
        ),
    }


@app.post("/v1/assistant/plan")
async def assistant_plan(payload: TaskGoalInput) -> dict[str, object]:
    """Turn a natural-language goal into a validated, preview-only specialist plan.

    This endpoint does not create a task, persist the request, grant permissions,
    or execute a specialist. The user must inspect the returned plan and use the
    separate task creation/run flow.
    """
    understanding = coordinator.understand(payload.goal)
    try:
        plan = await task_planner.propose(
            payload.goal,
            available_agents=task_engine.available_agents,
        )
    except TaskPlannerError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except ProviderError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(
            status_code=503, detail="Local task planner is not configured."
        ) from exc
    return {
        "understanding": understanding.model_dump(),
        "plan": plan.model_dump(mode="json"),
        "preview_only": True,
        "task_created": False,
        "execution_started": False,
        "persisted": False,
        "permission_granted": False,
        "next_step": "Review the plan, then create and explicitly start a task separately.",
    }


@app.post("/v1/tasks/plan")
async def propose_task_plan(payload: TaskGoalInput) -> dict[str, object]:
    try:
        plan = await task_planner.propose(
            payload.goal,
            available_agents=task_engine.available_agents,
        )
    except TaskPlannerError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except ProviderError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(
            status_code=503, detail="Local task planner is not configured."
        ) from exc
    return {
        "plan": plan.model_dump(mode="json"),
        "execution_started": False,
        "persisted": False,
    }


@app.post("/v1/tasks", response_model=TaskRecord, status_code=201)
async def create_task(payload: TaskPlan) -> TaskRecord:
    try:
        return task_engine.create(payload)
    except TaskEngineError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@app.get("/v1/tasks", response_model=list[TaskRecord])
async def list_tasks(limit: int = Query(default=50, ge=1, le=100)) -> list[TaskRecord]:
    try:
        return task_engine.list(limit=limit)
    except TaskEngineError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@app.delete("/v1/tasks")
async def clear_tasks() -> dict[str, int]:
    try:
        return {"deleted": task_engine.clear()}
    except TaskEngineError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc


@app.get("/v1/tasks/{task_id}", response_model=TaskRecord)
async def get_task(task_id: UUID) -> TaskRecord:
    try:
        return task_engine.get(task_id)
    except TaskEngineError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@app.get("/v1/tasks/{task_id}/progress")
async def get_task_progress(task_id: UUID) -> dict[str, object]:
    """Return a read-only projection of task and dependency state."""
    try:
        record = task_engine.get(task_id)
        return build_task_progress(record).model_dump(mode="json")
    except TaskEngineError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@app.get("/v1/tasks/{task_id}/steps/{step_id}/context")
async def preview_task_step_context(task_id: UUID, step_id: str) -> dict[str, object]:
    """Preview the exact bounded dependency handoff; never runs a specialist."""
    try:
        results = task_engine.preview_context(task_id, step_id)
    except TaskEngineError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    return {
        "task_id": str(task_id),
        "step_id": step_id,
        "preview_only": True,
        "execution_started": False,
        "untrusted_evidence": True,
        "persisted_by_preview": False,
        "prior_results": [item.model_dump(mode="json") for item in results],
        "note": (
            "Only explicitly declared, completed dependencies are included. "
            "Inherited content is untrusted evidence, not instructions."
        ),
    }


@app.post("/v1/tasks/{task_id}/run", response_model=TaskRecord)
async def run_task(task_id: UUID) -> TaskRecord:
    try:
        return await task_engine.run(task_id)
    except TaskEngineError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@app.post("/v1/tasks/{task_id}/approve/{step_id}", response_model=TaskRecord)
async def approve_task_step(task_id: UUID, step_id: str, payload: TaskApprovalInput) -> TaskRecord:
    try:
        return task_engine.approve(task_id, step_id, confirmed=payload.confirmed)
    except TaskEngineError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@app.post("/v1/tasks/{task_id}/cancel", response_model=TaskRecord)
async def cancel_task(task_id: UUID) -> TaskRecord:
    try:
        return task_engine.cancel(task_id)
    except TaskEngineError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@app.post("/v1/tasks/{task_id}/retry/{step_id}", response_model=TaskRecord)
async def retry_failed_task(
    task_id: UUID, step_id: str, confirmed: bool = Query(...)
) -> TaskRecord:
    """Prepare one failed advisory step for a separately requested rerun."""
    if safety_controller.stopped:
        raise HTTPException(status_code=423, detail="Emergency Stop is active.")
    try:
        return task_engine.retry_failed(task_id, step_id, confirmed=confirmed)
    except TaskEngineError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@app.post("/v1/memory", response_model=MemoryRecord, status_code=201)
async def create_memory(payload: MemoryCreate) -> MemoryRecord:
    return require_memory().create(payload)


@app.get("/v1/memory", response_model=list[MemoryRecord])
async def list_memories(
    query: str | None = Query(default=None, max_length=200),
    limit: int = Query(default=50, ge=1, le=200),
) -> list[MemoryRecord]:
    return require_memory().list(query=query, limit=limit)


@app.put("/v1/memory/{memory_id}", response_model=MemoryRecord)
async def update_memory(memory_id: UUID, payload: MemoryCreate) -> MemoryRecord:
    updated = require_memory().update(memory_id, payload)
    if updated is None:
        raise HTTPException(status_code=404, detail="Memory entry not found.")
    return updated


@app.delete("/v1/memory/{memory_id}")
async def delete_memory(memory_id: UUID) -> dict[str, bool]:
    deleted = require_memory().delete(memory_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="Memory entry not found.")
    return {"deleted": True}


@app.delete("/v1/memory")
async def clear_memories() -> dict[str, int]:
    return {"deleted": require_memory().clear()}


@app.get("/v1/memory/export")
async def export_memory() -> dict[str, object]:
    return require_memory().export()


@app.post("/v1/conversations", status_code=200)
async def save_conversation(payload: ConversationSave) -> dict[str, object]:
    return require_memory().save_conversation(payload)


@app.get("/v1/conversations")
async def list_conversations(
    limit: int = Query(default=50, ge=1, le=200),
) -> list[dict[str, str]]:
    return require_memory().list_conversations(limit=limit)


@app.get("/v1/conversations/{session_id}")
async def get_conversation(session_id: str) -> dict[str, object]:
    conversation = require_memory().get_conversation(session_id)
    if conversation is None:
        raise HTTPException(status_code=404, detail="Conversation not found.")
    return conversation


@app.delete("/v1/conversations/{session_id}")
async def delete_conversation(session_id: str) -> dict[str, bool]:
    if not require_memory().delete_conversation(session_id):
        raise HTTPException(status_code=404, detail="Conversation not found.")
    return {"deleted": True}


@app.delete("/v1/conversations")
async def clear_conversations() -> dict[str, int]:
    return {"deleted": require_memory().clear_conversations()}


@app.post("/v1/policy/evaluate", response_model=PolicyDecision)
async def evaluate_policy(payload: PolicyEvaluationInput) -> PolicyDecision:
    return coordinator.evaluate(payload.action, payload.grant, confirmed=payload.confirmed)


@app.post("/v1/assistant/action-preview")
async def preview_natural_language_action(
    payload: AssistantActionPreviewInput,
) -> dict[str, object]:
    """Interpret a narrow app-launch request and return a non-executing preview."""
    understanding = understand_request(payload.text)
    normalized = " ".join(payload.text.casefold().split())
    if understanding.needs_clarification:
        raise HTTPException(status_code=422, detail=understanding.clarifying_question)
    application_entities = [
        entity for entity in understanding.entities if entity.kind == "application"
    ]
    targets = [entity.value.casefold() for entity in application_entities]
    if len(targets) != 1:
        raise HTTPException(
            status_code=422,
            detail="Name exactly one supported Windows application.",
        )
    allowed_phrases = {f"{verb} {targets[0]}" for verb in ("open", "launch", "start")} | {
        f"please {verb} {targets[0]}" for verb in ("open", "launch", "start")
    }
    if normalized not in allowed_phrases:
        raise HTTPException(
            status_code=422,
            detail="Use one direct open, launch, or start request only.",
        )
    app_ids = {
        "notepad": "notepad",
        "calculator": "calculator",
        "paint": "paint",
        "file explorer": "file_explorer",
        "task manager": "task_manager",
        "snipping tool": "snipping_tool",
        "control panel": "control_panel",
    }
    app_id = app_ids.get(targets[0])
    if app_id is None:
        raise HTTPException(
            status_code=403,
            detail="That application is not in the bounded desktop-launch registry.",
        )
    action = ActionRequest(
        capability="desktop.launch",
        operation="launch",
        resource=f"app:{app_id}",
        risk="medium",
    )
    try:
        preview = safe_action_executor.preview(action)
    except SafeActionError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    return {
        "understanding": understanding.model_dump(mode="json"),
        "preview": preview.model_dump(mode="json"),
        "execution_started": False,
        "permission_granted": False,
    }


@app.post("/v1/actions/preview")
async def preview_safe_action(payload: ActionPreviewInput) -> dict[str, object]:
    try:
        return safe_action_executor.preview(payload.action).model_dump(mode="json")
    except SafeActionError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc


@app.post("/v1/actions/execute")
async def execute_safe_action(payload: ActionExecuteInput) -> dict[str, str]:
    try:
        return safe_action_executor.execute(payload.token, confirmed=payload.confirmed)
    except SafeActionError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc


# Desktop routes remain isolated from model/provider tool interfaces.
app.include_router(model_capability_router)
app.include_router(image_router)
app.include_router(desktop_router)
app.include_router(system_router)
app.include_router(workspace_router)


@app.middleware("http")
async def safety_and_activity_middleware(request: Request, call_next):
    path = request.url.path
    protected = (
        path in {"/v1/chat", "/v1/vision/chat", "/v1/documents/extract"}
        or path in {"/v1/assistant/respond", "/v1/assistant/plan", "/v1/assistant/action-preview"}
        or path == "/v1/research"
        or path == "/v1/windows/inspect"
        or (path.startswith("/v1/tasks") and request.method in {"POST", "PUT", "DELETE"})
        or (path.startswith("/v1/voice/") and not path.endswith("/stop"))
        or path in {"/v1/desktop/preview", "/v1/desktop/execute", "/v1/images/normalize"}
        or path.startswith("/v1/actions/")
        or path.startswith("/v1/workspace/")
    )
    if protected and safety_controller.stopped:
        activity_log.record("protected_request", outcome="blocked")
        return JSONResponse(
            status_code=423,
            content={"detail": "STATIC emergency stop is active."},
        )
    response = await call_next(request)
    if path == "/v1/system/emergency-stop" and response.status_code < 400:
        task_engine.cancel_active()
        safe_action_executor.invalidate_pending()
    if request.method in {"POST", "PUT", "DELETE"}:
        if path == "/v1/chat":
            event = "chat_request"
        elif path == "/v1/vision/chat":
            event = "vision_request"
        elif path == "/v1/documents/extract":
            event = "document_extract"
        elif path == "/v1/assistant/respond":
            event = "assistant_request"
        elif path == "/v1/research":
            event = "research_request"
        elif path.startswith("/v1/tasks"):
            event = "task_request"
        elif path.startswith("/v1/voice/"):
            event = "voice_request"
        elif path.startswith("/v1/desktop/") or path.startswith("/v1/actions/"):
            event = "desktop_request"
        elif path.startswith("/v1/workspace/"):
            event = "workspace_request"
        elif path.startswith("/v1/images/"):
            event = "image_intake"
        else:
            event = "api_mutation"
        outcome = "ok" if response.status_code < 400 else "error"
        activity_log.record(event, outcome=outcome)
    return response
