"""Coordinator: validates chat inputs and evaluates proposed actions."""

from static_core.models import ActionRequest, PermissionGrant, PolicyDecision
from static_core.policy import PolicyEngine
from static_core.providers.base import ChatMessage, ChatResult, ModelProvider


class Coordinator:
    def __init__(
        self, policy: PolicyEngine | None = None, provider: ModelProvider | None = None
    ) -> None:
        self._policy = policy or PolicyEngine()
        self._provider = provider

    async def chat(self, messages: list[ChatMessage]) -> ChatResult:
        if self._provider is None:
            raise RuntimeError("No model provider is configured.")
        return await self._provider.chat(messages)

    def evaluate(
        self, action: ActionRequest, grant: PermissionGrant | None, *, confirmed: bool = False
    ) -> PolicyDecision:
        return self._policy.evaluate(action, grant, confirmed=confirmed)
