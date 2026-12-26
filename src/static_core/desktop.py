"""Narrow, preview-first Windows desktop actions. No shell or caller-supplied commands."""

from __future__ import annotations

import secrets
import subprocess
import sys
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from pydantic import BaseModel, ConfigDict

from static_core.window_control import (
    WindowControlError,
    enumerate_visible_windows,
    focus_visible_window,
    set_visible_window_state,
)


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


@dataclass(frozen=True)
class _ListedWindow:
    handle: int
    title: str
    is_foreground: bool
    process_id: int
    expires_at: datetime


@dataclass(frozen=True)
class _PendingFocus:
    handle: int
    title: str
    process_id: int
    expires_at: datetime


@dataclass(frozen=True)
class _PendingWindowState:
    handle: int
    title: str
    process_id: int
    action: str
    expires_at: datetime


class DesktopController:
    """Launch only fixed Windows apps after an explicit preview/confirm sequence."""

    _APPS = {
        "calculator": ("calc.exe", "Open Windows Calculator"),
        "notepad": ("notepad.exe", "Open Windows Notepad"),
        "paint": ("mspaint.exe", "Open Microsoft Paint"),
    }

    def __init__(self, *, enabled: bool = False, preview_ttl_seconds: int = 30) -> None:
        self.enabled = enabled
        self.preview_ttl_seconds = preview_ttl_seconds
        self._pending: dict[str, _Pending] = {}
        self._window_tokens: dict[str, _ListedWindow] = {}
        self._pending_focus: dict[str, _PendingFocus] = {}
        self._pending_window_state: dict[str, _PendingWindowState] = {}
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

    def list_windows(self, *, now: datetime | None = None) -> list[dict[str, object]]:
        """Return one user-requested snapshot of visible window titles."""
        if not self.enabled:
            raise DesktopError("Desktop integration is disabled.")
        if self._stopped:
            raise DesktopError("Desktop actions are stopped.")
        if sys.platform != "win32":
            raise DesktopError("Window discovery is available only on Windows.")
        current = now or datetime.now(UTC)
        self._expire(current)
        try:
            visible = enumerate_visible_windows(limit=100)
        except WindowControlError as exc:
            raise DesktopError(str(exc)) from exc
        self._window_tokens.clear()
        self._pending_focus.clear()
        self._pending_window_state.clear()
        results: list[dict[str, object]] = []
        expires = current + timedelta(seconds=self.preview_ttl_seconds)
        for window in visible[:100]:
            token = secrets.token_urlsafe(24)
            self._window_tokens[token] = _ListedWindow(
                handle=window.handle,
                title=window.title,
                is_foreground=window.is_foreground,
                process_id=window.process_id,
                expires_at=expires,
            )
            results.append(
                {
                    "window_token": token,
                    "title": window.title,
                    "is_foreground": window.is_foreground,
                }
            )
        return results

    def preview_focus(self, window_token: str, *, now: datetime | None = None) -> dict[str, object]:
        """Create a short-lived, single-use preview to focus a listed window."""
        if not self.enabled or self._stopped:
            raise DesktopError("Desktop actions are unavailable or stopped.")
        if sys.platform != "win32":
            raise DesktopError("Window focusing is available only on Windows.")
        current = now or datetime.now(UTC)
        self._expire(current)
        window = self._window_tokens.pop(window_token, None)
        if window is None:
            raise DesktopError("Window selection is invalid or expired. Refresh the list.")
        if len(self._pending_focus) >= 32:
            raise DesktopError("Too many pending window previews; wait and try again.")
        token = secrets.token_urlsafe(32)
        expires = current + timedelta(seconds=self.preview_ttl_seconds)
        self._pending_focus[token] = _PendingFocus(
            handle=window.handle,
            title=window.title,
            process_id=window.process_id,
            expires_at=expires,
        )
        return {
            "token": token,
            "title": window.title,
            "description": f"Bring this window to the foreground: {window.title}",
            "expires_at": expires,
        }

    def focus_window(self, token: str, *, now: datetime | None = None) -> dict[str, str]:
        """Focus only a previously previewed, still-visible window."""
        if not self.enabled or self._stopped:
            raise DesktopError("Desktop actions are unavailable or stopped.")
        if sys.platform != "win32":
            raise DesktopError("Window focusing is available only on Windows.")
        current = now or datetime.now(UTC)
        self._expire(current)
        pending = self._pending_focus.pop(token, None)
        if pending is None:
            raise DesktopError("Window preview is invalid, expired, or already used.")
        try:
            focus_visible_window(pending.handle, pending.process_id)
        except WindowControlError as exc:
            raise DesktopError(str(exc)) from exc
        return {"focused": pending.title}


    def preview_window_state(
        self, window_token: str, action: str, *, now: datetime | None = None
    ) -> dict[str, object]:
        """Create a single-use preview for minimizing or restoring a listed window."""
        if not self.enabled or self._stopped:
            raise DesktopError("Desktop actions are unavailable or stopped.")
        if sys.platform != "win32":
            raise DesktopError("Window state changes are available only on Windows.")
        if action not in {"minimize", "restore"}:
            raise DesktopError("Only minimize and restore actions are supported.")
        current = now or datetime.now(UTC)
        self._expire(current)
        window = self._window_tokens.pop(window_token, None)
        if window is None:
            raise DesktopError("Window selection is invalid or expired. Refresh the list.")
        if len(self._pending_window_state) >= 32:
            raise DesktopError("Too many pending window previews; wait and try again.")
        token = secrets.token_urlsafe(32)
        expires = current + timedelta(seconds=self.preview_ttl_seconds)
        self._pending_window_state[token] = _PendingWindowState(
            handle=window.handle,
            title=window.title,
            process_id=window.process_id,
            action=action,
            expires_at=expires,
        )
        verb = "Minimize" if action == "minimize" else "Restore"
        return {
            "token": token,
            "title": window.title,
            "action": action,
            "description": f"{verb} this window: {window.title}",
            "expires_at": expires,
        }

    def execute_window_state(
        self, token: str, *, now: datetime | None = None
    ) -> dict[str, str]:
        """Apply one confirmed minimize/restore action to the same window process."""
        if not self.enabled or self._stopped:
            raise DesktopError("Desktop actions are unavailable or stopped.")
        if sys.platform != "win32":
            raise DesktopError("Window state changes are available only on Windows.")
        current = now or datetime.now(UTC)
        self._expire(current)
        pending = self._pending_window_state.pop(token, None)
        if pending is None:
            raise DesktopError("Window state preview is invalid, expired, or already used.")
        try:
            set_visible_window_state(
                pending.handle, pending.process_id, pending.action
            )
        except WindowControlError as exc:
            raise DesktopError(str(exc)) from exc
        return {"action": pending.action, "window": pending.title}

    def emergency_stop(self) -> None:
        self._stopped = True
        self._pending.clear()
        self._window_tokens.clear()
        self._pending_focus.clear()
        self._pending_window_state.clear()

    def reset_stop(self) -> None:
        """Re-arm only through an explicit local administrator/UI action."""
        self._stopped = False

    def _expire(self, now: datetime) -> None:
        self._pending = {
            token: pending for token, pending in self._pending.items() if pending.expires_at > now
        }
        self._window_tokens = {
            token: window
            for token, window in self._window_tokens.items()
            if window.expires_at > now
        }
        self._pending_focus = {
            token: pending
            for token, pending in self._pending_focus.items()
            if pending.expires_at > now
        }
        self._pending_window_state = {
            token: pending
            for token, pending in self._pending_window_state.items()
            if pending.expires_at > now
        }
