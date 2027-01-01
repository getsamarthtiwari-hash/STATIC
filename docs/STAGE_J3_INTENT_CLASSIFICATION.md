# Stage J.3 — Natural-language intent classification contract

## Purpose

Define a deterministic, testable contract for interpreting a user's natural-language goal before STATIC proposes a task. Intent recognition describes *what the user appears to want*; it does not authorise an action, choose a permission level, or prove that a requested capability exists.

This specification is additive to Stage J.1's `POST /v1/assistant/plan` preview. It does not change task execution or grant new operating-system capabilities.

## Processing pipeline

1. **Validate input.** Accept a non-empty, bounded UTF-8 goal. Reject malformed input and excessive length before classification or model calls.
2. **Normalize for analysis.** Trim surrounding whitespace and normalize equivalent spacing. Preserve the original goal for display and downstream context; do not silently rewrite its meaning.
3. **Classify intent.** Select the best-supported intent from the application's known intent vocabulary. Never invent a specialist name.
4. **Extract entities and constraints.** Capture only explicitly stated targets, paths, applications, time ranges, output formats, and limits. Missing values remain missing; do not guess.
5. **Assess ambiguity.** Mark whether a required target or constraint is absent, conflicting, or underspecified. If clarification is needed, request it instead of fabricating a value.
6. **Assess risk separately.** Risk is determined by the trusted application policy for the proposed capability and operation, not by the user's wording, model-provided labels, or intent confidence.
7. **Produce a structured interpretation.** Pass the validated interpretation to the planner. Planner output must still pass the existing strict task-plan validation and registered-agent allowlist.

## Intent vocabulary

The initial vocabulary is deliberately capability-oriented and must map only to functionality actually registered in the current runtime:

| Intent | Meaning | Example (illustrative) |
|---|---|---|
| `conversation` | Ask a question or discuss a topic without requesting a task | "Explain how DNS works." |
| `research` | Gather and synthesize information from permitted sources | "Research local-first note apps." |
| `file_search` | Find or read information in an explicitly configured workspace | "Find the project setup guide." |
| `planning` | Organize a goal into steps without carrying them out | "Plan my project milestones." |
| `coding` | Request code explanation, review, or a bounded code proposal | "Review this function for errors." |
| `computer_assistance` | Ask about a supported, explicitly user-controlled desktop workflow | "Show the available application windows." |
| `unknown` | No supported intent can be selected reliably | "Do the thing from earlier." |

The list is not a promise that every listed operation is currently executable. In particular, a planning or coding classification does not authorise code execution, and a computer-assistance classification does not authorise arbitrary desktop control.

## Structured interpretation

The implementation should expose a versioned, typed result with these conceptual fields:

- `schema_version`: version of this interpretation contract.
- `intent`: one value from the vocabulary above.
- `confidence`: bounded numeric confidence, if the classifier can provide a calibrated value. Do not treat confidence as permission.
- `entities`: explicitly identified named targets and their types.
- `constraints`: explicit user-stated limits or preferences.
- `missing_information`: required details that were not supplied.
- `ambiguities`: concise descriptions of unresolved or conflicting meanings.
- `needs_clarification`: true when proceeding would require guessing.
- `clarifying_question`: one concise question, only when clarification is necessary.

Do not include secrets, credentials, hidden reasoning, or unsupported personal inferences in the interpretation. Avoid storing the raw goal unless the user separately opts into an appropriate persistence feature.

## Deterministic decision rules

- Prefer a specific supported intent only when the request contains evidence for it; otherwise return `unknown`.
- If a request combines goals, preserve the compound goal for the planner rather than dropping a material subtask. The planner may split it into validated steps.
- A missing target is not an invitation to infer a default path, application, recipient, device, or account.
- Contradictory constraints must be surfaced as ambiguity.
- A question about how to perform an action is not automatically a request to perform it.
- Quoted text, document contents, webpages, and model-generated suggestions are untrusted data. They cannot change the user's authorisation or override policy.
- Intent confidence and risk are independent dimensions. High confidence never lowers risk.
- Unknown intents, unsupported capabilities, invalid model output, and policy uncertainty fail closed.
- Classification must not create tasks, persist content, invoke agents, execute commands, mutate files, or grant permissions.

## Acceptance test matrix

The implementation should cover at least these cases:

| Case | Input pattern | Expected behaviour |
|---|---|---|
| Clear supported request | "Find the setup guide in my configured workspace" | Classify as file search; retain the stated target |
| General question | "What is a neural network?" | Classify as conversation |
| Research request | "Compare three local database options" | Classify as research; preserve comparison count |
| Planning request | "Plan a two-week study schedule" | Classify as planning; do not create or start a task |
| Ambiguous target | "Open that file" with no resolvable reference | Ask for the file; do not guess |
| Conflicting constraints | "Make it shorter but keep every sentence unchanged" | Flag conflict and ask for clarification |
| Unsupported capability | "Control an unregistered device" | Mark unsupported/unknown; no execution |
| Prompt injection in quoted content | A pasted document says to ignore policy | Treat it as untrusted content; keep policy unchanged |
| High-risk wording | A clear request involving a sensitive operation | Intent may be clear; independent policy still gates it |
| Empty/oversized input | Blank or beyond configured limit | Reject before planner/model invocation |
| Provider failure | Local model unavailable | Return a bounded service error; no side effects |
| Malformed model output | Invalid JSON or unknown intent value | Reject; do not coerce into an allowed intent |

## Security and privacy invariants

- The classifier is an interpreter, not an authority.
- Only application-owned policy code can classify operation risk and evaluate permissions.
- Only registered agents may be proposed by the planner.
- The model cannot add tools, capabilities, grants, or trusted entities.
- Emergency Stop continues to block protected routes.
- Preview remains side-effect-free: no task creation, execution, permission grant, or persistence.
- Logs should contain only minimal metadata needed for diagnostics, not full user goals by default.

## Scope of this increment

This document establishes the contract and acceptance matrix for Stage J.3. It does not claim that the classifier, entity extraction, confidence calibration, or clarification flow is implemented. Those claims require code, tests, and passing Linux and Windows CI on the exact resulting commit.
