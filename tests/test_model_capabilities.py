import pytest
from pydantic import ValidationError

from static_core.model_capabilities import (
    ModelCapabilityProfile,
    TaskKind,
    recommend_models,
)


def profile(name: str, **kwargs) -> ModelCapabilityProfile:
    return ModelCapabilityProfile(provider="ollama", model_name=name, **kwargs)


def test_recommendations_are_deterministic_and_prefer_larger_context() -> None:
    profiles = [
        profile("small", context_window_tokens=4096),
        profile("large", context_window_tokens=32768),
        profile("unknown"),
    ]

    first = recommend_models(TaskKind.CODING, profiles)
    second = recommend_models(TaskKind.CODING, profiles)

    assert [item.model_name for item in first] == ["large", "small", "unknown"]
    assert first == second
    assert "32,768" in first[0].reason


def test_vision_recommendations_require_verified_vision_capability() -> None:
    profiles = [
        profile("text-only"),
        profile("vision-model", supports_vision=True),
    ]

    result = recommend_models(TaskKind.VISION, profiles)

    assert [item.model_name for item in result] == ["vision-model"]


def test_structured_output_requires_verified_capability() -> None:
    profiles = [
        profile("unknown-capabilities"),
        profile("json-model", supports_structured_output=True),
    ]

    result = recommend_models(TaskKind.STRUCTURED_OUTPUT, profiles)

    assert [item.model_name for item in result] == ["json-model"]


def test_local_only_is_default_and_can_be_explicitly_disabled() -> None:
    profiles = [
        profile("local-model"),
        profile("remote-model", local=False),
    ]

    assert [item.model_name for item in recommend_models(TaskKind.CHAT, profiles)] == [
        "local-model"
    ]
    assert {
        item.model_name
        for item in recommend_models(TaskKind.CHAT, profiles, local_only=False)
    } == {"local-model", "remote-model"}


def test_vram_budget_excludes_unknown_and_over_budget_models() -> None:
    profiles = [
        profile("fits", estimated_vram_gb=8),
        profile("too-large", estimated_vram_gb=20),
        profile("unknown-vram"),
    ]

    result = recommend_models(TaskKind.CHAT, profiles, max_vram_gb=16)

    assert [item.model_name for item in result] == ["fits"]


def test_vram_budget_must_be_non_negative() -> None:
    with pytest.raises(ValueError, match="non-negative"):
        recommend_models(TaskKind.CHAT, [], max_vram_gb=-1)


def test_blank_identifiers_and_invalid_profile_values_are_rejected() -> None:
    with pytest.raises(ValidationError):
        profile(" ")
    with pytest.raises(ValidationError):
        profile("bad-context", context_window_tokens=0)


def test_recommendation_does_not_change_any_model_selection() -> None:
    profiles = [profile("candidate", context_window_tokens=8192)]

    result = recommend_models(TaskKind.CHAT, profiles)

    assert result[0].model_name == "candidate"
    assert result[0].task is TaskKind.CHAT
