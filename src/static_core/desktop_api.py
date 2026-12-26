"""HTTP surface for explicit preview-and-confirm desktop actions."""

from typing import Literal

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, ConfigDict, Field

from static_core.config import get_settings
from static_core.desktop import DesktopController, DesktopError

router = APIRouter(prefix="/v1/desktop", tags=["desktop"])
settings = get_settings()
desktop_controller = DesktopController(enabled=settings.desktop_enabled)


class PreviewInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    app_id: str = Field(min_length=1, max_length=40)


class WindowStatePreviewInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    window_token: str = Field(min_length=20, max_length=128)
    action: Literal["minimize", "restore"]


class FocusPreviewInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    window_token: str = Field(min_length=20, max_length=128)


class ExecuteInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    token: str = Field(min_length=20, max_length=128)


@router.get("/status")
async def desktop_status() -> dict[str, object]:
    return {
        "enabled": desktop_controller.enabled,
        "available_apps": desktop_controller.available_apps,
        "confirmation_required": True,
    }


@router.get("/windows")
async def desktop_windows() -> dict[str, object]:
    try:
        return {"windows": desktop_controller.list_windows()}
    except DesktopError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc



@router.post("/window-state/preview")
async def desktop_window_state_preview(
    payload: WindowStatePreviewInput,
) -> dict[str, object]:
    try:
        return desktop_controller.preview_window_state(
            payload.window_token, payload.action
        )
    except DesktopError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc


@router.post("/window-state/execute")
async def desktop_window_state_execute(payload: ExecuteInput) -> dict[str, str]:
    try:
        return desktop_controller.execute_window_state(payload.token)
    except DesktopError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc


@router.post("/focus/preview")
async def desktop_focus_preview(payload: FocusPreviewInput) -> dict[str, object]:
    try:
        return desktop_controller.preview_focus(payload.window_token)
    except DesktopError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc


@router.post("/focus/execute")
async def desktop_focus_execute(payload: ExecuteInput) -> dict[str, str]:
    try:
        return desktop_controller.focus_window(payload.token)
    except DesktopError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc


@router.post("/preview")
async def desktop_preview(payload: PreviewInput) -> dict[str, object]:
    try:
        return desktop_controller.preview(payload.app_id).model_dump(mode="json")
    except DesktopError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc


@router.post("/execute")
async def desktop_execute(payload: ExecuteInput) -> dict[str, str]:
    try:
        return desktop_controller.execute(payload.token)
    except DesktopError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
