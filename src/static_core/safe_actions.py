"""Bounded, preview-first action execution with one-use user confirmation."""

from __future__ import annotations

import secrets
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from threading import RLock

from pydantic import BaseModel, ConfigDict

from static_core.desktop import DesktopController, DesktopError
from static_core.models import ActionRequest, RiskLevel
from static_core.safety import SafetyController


class SafeActionError(RuntimeError):
    """A proposed action is invalid, unapproved, expired, or unavailable."""


class ActionPreview(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    action_id: str
    token: str
    capability: str
    operation: str
    resource: str
    description: str
    expires_at: datetime
    confirmation_required: bool = True
    execution_started: bool = False


@dataclass(frozen=True)
class _PendingAction:
    desktop_token: str
    action_id: str
    capability: str
    operation: str
    resource: str
    expires_at: datetime


class SafeActionExecutor:
    """Execute only registered actions after a fresh, exact, one-use confirmation.

    The initial registry deliberately contains only fixed Windows application launch.
    No caller-supplied executable, command line, script, path, or arbitrary parameters
    are accepted. A preview is not approval and never launches the application.
    """

    def __init__(
        self,
        desktop: DesktopController,
        safety: SafetyController,
        *,
        preview_ttl_seconds: int = 30,
        max_pending: int = 32,
    ) -> None:
        if not 1 <= preview_ttl_seconds <= 120:
            raise ValueError("Preview lifetime must be between 1 and 120 seconds.")
        if max_pending < 1:
            raise ValueError("Pending action limit must be positive.")
        self._desktop = desktop
        self._safety = safety
        self._ttl = preview_ttl_seconds
        self._max_pending = max_pending
        self._pending: dict[str, _PendingAction] = {}
        self._lock = RLock()

    def preview(self, action: ActionRequest, *, now: datetime | None = None) -> ActionPreview:
        if self._safety.stopped:
            raise SafeActionError("Emergency Stop is active.")
        if action.capability != "desktop.launch" or action.operation != "launch":
            raise SafeActionError("This action is not in the safe execution registry.")
        if action.risk is not RiskLevel.MEDIUM:
            raise SafeActionError("The action risk does not match trusted policy.")
        if action.parameters:
            raise SafeActionError("This registered action accepts no caller-supplied parameters.")
        if not action.resource.startswith("app:"):
            raise SafeActionError("Desktop launch resource must identify an allowlisted app.")
        app_id = action.resource.removeprefix("app:")
        if not app_id or app_id != app_id.strip() or ":" in app_id:
            raise SafeActionError("Desktop launch resource is invalid.")
        current = now or datetime.now(UTC)
        expires = current + timedelta(seconds=self._ttl)
        with self._lock:
            self._expire(current)
            if len(self._pending) >= self._max_pending:
                raise SafeActionError("Too many pending actions; wait for a preview to expire.")
            try:
                desktop_preview = self._desktop.preview(app_id, now=current)
            except DesktopError as exc:
                raise SafeActionError(str(exc)) from exc
            token = secrets.token_urlsafe(32)
            self._pending[token] = _PendingAction(
                desktop_token=desktop_preview.token,
                action_id=str(action.action_id),
                capability=action.capability,
                operation=action.operation,
                resource=action.resource,
                expires_at=expires,
            )
        return ActionPreview(
            action_id=str(action.action_id),
            token=token,
            capability=action.capability,
            operation=action.operation,
            resource=action.resource,
            description=desktop_preview.description,
            expires_at=expires,
        )

    def execute(
        self, token: str, *, confirmed: bool, now: datetime | None = None
    ) -> dict[str, str]:
        if not confirmed:
            raise SafeActionError("Explicit confirmation is required; no action was executed.")
        if self._safety.stopped:
            raise SafeActionError("Emergency Stop is active.")
        current = now or datetime.now(UTC)
        with self._lock:
            self._expire(current)
            pending = self._pending.pop(token, None)
            if pending is None:
                raise SafeActionError("Action preview is invalid, expired, or already used.")
            if self._safety.stopped:
                raise SafeActionError("Emergency Stop is active.")
            try:
                return self._desktop.execute(pending.desktop_token, now=current)
            except DesktopError as exc:
                raise SafeActionError(str(exc)) from exc

    def invalidate_pending(self) -> int:
        """Invalidate all outer previews; inner desktop previews are invalidated separately."""
        with self._lock:
            count = len(self._pending)
            self._pending.clear()
            return count

    def _expire(self, now: datetime) -> None:
        remaining: dict[str, _PendingAction] = {}
        for token, pending in self._pending.items():
            if pending.expires_at > now:
                remaining[token] = pending
        self._pending = remaining
