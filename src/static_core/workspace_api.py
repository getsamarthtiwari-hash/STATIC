"""HTTP API for bounded, confirmation-gated workspace operations."""

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, ConfigDict, Field

from static_core.config import get_settings
from static_core.workspace import WorkspaceController, WorkspaceError

router = APIRouter(prefix="/v1/workspace", tags=["workspace"])
settings = get_settings()
workspace_controller = WorkspaceController(
    settings.workspace_root,
    enabled=settings.workspace_enabled,
)


class ReadInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    path: str = Field(min_length=1, max_length=512)


class CreatePreviewInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    path: str = Field(min_length=1, max_length=512)
    content: str = Field(max_length=256 * 1024)


class ExecuteInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    token: str = Field(min_length=20, max_length=128)


@router.get("/status")
async def workspace_status() -> dict[str, object]:
    return workspace_controller.status()


@router.get("/files")
async def workspace_files(limit: int = 100) -> dict[str, object]:
    try:
        return {"files": workspace_controller.list_files(limit=limit)}
    except WorkspaceError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc


@router.post("/read")
async def workspace_read(payload: ReadInput) -> dict[str, object]:
    try:
        return workspace_controller.read_text(payload.path)
    except WorkspaceError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.post("/preview-create")
async def workspace_preview_create(payload: CreatePreviewInput) -> dict[str, object]:
    try:
        return workspace_controller.preview_create(payload.path, payload.content).model_dump(
            mode="json"
        )
    except WorkspaceError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@router.post("/execute-create")
async def workspace_execute_create(payload: ExecuteInput) -> dict[str, object]:
    try:
        return workspace_controller.execute_create(payload.token)
    except WorkspaceError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
