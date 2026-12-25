"""Small deterministic request classifier; it does not execute or authorize actions."""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

Intent = Literal["question", "summarization", "coding", "planning", "conversation", "unknown"]


class RequestUnderstanding(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    intent: Intent
    confidence: float = Field(ge=0.0, le=1.0)
    rationale: str


def understand_request(text: str) -> RequestUnderstanding:
    """Return a conservative heuristic label for routing and UI hints."""
    normalized = text.strip().lower()
    if not normalized:
        return RequestUnderstanding(intent="unknown", confidence=0.0, rationale="Empty input.")
    rules: tuple[tuple[Intent, tuple[str, ...], str], ...] = (
        (
            "summarization",
            ("summarize", "summary", "tldr", "in short"),
            "Summary wording detected.",
        ),
        (
            "coding",
            ("python", "code", "debug", "traceback", "function", "program"),
            "Coding terminology detected.",
        ),
        (
            "planning",
            ("plan", "schedule", "roadmap", "steps", "organize"),
            "Planning wording detected.",
        ),
        (
            "question",
            ("what", "why", "how", "when", "where", "who", "explain"),
            "Question wording detected.",
        ),
    )
    for intent, terms, rationale in rules:
        if any(term in normalized for term in terms):
            return RequestUnderstanding(intent=intent, confidence=0.65, rationale=rationale)
    if normalized.endswith("?"):
        return RequestUnderstanding(
            intent="question", confidence=0.55, rationale="Question mark detected."
        )
    return RequestUnderstanding(
        intent="conversation",
        confidence=0.45,
        rationale="No specific intent pattern matched.",
    )
