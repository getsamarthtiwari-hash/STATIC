"""Narrow, preview-first Windows desktop actions. No shell or caller-supplied commands."""

from __future__ import annotations

import secrets
import subprocess
import sys
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from pydantic import BaseModel, ConfigDict


class DesktopError(RuntimeError):
    """A safe desktop-controller failure."""


class DesktopPreview(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    token: str
    app_id: str
    description: str
    expires_at: datetime


@dataclass(frozen=True)
class _Pending:
    app_id: str
    expires_at: datetime


class DesktopController:
    """Launch only fixed Windows apps after an explicit preview/confirm sequence."""

    _APPS = {
        "calculator": ("calc.exe", "Open Windows Calculator"),
        "notepad": ("notepad.exe", "Open Windows Notepad"),
        "paint": ("mspaint.exe", "Open Microsoft Paint"),
        "file_explorer": ("explorer.exe", "Open Windows File Explorer"),
        "task_manager": ("taskmgr.exe", "Open Windows Task Manager"),
        "snipping_tool": ("SnippingTool.exe", "Open Windows Snipping Tool"),
        "control_panel": ("control.exe", "Open Windows Control Panel"),
    }

    def __init__(self, *, enabled: bool = False, preview_ttl_seconds: int = 30) -> None:
        self.enabled = enabled
        self.preview_ttl_seconds = preview_ttl_seconds
        self._pending: dict[str, _Pending] = {}
        self._stopped = False

    @property
    def available_apps(self) -> list[str]:
        return sorted(self._APPS) if self.enabled and sys.platform == "win32" else []

    def preview(self, app_id: str, *, now: datetime | None = None) -> DesktopPreview:
        if not self.enabled:
            raise DesktopError("Desktop integration is disabled.")
        if self._stopped:
            raise DesktopError("Desktop actions are stopped.")
        if sys.platform != "win32":
            raise DesktopError("Desktop actions are available only on Windows.")
        if app_id not in self._APPS:
            raise DesktopError("This application is not on the STATIC allowlist.")
        current = now or datetime.now(UTC)
        self._expire(current)
        if len(self._pending) >= 32:
            raise DesktopError("Too many pending previews; wait and try again.")
        token = secrets.token_urlsafe(32)
        expires = current + timedelta(seconds=self.preview_ttl_seconds)
        self._pending[token] = _Pending(app_id, expires)
        return DesktopPreview(
            token=token, app_id=app_id, description=self._APPS[app_id][1], expires_at=expires
        )

    def execute(self, token: str, *, now: datetime | None = None) -> dict[str, str]:
        if not self.enabled or self._stopped:
            raise DesktopError("Desktop actions are unavailable or stopped.")
        if sys.platform != "win32":
            raise DesktopError("Desktop actions are available only on Windows.")
        current = now or datetime.now(UTC)
        self._expire(current)
        pending = self._pending.pop(token, None)
        if pending is None:
            raise DesktopError("Preview token is invalid, expired, or already used.")
        executable = self._APPS[pending.app_id][0]
        try:
            subprocess.Popen([executable], shell=False, close_fds=True)
        except OSError as exc:
            raise DesktopError("Windows could not launch the approved application.") from exc
        return {"launched": pending.app_id}

    def emergency_stop(self) -> None:
        self._stopped = True
        self._pending.clear()

    def reset_stop(self) -> None:
        """Re-arm only through an explicit local administrator/UI action."""
        self._stopped = False

    def _expire(self, now: datetime) -> None:
        self._pending = {
            token: pending for token, pending in self._pending.items() if pending.expires_at > now
        }
