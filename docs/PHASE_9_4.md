# Phase 9.4 — conservative context budgeting

**Target release:** STATIC 1.1  
**Dependencies:** Phases 9.1–9.3  
**Status:** Implemented in this branch; CI pending.

## Scope delivered

- Adds a pure context-budgeting service that selects the newest contiguous conversation suffix that fits a reported context window.
- Uses UTF-8 byte length plus fixed per-message overhead as a conservative estimate; it is explicitly not tokenizer-exact.
- Reserves separate output and system-prompt overhead allowances.
- Never truncates, rewrites, or summarizes message content.
- Requires the latest user message to fit; otherwise returns a clear error rather than silently dropping the current request.
- Adds a read-only `POST /v1/models/context-budget` preview endpoint.
- Uses the selected model by default, or a specifically named installed model.
- Returns kept message indices and budget accounting only. It does not return message content, send messages to Ollama, or alter model selection.

## Safety and correctness

- Unknown context length is a 409 response; STATIC does not guess.
- Oversized latest user messages are rejected.
- The endpoint is preview-only and does not invoke inference.
- The estimator and its limitations are visible in the response.
- No automatic summarization is performed in this slice. Any future summarizer must be local/approved, preserve the latest user request, and be independently validated.

## Automated tests

Covers suffix selection, all-messages-fit behavior, latest-user preservation, empty and invalid inputs, reservation exhaustion, Unicode byte estimation, and API preview/error behavior.

## Remaining validation

CI must pass on Linux and Windows. The context-window metadata and estimation conservatism should be validated against the actual installed Ollama/model combination before relying on it for live chat truncation decisions.
