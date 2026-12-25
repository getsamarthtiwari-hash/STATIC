"""Loopback-only API for chat and policy evaluation."""

import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, ConfigDict, Field

from static_core.config import get_settings
from static_core.coordinator import Coordinator
from static_core.models import ActionRequest, PermissionGrant, PolicyDecision
from static_core.providers.base import ChatMessage, ProviderError
from static_core.providers.ollama import OllamaProvider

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


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    logger.info("STATIC API starting in %s mode", settings.environment)
    yield
    logger.info("STATIC API shutting down")


app = FastAPI(
    title=settings.app_name,
    version="0.1.0",
    description="Local-first assistant foundation. No operating-system action execution.",
    lifespan=lifespan,
)
coordinator = Coordinator(provider=OllamaProvider(settings))


@app.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok", "service": "static-core"}


@app.get("/v1/status")
async def status() -> dict[str, str]:
    return {
        "application": settings.app_name,
        "environment": settings.environment,
        "provider": "ollama",
        "model": settings.ollama_model,
    }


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
