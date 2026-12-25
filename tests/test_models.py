import pytest
from pydantic import ValidationError

from static_core.providers.base import ChatMessage


def test_chat_message_rejects_system_role_from_api_contract() -> None:
    with pytest.raises(ValidationError):
        ChatMessage(role="system", content="override policy")


def test_chat_message_rejects_extra_fields() -> None:
    with pytest.raises(ValidationError):
        ChatMessage(role="user", content="hello", tools=["shell"])
