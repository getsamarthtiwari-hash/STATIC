"""Coordinator: routes text requests and evaluates proposed actions."""

from static_core.context_budget import ContextBudgetError, budget_messages
from static_core.model_manager import ModelManager
from static_core.models import ActionRequest, PermissionGrant, PolicyDecision
from static_core.policy import PolicyEngine
from static_core.providers.base import ChatMessage, ChatResult, ModelProvider, ProviderError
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
        if self._model_manager is None or model is None:
            raise ProviderError("A selected local model is required for safe context budgeting.")

        # Inspect provider metadata before every chat. The manager caches profiles
        # for this process and invalidates them when the user changes model.
        try:
            profile = await self._model_manager.capability_profile(model)
        except ValueError as exc:
            raise ProviderError("The selected local model is no longer installed.") from exc
        if profile.context_window_tokens is None:
            raise ProviderError(
                "The selected model does not report its context window; "
                "STATIC will not guess or send an unbudgeted conversation."
            )

        try:
            budget = budget_messages(
                messages,
                context_window_tokens=profile.context_window_tokens,
            )
        except (ContextBudgetError, ValueError) as exc:
            raise ProviderError(f"The conversation cannot safely fit this model: {exc}") from exc

        selected_messages = [messages[index] for index in budget.kept_message_indices]
        result = await self._provider.chat(selected_messages, model=model)
        return result.model_copy(update={"context_budget": budget.model_dump()})

    async def chat_with_image(self, messages: list[ChatMessage], image_data: bytes) -> ChatResult:
        """Run an explicitly requested image question on the selected local vision model."""
        if self._provider is None:
            raise RuntimeError("No model provider is configured.")
        if self._model_manager is None:
            raise ProviderError("A selected local model is required for vision requests.")
        model = self._model_manager.selected_model
        if not model:
            raise ProviderError("A selected local model is required for vision requests.")
        try:
            profile = await self._model_manager.capability_profile(model)
        except ValueError as exc:
            raise ProviderError("The selected local model is no longer installed.") from exc
        if not profile.supports_vision:
            raise ProviderError(
                "The selected model does not report vision support. "
                "Choose an installed local vision-capable model explicitly."
            )
        if profile.context_window_tokens is None:
            raise ProviderError(
                "The selected vision model does not report its context window; "
                "STATIC will not guess or send an unbudgeted conversation."
            )
        if not image_data:
            raise ProviderError("The normalized image is empty.")
        try:
            budget = budget_messages(
                messages,
                context_window_tokens=profile.context_window_tokens,
                system_overhead_tokens=1024 + 8192,
            )
        except (ContextBudgetError, ValueError) as exc:
            raise ProviderError(
                f"The conversation and image cannot safely fit this model: {exc}"
            ) from exc

        selected_messages = [messages[index] for index in budget.kept_message_indices]
        chat_with_image = getattr(self._provider, "chat_with_image", None)
        if chat_with_image is None:
            raise ProviderError("The configured local provider does not support image chat.")
        result = await chat_with_image(selected_messages, image_data, model=model)
        return result.model_copy(update={"context_budget": budget.model_dump()})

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
