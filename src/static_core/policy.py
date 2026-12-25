"""Fail-closed policy evaluation. This module never performs an action."""

from datetime import UTC, datetime

from static_core.models import ActionRequest, PermissionGrant, PolicyDecision, RiskLevel


class PolicyEngine:
    """Evaluate proposed actions against explicit, narrowly scoped grants."""


    def evaluate(
        self,
        action: ActionRequest,
        grant: PermissionGrant | None,
        *,
        confirmed: bool = False,
        now: datetime | None = None,
    ) -> PolicyDecision:
        if grant is None:
            return PolicyDecision(allowed=False, reason="No permission grant was supplied.")

        current_time = now or datetime.now(UTC)
        if current_time.tzinfo is None or grant.expires_at.tzinfo is None:
            return PolicyDecision(allowed=False, reason="Timezone-aware timestamps are required.")
        if grant.granted_at.tzinfo is None:
            return PolicyDecision(allowed=False, reason="Grant timestamp must include a timezone.")
        if grant.expires_at <= current_time:
            return PolicyDecision(allowed=False, reason="Permission grant has expired.")
        if grant.granted_at > current_time:
            return PolicyDecision(allowed=False, reason="Permission grant is not active yet.")
        if action.risk is RiskLevel.HIGH:
            return PolicyDecision(
                allowed=False, reason="High-impact actions are disabled in this build."
            )
        if action.capability != grant.capability:
            return PolicyDecision(allowed=False, reason="Capability is outside the grant.")
        if action.operation not in grant.operations:
            return PolicyDecision(allowed=False, reason="Operation is outside the grant.")
        if action.resource not in grant.resource_scope:
            return PolicyDecision(allowed=False, reason="Resource is outside the grant scope.")
        needs_confirmation = grant.requires_confirmation or action.risk is RiskLevel.MEDIUM
        if needs_confirmation and not confirmed:
            return PolicyDecision(allowed=False, reason="Explicit user confirmation is required.")

        return PolicyDecision(
            allowed=True,
            reason="Action passed policy evaluation; no action has been executed.",
            grant_id=grant.grant_id,
        )
