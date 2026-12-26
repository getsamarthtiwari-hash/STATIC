"""Read-only API for conservative, provider-reported model capabilities."""

from fastapi import APIRouter, HTTPException, Query, Request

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
