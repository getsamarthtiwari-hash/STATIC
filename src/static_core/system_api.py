"""System safety, activity, and read-only diagnostics endpoints."""

import asyncio

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, ConfigDict

from static_core.audit import ActivityLog
from static_core.config import get_settings
from static_core.desktop_api import desktop_controller
from static_core.safety import safety_controller
from static_core.system_metrics import collect_system_metrics
from static_core.workspace_api import workspace_controller

router = APIRouter(prefix="/v1/system", tags=["system"])
settings = get_settings()
activity_log = ActivityLog(settings.activity_log_path)

if safety_controller.stopped:
    desktop_controller.emergency_stop()
    workspace_controller.emergency_stop()


class ResumeInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    confirmed: bool = False


@router.get("/safety")
async def safety_status() -> dict[str, bool]:
    return {"emergency_stop": safety_controller.stopped}


@router.post("/emergency-stop")
async def emergency_stop() -> dict[str, bool]:
    safety_controller.stop()
    desktop_controller.emergency_stop()
    workspace_controller.emergency_stop()
    activity_log.record("emergency_stop", outcome="blocked")
    return {"emergency_stop": True}


@router.post("/resume")
async def resume(payload: ResumeInput) -> dict[str, bool]:
    try:
        safety_controller.resume(confirmed=payload.confirmed)
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    desktop_controller.reset_stop()
    workspace_controller.reset_stop()
    activity_log.record("safety_resume")
    return {"emergency_stop": False}


@router.get("/activity")
async def activity() -> dict[str, object]:
    entries: list[dict[str, object]] = []
    path = activity_log.path
    if path.exists():
        for line in path.read_text(encoding="utf-8").splitlines()[-200:]:
            try:
                import json

                value = json.loads(line)
                if isinstance(value, dict):
                    entries.append(value)
            except ValueError:
                continue
    return {"entries": entries}


@router.get("/metrics")
async def system_metrics() -> dict[str, object]:
    """Return bounded local resource telemetry without personal file or device identifiers."""
    return await asyncio.to_thread(collect_system_metrics)
