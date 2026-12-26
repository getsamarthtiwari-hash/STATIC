import pytest

from static_core.context_budget import (
    ContextBudgetError,
    budget_messages,
    estimate_message_tokens,
)
from static_core.providers.base import ChatMessage


def test_budget_keeps_newest_contiguous_suffix_without_rewriting_messages() -> None:
    messages = [
        ChatMessage(role="user", content="old question " * 20),
        ChatMessage(role="assistant", content="old answer " * 20),
        ChatMessage(role="user", content="latest question"),
    ]

    result = budget_messages(
        messages,
        context_window_tokens=100,
        reserved_output_tokens=10,
        system_overhead_tokens=10,
    )

    assert result.kept_message_indices == [2]
    assert result.dropped_message_count == 2
    assert result.estimated_input_tokens == estimate_message_tokens(messages[2])


def test_budget_keeps_all_messages_when_they_fit() -> None:
    messages = [
        ChatMessage(role="user", content="Hello"),
        ChatMessage(role="assistant", content="Hi"),
        ChatMessage(role="user", content="Continue"),
    ]

    result = budget_messages(
        messages,
        context_window_tokens=100,
        reserved_output_tokens=10,
        system_overhead_tokens=10,
    )

    assert result.kept_message_indices == [0, 1, 2]
    assert result.dropped_message_count == 0


def test_budget_never_truncates_latest_user_message() -> None:
    messages = [ChatMessage(role="user", content="x" * 100)]

    with pytest.raises(ContextBudgetError, match="latest user message"):
        budget_messages(
            messages,
            context_window_tokens=50,
            reserved_output_tokens=10,
            system_overhead_tokens=10,
        )


def test_budget_rejects_conversation_without_latest_user_message() -> None:
    messages = [ChatMessage(role="assistant", content="answer")]

    with pytest.raises(ContextBudgetError, match="end with a user"):
        budget_messages(messages, context_window_tokens=100)


def test_budget_rejects_empty_messages() -> None:
    with pytest.raises(ContextBudgetError, match="At least one"):
        budget_messages([], context_window_tokens=100)


def test_budget_rejects_invalid_context_and_reservations() -> None:
    messages = [ChatMessage(role="user", content="Hello")]

    with pytest.raises(ValueError, match="context_window_tokens"):
        budget_messages(messages, context_window_tokens=0)

    with pytest.raises(ValueError, match="non-negative"):
        budget_messages(
            messages,
            context_window_tokens=100,
            reserved_output_tokens=-1,
        )


def test_budget_rejects_reservations_that_consume_the_entire_context() -> None:
    messages = [ChatMessage(role="user", content="Hello")]

    with pytest.raises(ContextBudgetError, match="consume the context"):
        budget_messages(
            messages,
            context_window_tokens=20,
            reserved_output_tokens=10,
            system_overhead_tokens=10,
        )


def test_unicode_estimation_uses_utf8_byte_length_plus_overhead() -> None:
    message = ChatMessage(role="user", content="Hi 🌍")

    assert estimate_message_tokens(message, overhead_tokens=3) == len(
        "Hi 🌍".encode("utf-8")
    ) + 3


def test_estimator_rejects_negative_message_overhead() -> None:
    message = ChatMessage(role="user", content="Hello")

    with pytest.raises(ValueError, match="non-negative"):
        estimate_message_tokens(message, overhead_tokens=-1)
