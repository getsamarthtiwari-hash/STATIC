"""Read-only API for conservative, provider-reported model capabilities."""

from fastapi import APIRouter, HTTPException, Query, Request

from static_core.model_capabilities import TaskKind, recommend_models
from static_core.providers.base import ProviderError

router = APIRouter()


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
    task: TaskKind = Query(default=TaskKind.CHAT),
    local_only: bool = Query(default=True),
    max_vram_gb: float | None = Query(default=None, ge=0, le=256),
) -> dict[str, object]:
    """Recommend eligible installed models without changing the active selection."""
    manager = request.app.state.model_manager
    try:
        installed = await manager.list_models()
        profiles = [
            await manager.capability_profile(model.name)
            for model in installed
        ]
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
