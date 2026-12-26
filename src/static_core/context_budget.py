"""Conservative context-window budgeting without lossy message truncation."""

from pydantic import BaseModel, ConfigDict, Field

from static_core.providers.base import ChatMessage


class ContextBudgetError(ValueError):
    """The latest user turn cannot safely fit in the available context."""


class ContextBudgetResult(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    kept_message_indices: list[int]
    estimated_input_tokens: int = Field(ge=0)
    available_input_tokens: int = Field(ge=1)
    dropped_message_count: int = Field(ge=0)
    context_window_tokens: int = Field(ge=1)
    reserved_output_tokens: int = Field(ge=0)
    system_overhead_tokens: int = Field(ge=0)
    estimation_method: str = "utf8_bytes_plus_message_overhead"


def estimate_message_tokens(message: ChatMessage, *, overhead_tokens: int = 8) -> int:
    """Return a conservative byte-based estimate, not a tokenizer measurement."""
    if overhead_tokens < 0:
        raise ValueError("overhead_tokens must be non-negative")
    return len(message.content.encode("utf-8")) + overhead_tokens


def budget_messages(
    messages: list[ChatMessage],
    *,
    context_window_tokens: int,
    reserved_output_tokens: int = 1024,
    system_overhead_tokens: int = 1024,
    per_message_overhead_tokens: int = 8,
) -> ContextBudgetResult:
    """Keep the newest contiguous conversation suffix that fits the budget.

    UTF-8 byte length is used as a conservative upper-bound estimate for text
    tokens, with a fixed per-message allowance. This is deliberately not presented
    as tokenizer-exact. Messages are never truncated or rewritten. The latest user
    message is mandatory; if it cannot fit, the caller receives an explicit error.
    """
    if not messages:
        raise ContextBudgetError("At least one conversation message is required.")
    if messages[-1].role != "user":
        raise ContextBudgetError("The conversation must end with a user message.")
    if context_window_tokens < 1:
        raise ValueError("context_window_tokens must be positive")
    if reserved_output_tokens < 0 or system_overhead_tokens < 0:
        raise ValueError("reserved token allowances must be non-negative")
    if per_message_overhead_tokens < 0:
        raise ValueError("per_message_overhead_tokens must be non-negative")

    available = context_window_tokens - reserved_output_tokens - system_overhead_tokens
    if available < 1:
        raise ContextBudgetError("Reserved output and system allowances consume the context.")

    kept_indices: list[int] = []
    estimated = 0
    for index in range(len(messages) - 1, -1, -1):
        message_cost = estimate_message_tokens(
            messages[index], overhead_tokens=per_message_overhead_tokens
        )
        if estimated + message_cost > available:
            break
        estimated += message_cost
        kept_indices.append(index)

    if not kept_indices or kept_indices[-1] != len(messages) - 1:
        raise ContextBudgetError("The latest user message does not fit in the available context.")

    kept_indices.reverse()
    return ContextBudgetResult(
        kept_message_indices=kept_indices,
        estimated_input_tokens=estimated,
        available_input_tokens=available,
        dropped_message_count=len(messages) - len(kept_indices),
        context_window_tokens=context_window_tokens,
        reserved_output_tokens=reserved_output_tokens,
        system_overhead_tokens=system_overhead_tokens,
    )
