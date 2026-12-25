# Phase 2 — Local AI Intelligence

## Scope
- Discover locally installed Ollama models and expose safe model metadata.
- Select only a model returned by the local Ollama instance.
- Check local provider availability and return sanitized errors.
- Add trusted system prompt construction; API callers may send only user/assistant messages.
- Add conservative request-intent hints. Classification is heuristic, non-authoritative, and never triggers actions.
- Keep model output text-only. No tool calling, shell, filesystem, or desktop control is available.

## Runtime behavior
The selected model is held in process memory and resets to STATIC_OLLAMA_MODEL on restart. Model discovery and chat use the configured loopback Ollama endpoint. No model downloads are initiated by STATIC; users install models separately through Ollama.

## Endpoints
- GET /v1/models — installed local model metadata and selected model.
- POST /v1/models/select — select an already-installed model by exact name.
- GET /v1/provider/health — Ollama availability and model-list count.
- POST /v1/understand — deterministic intent hint for a text request.
- POST /v1/chat — uses selected model with STATIC's trusted system prompt.

## Limitations
Intent detection is deliberately simple and must not be treated as a security boundary. Model selection is process-local, not persisted. The adapter is tested with mocked HTTP responses in CI; live Ollama and target Windows/GPU performance validation are deferred to the final integration stage.
