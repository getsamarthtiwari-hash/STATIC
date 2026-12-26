# Phase 9.3 — Advisory model recommendations

**Target release:** STATIC 1.1  
**Dependency:** Phase 9.1 model capability contracts and Phase 9.2 Ollama metadata inspection  
**Status:** Implemented in this branch; CI pending.

## Scope delivered

- Adds read-only `GET /v1/models/recommendations`.
- Supports task filters: chat, coding, research, vision, and structured output.
- Defaults to local-only recommendations.
- Orders eligible models deterministically using known context size and stable identifiers.
- Uses provider-reported vision declarations only as advisory filtering signals.
- Supports an optional VRAM budget; profiles with unknown VRAM estimates are excluded when a budget is supplied.
- Adds a batched model-profile discovery method so the installed model list is fetched once per recommendation request.
- Returns the current selected model and an explicit `selection_changed: false` field.

## Safety and correctness

- Recommendations never select or switch a model.
- No inference, model downloads, cloud fallback, or tool execution is triggered.
- Unknown capabilities are not assumed.
- Provider metadata is labeled advisory, not proof of actual model behavior.
- Unknown VRAM is never inferred from disk size or parameter count.

## Automated tests

Covers stable recommendation order, no selection mutation, vision capability filtering, conservative VRAM-budget behavior, and invalid task rejection.

## Remaining validation

CI must pass on Linux and Windows. Live Ollama metadata and target-device VRAM behavior remain separate hardware validation items.
