from datetime import UTC, datetime, timedelta

import pytest

from static_core.models import ActionRequest, PermissionGrant, RiskLevel
from static_core.policy import PolicyEngine


@pytest.fixture
def now() -> datetime:
    return datetime.now(UTC)


@pytest.fixture
def grant(now: datetime) -> PermissionGrant:
    return PermissionGrant(
        capability="files.read",
        operations=frozenset({"list", "read"}),
        resource_scope=frozenset({"workspace/docs"}),
        granted_at=now - timedelta(minutes=1),
        expires_at=now + timedelta(minutes=10),
        requires_confirmation=True,
    )


@pytest.fixture
def action() -> ActionRequest:
    return ActionRequest(
        capability="files.read",
        operation="read",
        resource="workspace/docs",
        risk=RiskLevel.LOW,
    )


def test_allows_scoped_action_after_confirmation(
    action: ActionRequest, grant: PermissionGrant, now: datetime
) -> None:
    decision = PolicyEngine().evaluate(action, grant, confirmed=True, now=now)
    assert decision.allowed is True
    assert decision.grant_id == grant.grant_id


def test_denies_without_confirmation(action: ActionRequest, grant: PermissionGrant) -> None:
    decision = PolicyEngine().evaluate(action, grant)
    assert decision.allowed is False
    assert "confirmation" in decision.reason


def test_denies_resource_outside_scope(grant: PermissionGrant, now: datetime) -> None:
    action = ActionRequest(
        capability="files.read",
        operation="read",
        resource="workspace/private",
        risk=RiskLevel.LOW,
    )
    decision = PolicyEngine().evaluate(action, grant, confirmed=True, now=now)
    assert decision.allowed is False
    assert "scope" in decision.reason


def test_denies_operation_outside_scope(grant: PermissionGrant, now: datetime) -> None:
    action = ActionRequest(
        capability="files.read",
        operation="delete",
        resource="workspace/docs",
        risk=RiskLevel.LOW,
    )
    decision = PolicyEngine().evaluate(action, grant, confirmed=True, now=now)
    assert decision.allowed is False


def test_denies_expired_grant(action: ActionRequest, grant: PermissionGrant, now: datetime) -> None:
    expired = grant.model_copy(update={"expires_at": now - timedelta(seconds=1)})
    decision = PolicyEngine().evaluate(action, expired, confirmed=True, now=now)
    assert decision.allowed is False
    assert "expired" in decision.reason


def test_high_impact_actions_are_disabled(grant: PermissionGrant, now: datetime) -> None:
    action = ActionRequest(
        capability="files.read",
        operation="read",
        resource="workspace/docs",
        risk=RiskLevel.HIGH,
    )
    decision = PolicyEngine().evaluate(action, grant, confirmed=True, now=now)
    assert decision.allowed is False
    assert "disabled" in decision.reason


def test_denies_naive_grant_timestamps(action: ActionRequest, grant: PermissionGrant) -> None:
    naive = grant.model_copy(update={"expires_at": datetime.now() + timedelta(hours=1)})
    decision = PolicyEngine().evaluate(action, naive, confirmed=True)
    assert decision.allowed is False


def test_denies_future_grant(action: ActionRequest, grant: PermissionGrant, now: datetime) -> None:
    future = grant.model_copy(update={"granted_at": now + timedelta(minutes=1)})
    decision = PolicyEngine().evaluate(action, future, confirmed=True, now=now)
    assert decision.allowed is False
