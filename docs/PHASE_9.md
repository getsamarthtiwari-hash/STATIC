# Phase 9 — Intelligence and model orchestration

**Target release:** STATIC 1.1  
**Current implementation slice:** 9.1 — provider-neutral model capability profiles  
**Status:** In progress; automated CI is the completion gate.

## Existing baseline

STATIC 0.9.0 already discovers and selects installed Ollama models, but model metadata is provider-specific and there is no capability-aware recommendation layer. Manual selection remains the source of truth.

## Slice 9.1 delivered in this branch

- Adds provider-neutral `ModelCapabilityProfile` and `ModelRecommendation` contracts.
- Adds task categories for chat, coding, research, vision, and structured output.
- Adds deterministic recommendation filtering and ordering.
- Requires explicit verified flags for vision and structured-output eligibility.
- Defaults to local-only recommendations.
- Supports a conservative VRAM budget: unknown estimates are excluded when a budget is supplied.
- Recommendations are advisory only and never change the selected model.

## Tests added

- Stable ordering and deterministic results.
- Verified vision and structured-output filtering.
- Local-only default and explicit remote opt-in.
- VRAM budget filtering and invalid budget rejection.
- Invalid profile metadata rejection.
- Recommendation does not imply model selection.

## Not included yet

- No automatic routing or model switching.
- No model downloads.
- No cloud fallback.
- No inference-time VRAM measurement or benchmark claims.
- No UI integration yet.
- No changes to permissions, desktop actions, or model provider execution.

## Next slices

1. 9.2 — map Ollama metadata to conservative capability profiles; unknown fields remain unknown.
2. 9.3 — expose recommendations and reasons in the API without changing active selection.
3. 9.4 — add a UI recommendation preview and explicit user confirmation.
4. 9.5 — add context budgeting and safe summarization with regression tests.
5. 9.6 — optional automatic routing, disabled by default, respecting pinned models and local-only policy.

Each slice requires tests and green Linux/Windows CI before being marked complete. GPU resource estimates must be validated on target hardware before being used to make strong performance claims.
