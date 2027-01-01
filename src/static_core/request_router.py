"""Small deterministic request classifier; it does not execute or authorize actions."""

import re
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

Intent = Literal["question", "summarization", "coding", "planning", "conversation", "unknown"]


class RequestUnderstanding(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    intent: Intent
    confidence: float = Field(ge=0.0, le=1.0)
    rationale: str


def _matches(patterns: tuple[str, ...], text: str) -> bool:
    return any(re.search(pattern, text) is not None for pattern in patterns)


def understand_request(text: str) -> RequestUnderstanding:
    """Return a conservative, deterministic label for routing and UI hints.

    Classification is advisory only. It does not establish capability support,
    evaluate risk, grant permissions, or authorize execution.
    """
    normalized = re.sub(r"\s+", " ", text.strip().casefold())
    if not normalized:
        return RequestUnderstanding(intent="unknown", confidence=0.0, rationale="Empty input.")

    # Use word/phrase boundaries so incidental substrings (for example,
    # "codec" containing "code") do not trigger an unrelated intent.
    rules: tuple[tuple[Intent, tuple[str, ...], str], ...] = (
        (
            "summarization",
            (
                r"\bsummar(?:ize|ise|y)\b",
                r"\btldr\b",
                r"\btl;dr\b",
                r"\bin short\b",
                r"\bkey points\b",
                r"\bbrief overview\b",
            ),
            "A summary request phrase was detected.",
        ),
        (
            "coding",
            (
                r"\b(?:python|javascript|typescript|code|debug|debugging)\b",
                r"\btraceback\b",
                r"\b(?:function|program|script|compiler|syntax error)\b",
                r"\b(?:review|explain|write|fix) (?:this |the )?(?:code|function|script)\b",
            ),
            "A coding-related term or request phrase was detected.",
        ),
        (
            "planning",
            (
                r"\b(?:plan|planning|schedule|roadmap|organize|organise)\b",
                r"\b(?:break|split) .{1,80} into steps\b",
                r"\b(?:next steps|step-by-step plan)\b",
            ),
            "A planning-related term or request phrase was detected.",
        ),
        (
            "question",
            (
                r"^(?:what|why|how|when|where|who|which|whose|can|could|would|should|is|are|does|do)\b",
                r"\b(?:explain|define|describe)\b",
                r"\?$",
            ),
            "A question or explanation request was detected.",
        ),
    )
    for intent, patterns, rationale in rules:
        if _matches(patterns, normalized):
            return RequestUnderstanding(intent=intent, confidence=0.75, rationale=rationale)

    return RequestUnderstanding(
        intent="conversation",
        confidence=0.4,
        rationale="No supported intent pattern matched; defaulting to general conversation.",
    )
