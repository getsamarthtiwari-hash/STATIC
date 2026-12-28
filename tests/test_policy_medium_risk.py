from datetime import UTC, datetime, timedelta

from static_core.models import ActionRequest, PermissionGrant, RiskLevel
from static_core.policy import PolicyEngine


def test_medium_risk_always_requires_confirmation_even_if_grant_opts_out() -> None:
    now = datetime.now(UTC)
    grant = PermissionGrant(
        capability="desktop.launch",
        operations=frozenset({"launch"}),
        resource_scope=frozenset({"calculator"}),
        granted_at=now - timedelta(seconds=1),
        expires_at=now + timedelta(minutes=2),
        requires_confirmation=False,
    )
    action = ActionRequest(
        capability="desktop.launch",
        operation="launch",
        resource="calculator",
        risk=RiskLevel.MEDIUM,
    )
    decision = PolicyEngine().evaluate(action, grant, now=now)
    assert decision.allowed is False
    assert "confirmation" in decision.reason
