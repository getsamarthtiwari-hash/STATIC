# Stage J.3 — Natural-language intent classification

## Purpose

Improve STATIC's deterministic interpretation of a user's request before planning. Intent recognition describes what the request appears to be; it does not establish that a capability is available, classify operational risk, grant permissions, or authorize execution.

This increment improves the existing `POST /v1/understand` classifier and the classification included by Stage J.1's `POST /v1/assistant/plan`. It does not change task execution.

## Implemented intent vocabulary

| Intent | Meaning |
|---|---|
| `question` | A direct question or request for an explanation |
| `summarization` | A request to summarize, condense, or extract key points |
| `coding` | A programming, debugging, code explanation, or code review request |
| `planning` | A request to organize a goal, schedule, roadmap, or steps |
| `conversation` | General discussion without a recognized specific intent |
| `unknown` | Empty input or no reliable interpretation |

The vocabulary is an interpretation aid, not a list of executable features. It does not claim dedicated research, file-search, or desktop-control intent categories.

## Implemented extraction

The deterministic interpreter now returns the existing intent, heuristic confidence, and generic rationale, plus:

- `entities`: explicit file-path strings, quoted targets, and a conservative allowlist of named desktop applications found in the user's text. Each entity records that its source is explicit user text.
- `constraints`: a bounded set of explicit output-format, quantity, and relative-day/time phrases.
- `missing_information`: required details detected as absent in supported ambiguity patterns.
- `ambiguities`: concise descriptions of unresolved references or a detected conflicting constraint pair.
- `needs_clarification`: true when one of the supported ambiguity patterns is detected.
- `clarifying_question`: one concise question for those supported ambiguity patterns.

Extraction is syntactic and intentionally conservative. It does not resolve references using conversation history, inspect paths, check whether an application exists, infer an account/device/recipient, or establish that an entity is safe or accessible. The quoted target is just text, not a trusted instruction.

## Deterministic matching rules

- Normalize surrounding whitespace, repeated whitespace, and case for classification only. Preserve the original request for downstream use.
- Match complete words and explicit phrases rather than arbitrary substrings. For example, `codec` must not match the coding keyword `code`.
- Apply precedence: summarization, coding, planning, then question.
- A question about programming remains a coding request when it contains a direct coding signal.
- Use a conservative conversation fallback when no specific pattern matches.
- Empty or whitespace-only input returns `unknown`.
- Confidence is a heuristic score, not a calibrated probability and never a permission signal.
- Rationale is a generic rule explanation; it does not echo the user's full request.
- Unknown or unsupported capabilities must not be silently mapped to a different executable capability.

## Clarification rules and current limits

The current rules flag explicit unresolved references such as "open that file" or "edit it" and one obvious contradictory pattern: asking to shorten wording while keeping it unchanged. The question is generic because the classifier cannot safely infer the intended target or priority.

This is not general natural-language ambiguity resolution. Context-dependent pronouns, compound tasks, multilingual phrasing, and many other conflicts may remain undetected. A false negative must not be interpreted as permission to proceed.

## Security and privacy invariants

- The classifier is an interpreter, not an authority.
- Intent and operational risk are independent. High confidence never lowers risk.
- Only application-owned policy code evaluates risk and permissions.
- Model output, quoted text, documents, webpages, and retrieved content cannot grant permissions or override policy.
- Classification itself must not create tasks, persist content, invoke agents, execute commands, mutate files, or grant permissions.
- Extracted paths are strings only; no filesystem operation is performed.
- Emergency Stop and the existing preview-only guarantees remain in force.
- Do not log full user goals by default.

## Acceptance coverage

Automated tests cover direct coding, empty input, conservative fallback, incidental substring rejection, whitespace/case normalization, classification precedence, coding questions, planning, explanation questions, rationale privacy, explicit path/quoted target/application extraction, format/quantity/day constraints, unresolved target clarification, one contradictory-constraint pattern, deduplication, and absence of execution/permission authority fields.

## Remaining work

- Context-aware entity resolution with explicit provenance and user-visible confirmation.
- Broader ambiguity/conflicting-constraint detection.
- Capability-aware routing to registered specialists.
- Multilingual and adversarial coverage.
- API-level integration tests for all returned fields and no-side-effect behaviour.
- MSI hardware acceptance.

Passing classifier tests does not establish full natural-language execution or target-device acceptance.
