"""Read-only API for conservative model capabilities, recommendations, and budgeting."""

from typing import Annotated

from fastapi import APIRouter, HTTPException, Query, Request
from pydantic import BaseModel, ConfigDict, Field

from static_core.context_budget import ContextBudgetError, budget_messages
from static_core.model_capabilities import TaskKind, recommend_models
from static_core.providers.base import ChatMessage, ProviderError

router = APIRouter()


class ContextBudgetInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    model_name: str | None = Field(default=None, min_length=1, max_length=200)
    messages: list[ChatMessage] = Field(min_length=1, max_length=40)
    reserved_output_tokens: int = Field(default=1024, ge=0, le=100000)
    system_overhead_tokens: int = Field(default=1024, ge=0, le=100000)


@router.get("/v1/models/capabilities")
async def model_capabilities(
    request: Request,
    name: str = Query(min_length=1, max_length=200),
) -> dict[str, object]:
    """Inspect one installed model without changing the active model."""
    manager = request.app.state.model_manager
    try:
        profile = await manager.capability_profile(name)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except ProviderError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc

    return {
        "profile": profile.model_dump(),
        "source": "ollama_reported_metadata",
        "capabilities_are_advisory": True,
        "note": (
            "Provider-reported capabilities are declarations, not a runtime guarantee. "
            "VRAM use and structured-output support are not inferred."
        ),
    }


@router.get("/v1/models/recommendations")
async def model_recommendations(
    request: Request,
    task: Annotated[TaskKind, Query()] = TaskKind.CHAT,
    local_only: Annotated[bool, Query()] = True,
    max_vram_gb: Annotated[float | None, Query(ge=0, le=256)] = None,
) -> dict[str, object]:
    """Recommend eligible installed models without changing the active selection."""
    manager = request.app.state.model_manager
    try:
        profiles = await manager.capability_profiles()
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except ProviderError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc

    recommendations = recommend_models(
        task,
        profiles,
        local_only=local_only,
        max_vram_gb=max_vram_gb,
    )
    return {
        "task": task.value,
        "selected_model": manager.selected_model,
        "selection_changed": False,
        "local_only": local_only,
        "max_vram_gb": max_vram_gb,
        "recommendations": [item.model_dump() for item in recommendations],
        "note": (
            "Recommendations are advisory. STATIC has not changed the selected model. "
            "Unknown VRAM estimates are excluded when a VRAM budget is supplied."
        ),
    }


@router.post("/v1/models/context-budget")
async def preview_context_budget(
    payload: ContextBudgetInput,
    request: Request,
) -> dict[str, object]:
    """Preview a safe conversation suffix without changing or sending messages."""
    manager = request.app.state.model_manager
    model_name = payload.model_name or manager.selected_model
    try:
        profile = await manager.capability_profile(model_name)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except ProviderError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc

    if profile.context_window_tokens is None:
        raise HTTPException(
            status_code=409,
            detail="The model context window is not reported; STATIC cannot safely budget it.",
        )

    try:
        result = budget_messages(
            payload.messages,
            context_window_tokens=profile.context_window_tokens,
            reserved_output_tokens=payload.reserved_output_tokens,
            system_overhead_tokens=payload.system_overhead_tokens,
        )
    except ContextBudgetError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    return {
        "model_name": model_name,
        "preview_only": True,
        "messages_sent": False,
        "budget": result.model_dump(),
        "note": (
            "The estimate uses UTF-8 byte length plus fixed message overhead, "
            "not the model's exact tokenizer. No message content is returned or sent."
        ),
    }
