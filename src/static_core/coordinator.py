"""Coordinator: routes text requests and evaluates proposed actions."""

from static_core.model_manager import ModelManager
from static_core.models import ActionRequest, PermissionGrant, PolicyDecision
from static_core.policy import PolicyEngine
from static_core.providers.base import ChatMessage, ChatResult, ModelProvider
from static_core.request_router import RequestUnderstanding, understand_request


class Coordinator:
    def __init__(
        self,
        policy: PolicyEngine | None = None,
        provider: ModelProvider | None = None,
        model_manager: ModelManager | None = None,
    ) -> None:
        self._policy = policy or PolicyEngine()
        self._provider = provider
        self._model_manager = model_manager

    async def chat(self, messages: list[ChatMessage]) -> ChatResult:
        if self._provider is None:
            raise RuntimeError("No model provider is configured.")
        model = self._model_manager.selected_model if self._model_manager else None
        return await self._provider.chat(messages, model=model)

    async def list_models(self):
        if self._model_manager is None:
            raise RuntimeError("No model manager is configured.")
        return await self._model_manager.list_models()

    async def select_model(self, name: str) -> str:
        if self._model_manager is None:
            raise RuntimeError("No model manager is configured.")
        return await self._model_manager.select_model(name)

    def understand(self, text: str) -> RequestUnderstanding:
        return understand_request(text)

    def evaluate(
        self, action: ActionRequest, grant: PermissionGrant | None, *, confirmed: bool = False
    ) -> PolicyDecision:
        return self._policy.evaluate(action, grant, confirmed=confirmed)
