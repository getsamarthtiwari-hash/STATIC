"""Fail-closed policy evaluation. This module never performs an action."""

from datetime import UTC, datetime

from static_core.models import ActionRequest, PermissionGrant, PolicyDecision, RiskLevel


# Risk is assigned by trusted application policy, never by model output or a caller.
# Only operations that have a defined risk class are eligible for a grant check.
_OPERATION_RISKS: dict[tuple[str, str], RiskLevel] = {
    ("files.read", "list"): RiskLevel.LOW,
    ("files.read", "read"): RiskLevel.LOW,
    ("system.read", "status"): RiskLevel.LOW,
    ("system.read", "inspect"): RiskLevel.LOW,
    ("desktop.launch", "launch"): RiskLevel.MEDIUM,
    ("files.write", "create"): RiskLevel.MEDIUM,
    ("files.write", "update"): RiskLevel.MEDIUM,
    ("files.write", "rename"): RiskLevel.MEDIUM,
    ("files.write", "move"): RiskLevel.MEDIUM,
    ("files.delete", "delete"): RiskLevel.HIGH,
}


class PolicyEngine:
    """Evaluate proposals against a trusted risk catalogue and narrow explicit grants.

    A successful decision is an evaluation result only. It is not an execution token,
    does not persist a grant, and does not authorize a tool to run.
    """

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

        trusted_risk = _OPERATION_RISKS.get((action.capability, action.operation))
        if trusted_risk is None:
            return PolicyDecision(
                allowed=False,
                reason="This capability and operation are not in the trusted policy catalogue.",
            )
        if action.risk is not trusted_risk:
            return PolicyDecision(
                allowed=False,
                reason="The proposed risk level does not match the trusted policy classification.",
            )
        if trusted_risk is RiskLevel.HIGH:
            return PolicyDecision(
                allowed=False, reason="High-impact actions are disabled in this build."
            )

        current_time = now or datetime.now(UTC)
        if current_time.tzinfo is None or grant.expires_at.tzinfo is None:
            return PolicyDecision(allowed=False, reason="Timezone-aware timestamps are required.")
        if grant.granted_at.tzinfo is None:
            return PolicyDecision(allowed=False, reason="Grant timestamp must include a timezone.")
        if grant.expires_at <= current_time:
            return PolicyDecision(allowed=False, reason="Permission grant has expired.")
        if grant.granted_at > current_time:
            return PolicyDecision(allowed=False, reason="Permission grant is not active yet.")
        if action.capability != grant.capability:
            return PolicyDecision(allowed=False, reason="Capability is outside the grant.")
        if action.operation not in grant.operations:
            return PolicyDecision(allowed=False, reason="Operation is outside the grant.")
        if action.resource not in grant.resource_scope:
            return PolicyDecision(allowed=False, reason="Resource is outside the grant scope.")

        needs_confirmation = grant.requires_confirmation or trusted_risk is RiskLevel.MEDIUM
        if needs_confirmation and not confirmed:
            return PolicyDecision(allowed=False, reason="Explicit user confirmation is required.")

        return PolicyDecision(
            allowed=True,
            reason="Action passed policy evaluation; no action has been executed.",
            grant_id=grant.grant_id,
        )
