"""Small deterministic request interpreter; it does not execute or authorize actions."""

import re
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

Intent = Literal["question", "summarization", "coding", "planning", "conversation", "unknown"]


class ExtractedEntity(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    kind: Literal["file_path", "quoted_target", "application"]
    value: str
    source: Literal["explicit_user_text"] = "explicit_user_text"


class RequestUnderstanding(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    intent: Intent
    confidence: float = Field(ge=0.0, le=1.0)
    rationale: str
    entities: tuple[ExtractedEntity, ...] = ()
    constraints: tuple[str, ...] = ()
    missing_information: tuple[str, ...] = ()
    ambiguities: tuple[str, ...] = ()
    needs_clarification: bool = False
    clarifying_question: str | None = None


def _matches(patterns: tuple[str, ...], text: str) -> bool:
    return any(re.search(pattern, text) is not None for pattern in patterns)


def _extract_entities(text: str) -> tuple[ExtractedEntity, ...]:
    entities: list[ExtractedEntity] = []
    seen: set[tuple[str, str]] = set()

    def add(kind: Literal["file_path", "quoted_target", "application"], value: str) -> None:
        cleaned = value.strip().strip(".,;:!?")
        key = (kind, cleaned.casefold())
        if cleaned and key not in seen:
            seen.add(key)
            entities.append(ExtractedEntity(kind=kind, value=cleaned))

    path_pattern = (
        r"(?<![\w])(?:[A-Za-z]:\\(?:[^\\/:*?\"<>|\r\n]+\\)*"
        r"[^\\/:*?\"<>|\r\n]+|(?:[\w .-]+/)+[\w .-]+\.[A-Za-z0-9]{1,8})"
    )
    for match in re.finditer(path_pattern, text):
        add("file_path", match.group(0))

    for match in re.finditer(r"""["']([^"'\r\n]{1,100})["']""", text):
        add("quoted_target", match.group(1))

    app_pattern = (
        r"\\b(?:in|with|using|open|launch|start)\\s+"
        r"(Snipping Tool|File Explorer|Task Manager|Control Panel|Calculator|Paint|"
        r"Chrome|Edge|Firefox|Notepad|Visual Studio Code|VS Code|Word|Excel|PowerPoint)\\b"
    )

    for match in re.finditer(app_pattern, text, flags=re.IGNORECASE):
        add("application", match.group(1))

    return tuple(entities)


def _extract_constraints(text: str) -> tuple[str, ...]:
    patterns = (
        (
            r"\b(?:under|at most|no more than|maximum of)\s+\d+\s+"
            r"(?:words|items|steps|minutes|hours|days)\b"
        ),
        r"\b(?:in|as)\s+(?:JSON|CSV|Markdown|PDF|DOCX|TXT)\b",
        (
            r"\b(?:by|before|after)\s+(?:today|tomorrow|Monday|Tuesday|Wednesday|"
            r"Thursday|Friday|Saturday|Sunday)\b"
        ),
        r"\b(?:for|within)\s+\d+\s+(?:minutes|hours|days|weeks)\b",
    )
    found: list[str] = []
    for pattern in patterns:
        for match in re.finditer(pattern, text, flags=re.IGNORECASE):
            value = match.group(0)
            if value.casefold() not in {item.casefold() for item in found}:
                found.append(value)
    return tuple(found)


def _ambiguity(text: str) -> tuple[tuple[str, ...], tuple[str, ...], str | None]:
    normalized = re.sub(r"\s+", " ", text.strip().casefold())
    ambiguities: list[str] = []
    missing: list[str] = []
    question: str | None = None

    unresolved_reference = re.search(
        r"\b(?:that|this)\s+(?:file|document|folder|app|window)\b|"
        r"\b(?:open|edit|move|delete|find|send)\s+(?:it|that|there)\b",
        normalized,
    )
    if unresolved_reference:
        ambiguities.append("The request contains a reference whose target is not identified.")
        missing.append("the specific target")
        question = "Which specific file, document, folder, or item do you mean?"

    if re.search(r"\bshorter\b", normalized) and re.search(
        r"\b(?:unchanged|exactly the same|do not change any words)\b", normalized
    ):
        ambiguities.append("The requested shortening conflicts with keeping the wording unchanged.")
        missing.append("which requirement should take priority")
        question = (
            "Could you clarify the target and whether to shorten the text or keep it unchanged?"
            if unresolved_reference
            else "Should I shorten the text, or keep its wording unchanged?"
        )

    return tuple(ambiguities), tuple(missing), question


def understand_request(text: str) -> RequestUnderstanding:
    """Return an advisory interpretation without side effects or permission authority."""
    normalized = re.sub(r"\s+", " ", text.strip().casefold())
    if not normalized:
        return RequestUnderstanding(intent="unknown", confidence=0.0, rationale="Empty input.")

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
                r"^(?:what|why|how|when|where|who|which|can|could|would|should|is|are|does|do)\b",
                r"\b(?:explain|define|describe)\b",
                r"\?$",
            ),
            "A question or explanation request was detected.",
        ),
    )

    intent: Intent = "conversation"
    confidence = 0.4
    rationale = "No supported intent pattern matched; defaulting to general conversation."
    for candidate, patterns, explanation in rules:
        if _matches(patterns, normalized):
            intent = candidate
            confidence = 0.75
            rationale = explanation
            break

    entities = _extract_entities(text)
    constraints = _extract_constraints(text)
    ambiguities, missing, clarifying_question = _ambiguity(text)
    return RequestUnderstanding(
        intent=intent,
        confidence=confidence,
        rationale=rationale,
        entities=entities,
        constraints=constraints,
        missing_information=missing,
        ambiguities=ambiguities,
        needs_clarification=bool(ambiguities),
        clarifying_question=clarifying_question,
    )
