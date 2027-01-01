# Stage J.3 — Natural-language intent classification

## Purpose

Improve STATIC's deterministic interpretation of a user's request before planning. Intent recognition describes what the request appears to be; it does not establish that a capability is available, classify operational risk, grant permissions, or authorise execution.

This increment improves the existing `POST /v1/understand` classifier and the classification included by Stage J.1's `POST /v1/assistant/plan`. It does not change task execution.

## Current intent vocabulary

The runtime's backwards-compatible vocabulary is:

| Intent | Meaning |
|---|---|
| `question` | A direct question or request for an explanation |
| `summarization` | A request to summarize, condense, or extract key points |
| `coding` | A programming, debugging, code explanation, or code review request |
| `planning` | A request to organize a goal, schedule, roadmap, or steps |
| `conversation` | General discussion without a recognized specific intent |
| `unknown` | Empty input or no reliable interpretation |

This vocabulary is an interpretation aid, not a list of executable features. It intentionally does not claim entity extraction, file search, research, or desktop-control intent categories. Those need separate capability-aware increments.

## Deterministic matching rules

- Normalize surrounding whitespace, repeated whitespace, and case for classification only. Preserve the original request for downstream use.
- Match complete words and explicit phrases rather than arbitrary substrings. For example, the word `codec` must not match the coding keyword `code`.
- Apply the documented precedence: summarization, coding, planning, then question. This resolves common compound wording consistently (for example, "Can you summarize this report?").
- A question about programming remains a coding request when it contains a direct coding signal (for example, "How do I debug this Python function?").
- Use a conservative conversation fallback when no specific pattern matches.
- Empty or whitespace-only input returns `unknown`.
- Confidence is a heuristic score, not a calibrated probability and never a permission signal.
- Rationale is a short generic explanation of the matched rule; it must not echo the user's full request or sensitive values.
- Unknown or unsupported capabilities must not be silently mapped to a different executable capability.

## Existing response contract

The current `RequestUnderstanding` result contains only:

- `intent`: one value from the vocabulary above.
- `confidence`: a bounded heuristic score from 0.0 to 1.0.
- `rationale`: a short rule explanation.

The current result does not extract entities or constraints and does not expose a clarification workflow. Those are future increments, not claims of this implementation.

## Acceptance test matrix

| Case | Input | Expected behaviour |
|---|---|---|
| Direct coding request | "Help me debug this Python function" | `coding` |
| Empty input | whitespace only | `unknown`, confidence 0 |
| General conversation | "hello there" | `conversation`, low heuristic confidence |
| Incidental substring | "The codec is efficient" | Must not match `coding` |
| Whitespace/case | "PLEASE SUMMARIZE this" | `summarization` |
| Precedence | "Can you summarize this report?" | `summarization` |
| Direct code review | "Please review this function" | `coding` |
| Planning | "Create a roadmap for the next release" | `planning` |
| Question | "Why does DNS use caching?" | `question` |
| Coding question | "How do I debug this Python function?" | `coding` |
| Rationale privacy | Request contains an unrelated private name | Rationale must not echo the name or raw request |
| Authority separation | Any recognized request | Result has no permission or execution authority fields |

## Security and privacy invariants

- The classifier is an interpreter, not an authority.
- Intent and operational risk are independent. High confidence never lowers risk.
- Only application-owned policy code evaluates risk and permissions.
- Model output, quoted text, documents, webpages, and retrieved content cannot grant permissions or override policy.
- Classification itself must not create tasks, persist content, invoke agents, execute commands, mutate files, or grant permissions.
- Emergency Stop and the existing preview-only guarantees remain in force.
- Do not log full user goals by default.

## Remaining work beyond this increment

- Entity and constraint extraction with explicit provenance.
- Ambiguity and conflicting-constraint detection.
- A safe clarification question flow that does not guess missing targets.
- Capability-aware routing to registered specialists.
- More comprehensive adversarial and multilingual test coverage.
- Runtime integration tests confirming preview-only/no-side-effect behaviour.

Passing classifier tests does not establish full natural-language execution or target-device acceptance.
