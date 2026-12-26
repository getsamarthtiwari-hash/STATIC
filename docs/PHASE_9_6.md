# Phase 9.6 — approval-based model routing

## Goal

Make STATIC's existing task-based model recommendations usable from the Windows desktop without giving the model or routing layer authority to change the active model silently.

## User flow

1. The user selects **Recommend for task** in the desktop toolbar.
2. STATIC asks for a task category: chat, coding, research, vision, or structured output.
3. STATIC calls the read-only `GET /v1/models/recommendations` endpoint.
4. STATIC explains the top eligible installed local model and the provider-reported capability/context reason.
5. The selected model changes only after the user explicitly approves the confirmation dialog. Choosing No, cancelling, an empty recommendation list, or an active emergency stop leaves the selection unchanged.

## Safety and privacy properties

- Recommendations remain advisory and deterministic.
- No model is switched during recommendation lookup.
- No prompt, conversation history, or task content is sent to the recommender.
- No cloud provider or remote model is introduced; the current endpoint defaults to local-only.
- The UI requires a fresh explicit confirmation before calling the existing exact-installed-model selection endpoint.
- The recommendation is based on provider-reported metadata, which is advisory rather than a runtime guarantee.
- Existing manual model selection remains available.
- The recommendation control is disabled when no local models are available or emergency stop is active.

## Scope

This phase integrates the recommendation system into the desktop workflow. It does not implement automatic per-message routing, background model switching, model downloads, VRAM inference, or model execution retries. Those require separate capability validation and explicit user-facing controls.

## Validation

Automated Linux and Windows CI must pass on the exact PR head. Hardware-specific model quality, Ollama metadata, and performance still require validation on the target Windows laptop.
