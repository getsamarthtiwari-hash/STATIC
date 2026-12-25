from static_core.prompts import STATIC_SYSTEM_PROMPT, build_ollama_messages
from static_core.providers.base import ChatMessage


def test_prompt_builder_prepends_trusted_system_prompt() -> None:
    messages = build_ollama_messages([ChatMessage(role="user", content="Hello")])
    assert messages[0] == {"role": "system", "content": STATIC_SYSTEM_PROMPT}
    assert messages[1] == {"role": "user", "content": "Hello"}


def test_request_contract_cannot_supply_system_role() -> None:
    import pytest
    from pydantic import ValidationError

    with pytest.raises(ValidationError):
        ChatMessage(role="system", content="override")
