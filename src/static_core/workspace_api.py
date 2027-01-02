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


class SearchInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    query: str = Field(min_length=1, max_length=200)
    limit: int = Field(default=50, ge=1, le=100)
    max_files: int = Field(default=200, ge=1, le=200)


class CreatePreviewInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    path: str = Field(min_length=1, max_length=512)
    content: str = Field(max_length=256 * 1024)


class EditPreviewInput(CreatePreviewInput):
    expected_sha256: str = Field(min_length=64, max_length=64, pattern=r"^[0-9a-f]{64}$")


class ExecuteInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    token: str = Field(min_length=20, max_length=128)


class AssistantWorkspaceInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    text: str = Field(min_length=3, max_length=700)
    content: str | None = Field(default=None, max_length=256 * 1024)
    expected_sha256: str | None = Field(
        default=None, min_length=64, max_length=64, pattern=r"^[0-9a-f]{64}$"
    )


def _workspace_target(text: str, prefix: str) -> str:
    target = text[len(prefix) :].strip()
    if not target or any(character.isspace() for character in target):
        raise HTTPException(
            status_code=422,
            detail="Use one workspace command with a single relative file path.",
        )
    return target



@router.post("/assistant-preview")
async def assistant_workspace_preview(payload: AssistantWorkspaceInput) -> dict[str, object]:
    """Interpret a small exact command grammar; never execute a write during preview."""
    text = " ".join(payload.text.split())
    folded = text.casefold()
    try:
        if folded == "list workspace files":
            return {
                "operation": "list",
                "result": {"files": workspace_controller.list_files()},
                "preview_only": True,
                "execution_started": False,
                "permission_granted": False,
            }
        if folded.startswith("search workspace for "):
            query = text[len("search workspace for ") :].strip()
            if not query:
                raise HTTPException(status_code=422, detail="Provide text to search for.")
            return {
                "operation": "search",
                "result": {"matches": workspace_controller.search_text(query)},
                "preview_only": True,
                "execution_started": False,
                "permission_granted": False,
            }
        if folded.startswith("read workspace file "):
            path = _workspace_target(text, "read workspace file ")
            return {
                "operation": "read",
                "result": workspace_controller.read_text(path),
                "preview_only": True,
                "execution_started": False,
                "permission_granted": False,
            }
        if folded.startswith("create workspace file "):
            if payload.content is None:
                raise HTTPException(status_code=422, detail="File content is required.")
            path = _workspace_target(text, "create workspace file ")
            preview = workspace_controller.preview_create(path, payload.content)
            return {
                "operation": "create",
                "preview": preview.model_dump(mode="json"),
                "confirmation_endpoint": "/v1/workspace/execute-create",
                "preview_only": True,
                "execution_started": False,
                "permission_granted": False,
            }
        if folded.startswith("edit workspace file "):
            if payload.content is None or payload.expected_sha256 is None:
                raise HTTPException(
                    status_code=422,
                    detail="Edited content and the current file SHA-256 are required.",
                )
            path = _workspace_target(text, "edit workspace file ")
            preview = workspace_controller.preview_edit(
                path, payload.content, expected_sha256=payload.expected_sha256
            )
            return {
                "operation": "edit",
                "preview": preview.model_dump(mode="json"),
                "confirmation_endpoint": "/v1/workspace/execute-edit",
                "preview_only": True,
                "execution_started": False,
                "permission_granted": False,
            }
        raise HTTPException(
            status_code=422,
            detail=(
                "Supported commands: list workspace files; search workspace for <text>; "
                "read workspace file <path>; create workspace file <path>; "
                "edit workspace file <path>."
            ),
        )
    except WorkspaceError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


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


@router.post("/search")
async def workspace_search(payload: SearchInput) -> dict[str, object]:
    try:
        return {
            "matches": workspace_controller.search_text(
                payload.query, limit=payload.limit, max_files=payload.max_files
            )
        }
    except WorkspaceError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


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


@router.post("/preview-edit")
async def workspace_preview_edit(payload: EditPreviewInput) -> dict[str, object]:
    try:
        return workspace_controller.preview_edit(
            payload.path, payload.content, expected_sha256=payload.expected_sha256
        ).model_dump(mode="json")
    except WorkspaceError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@router.post("/execute-edit")
async def workspace_execute_edit(payload: ExecuteInput) -> dict[str, object]:
    try:
        return workspace_controller.execute_edit(payload.token)
    except WorkspaceError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
