from datetime import UTC, datetime, timedelta
from types import SimpleNamespace

import pytest

from static_core.models import ActionRequest, RiskLevel
from static_core.safe_actions import SafeActionError, SafeActionExecutor


class FakeDesktop:
    def __init__(self):
        self.previews = []
        self.executions = []

    def preview(self, app_id, *, now=None):
        self.previews.append(app_id)
        return SimpleNamespace(
            token=f"desktop-{len(self.previews)}",
            description=f"Open {app_id}",
            expires_at=(now or datetime.now(UTC)) + timedelta(seconds=30),
        )

    def execute(self, token, *, now=None):
        self.executions.append(token)
        return {"launched": token.removeprefix("desktop-")}


class FakeSafety:
    stopped = False


def action(**changes):
    values = {
        "capability": "desktop.launch",
        "operation": "launch",
        "resource": "app:calculator",
        "risk": RiskLevel.MEDIUM,
    }
    values.update(changes)
    return ActionRequest(**values)


def test_preview_does_not_execute_and_confirmation_is_one_use():
    desktop = FakeDesktop()
    executor = SafeActionExecutor(desktop, FakeSafety())
    preview = executor.preview(action())
    assert preview.confirmation_required is True
    assert preview.execution_started is False
    assert desktop.previews == ["calculator"]
    assert desktop.executions == []

    with pytest.raises(SafeActionError, match="Explicit confirmation"):
        executor.execute(preview.token, confirmed=False)
    assert desktop.executions == []

    assert executor.execute(preview.token, confirmed=True) == {"launched": "calculator"}
    with pytest.raises(SafeActionError, match="invalid, expired, or already used"):
        executor.execute(preview.token, confirmed=True)
    assert desktop.executions == ["desktop-1"]


@pytest.mark.parametrize(
    "changes",
    [
        {"capability": "shell"},
        {"operation": "run"},
        {"risk": RiskLevel.LOW},
        {"resource": "app:calculator:extra"},
        {"parameters": {"command": "whoami"}},
    ],
)
def test_preview_rejects_unregistered_or_untrusted_action_shapes(changes):
    desktop = FakeDesktop()
    executor = SafeActionExecutor(desktop, FakeSafety())
    with pytest.raises(SafeActionError):
        executor.preview(action(**changes))
    assert desktop.previews == []


def test_emergency_stop_blocks_preview_and_execution():
    desktop = FakeDesktop()
    safety = FakeSafety()
    executor = SafeActionExecutor(desktop, safety)
    preview = executor.preview(action())
    safety.stopped = True
    with pytest.raises(SafeActionError, match="Emergency Stop"):
        executor.execute(preview.token, confirmed=True)
    with pytest.raises(SafeActionError, match="Emergency Stop"):
        executor.preview(action())
    assert desktop.executions == []


def test_expired_preview_cannot_execute():
    desktop = FakeDesktop()
    executor = SafeActionExecutor(desktop, FakeSafety(), preview_ttl_seconds=2)
    start = datetime.now(UTC)
    preview = executor.preview(action(), now=start)
    with pytest.raises(SafeActionError, match="invalid, expired, or already used"):
        executor.execute(preview.token, confirmed=True, now=start + timedelta(seconds=3))
    assert desktop.executions == []


def test_invalidate_pending_clears_previews():
    desktop = FakeDesktop()
    executor = SafeActionExecutor(desktop, FakeSafety())
    preview = executor.preview(action())
    assert executor.invalidate_pending() == 1
    assert executor.invalidate_pending() == 0
    with pytest.raises(SafeActionError, match="invalid, expired, or already used"):
        executor.execute(preview.token, confirmed=True)
