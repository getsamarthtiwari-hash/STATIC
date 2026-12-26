"""Provider-neutral model capability profiles and deterministic recommendations.

Profiles describe capabilities STATIC has verified for a model. Unknown capabilities
must remain false/unknown; they are never inferred from a model name.
"""

from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field, field_validator


class TaskKind(StrEnum):
    CHAT = "chat"
    CODING = "coding"
    RESEARCH = "research"
    VISION = "vision"
    STRUCTURED_OUTPUT = "structured_output"


class ModelCapabilityProfile(BaseModel):
    """Verified, provider-neutral capabilities for one installed model."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    provider: str = Field(min_length=1, max_length=80)
    model_name: str = Field(min_length=1, max_length=200)
    local: bool = True
    context_window_tokens: int | None = Field(default=None, ge=1, le=2_000_000)
    supports_vision: bool = False
    supports_structured_output: bool = False
    estimated_vram_gb: float | None = Field(default=None, ge=0, le=256)

    @field_validator("provider", "model_name")
    @classmethod
    def reject_blank_identifiers(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("provider and model_name must not be blank")
        return value


class ModelRecommendation(BaseModel):
    """A recommendation only; it never changes the active model."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    provider: str
    model_name: str
    task: TaskKind
    reason: str


def recommend_models(
    task: TaskKind,
    profiles: list[ModelCapabilityProfile],
    *,
    local_only: bool = True,
    max_vram_gb: float | None = None,
) -> list[ModelRecommendation]:
    """Return eligible models in a stable, capability-first order.

    The caller must separately ask the user before changing the selected model.
    When a VRAM budget is supplied, profiles with unknown VRAM estimates are
    excluded rather than assumed to fit.
    """
    if max_vram_gb is not None and max_vram_gb < 0:
        raise ValueError("max_vram_gb must be non-negative")

    eligible: list[ModelCapabilityProfile] = []
    for profile in profiles:
        if local_only and not profile.local:
            continue
        if task is TaskKind.VISION and not profile.supports_vision:
            continue
        if task is TaskKind.STRUCTURED_OUTPUT and not profile.supports_structured_output:
            continue
        if max_vram_gb is not None:
            if profile.estimated_vram_gb is None or profile.estimated_vram_gb > max_vram_gb:
                continue
        eligible.append(profile)

    # Prefer larger known context windows, then lower known VRAM use, then
    # stable provider/model identifiers. Unknown context ranks below known.
    eligible.sort(
        key=lambda item: (
            -(item.context_window_tokens or 0),
            item.estimated_vram_gb if item.estimated_vram_gb is not None else float("inf"),
            item.provider.casefold(),
            item.model_name.casefold(),
        )
    )

    recommendations = []
    for profile in eligible:
        if task is TaskKind.VISION:
            reason = "Verified vision capability."
        elif task is TaskKind.STRUCTURED_OUTPUT:
            reason = "Verified structured-output capability."
        elif profile.context_window_tokens is not None:
            reason = (
                f"Eligible for {task.value}; context window: "
                f"{profile.context_window_tokens:,} tokens."
            )
        else:
            reason = f"Eligible for {task.value}; context capacity is not reported."
        recommendations.append(
            ModelRecommendation(
                provider=profile.provider,
                model_name=profile.model_name,
                task=task,
                reason=reason,
            )
        )
    return recommendations
