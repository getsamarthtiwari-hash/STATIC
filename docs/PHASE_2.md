# Phase 2 — Local AI Intelligence

## Delivered scope
- Discover locally installed Ollama models and expose validated metadata.
- Select only an exact model name returned by the local Ollama instance.
- Check local provider availability and return sanitized provider errors.
- Add STATIC's trusted system prompt; API callers may send only user/assistant messages.
- Validate chat history: alternating roles, user message last, bounded message count and total content.
- Add conservative request-intent hints. Classification is heuristic, non-authoritative, and never triggers actions.
- Keep model output text-only. No tool calling, shell, filesystem, or desktop control is available.

## Runtime behavior
The selected model is held in process memory and resets to STATIC_OLLAMA_MODEL on restart. Model discovery and chat use the configured loopback Ollama endpoint. No model downloads are initiated by STATIC; users install models separately through Ollama.

## Endpoints
- GET /v1/models — installed local model metadata and selected model.
- POST /v1/models/select — select an already-installed model by exact name.
- GET /v1/provider/health — Ollama availability and model-list count.
- POST /v1/understand — deterministic intent hint for a text request.
- POST /v1/chat — text chat using selected model and trusted system prompt.

## Failure handling
Provider requests use a configured finite timeout. HTTP failures, invalid JSON, malformed model metadata, and malformed chat responses are converted to safe provider errors. Chat input is bounded to 40 messages and 64,000 combined characters.

## Validation
GitHub Actions runs lint, formatting, and pytest with coverage. Mocked HTTP tests validate provider behavior without requiring an installed model. Live Ollama and target Windows/GPU performance validation are deliberately deferred until the final integration stage.

## Explicit limitations
Intent detection is a small heuristic, not an LLM-based planner and not a security boundary. Model selection is process-local, not persisted. Chat is non-streaming in this phase. STATIC does not download, update, or remove models. No model output is interpreted as an executable instruction.
