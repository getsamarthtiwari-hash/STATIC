"""Loopback-only API for local model intelligence and policy evaluation."""

import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, ConfigDict, Field, model_validator

from static_core.config import get_settings
from static_core.coordinator import Coordinator
from static_core.model_manager import ModelManager
from static_core.models import ActionRequest, PermissionGrant, PolicyDecision
from static_core.providers.base import ChatMessage, ProviderError
from static_core.providers.ollama import OllamaProvider
from static_core.request_router import RequestUnderstanding

settings = get_settings()
logging.basicConfig(level=settings.log_level.upper())
logger = logging.getLogger("static")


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


class ModelSelectionInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: str = Field(min_length=1, max_length=200)


class UnderstandInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    text: str = Field(min_length=1, max_length=32000)


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    logger.info("STATIC API starting in %s mode", settings.environment)
    yield
    logger.info("STATIC API shutting down")


app = FastAPI(
    title=settings.app_name,
    version="0.2.0",
    description="Local-first assistant foundation. No operating-system action execution.",
    lifespan=lifespan,
)
provider = OllamaProvider(settings)
model_manager = ModelManager(provider, settings.ollama_model)
coordinator = Coordinator(provider=provider, model_manager=model_manager)


@app.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok", "service": "static-core"}


@app.get("/v1/status")
async def status() -> dict[str, str]:
    return {
        "application": settings.app_name,
        "environment": settings.environment,
        "provider": "ollama",
        "model": model_manager.selected_model,
    }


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
    return {"content": result.content, "model": result.model, "provider": result.provider}


@app.post("/v1/policy/evaluate", response_model=PolicyDecision)
async def evaluate_policy(payload: PolicyEvaluationInput) -> PolicyDecision:
    return coordinator.evaluate(payload.action, payload.grant, confirmed=payload.confirmed)
