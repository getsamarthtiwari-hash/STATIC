# Phase 9.2 — Ollama capability inspection

**Target release:** STATIC 1.1  
**Dependency:** Phase 9.1 provider-neutral capability contracts  
**Status:** Implemented in this branch; automated validation pending.

## Scope delivered

- Adds a bounded Ollama `/api/show` adapter for one named model.
- Checks that a model is installed locally before requesting its description.
- Extracts only positive integer context-length metadata from `model_info`.
- Reads the provider's declared `vision` capability.
- Keeps structured-output support false because the current metadata contract does not establish that capability reliably.
- Leaves VRAM estimation unknown; disk size and parameter count are not treated as VRAM estimates.
- Exposes a read-only `GET /v1/models/capabilities?name=...` endpoint.
- Labels the result as provider-reported and advisory; the endpoint never selects a model or runs inference.

## Safety and correctness

- No model downloads or external provider fallback.
- No automatic model switching.
- Uninstalled model names are rejected before calling `/api/show`.
- Invalid/missing capability metadata is treated conservatively as unknown/unsupported.
- API errors are mapped to bounded 422/503 responses.
- The active model selection is not modified.

## Automated tests

Covers Ollama `/api/show` request/response validation, model allowlisting, conservative context parsing, unsupported/malformed metadata, and the read-only API response/error behavior.

## Remaining validation

CI must pass lint, formatting, all tests on Linux and Windows, and desktop import smoke tests. Live metadata behavior should be checked against the installed Ollama version on the target laptop; no GPU/VRAM claims are made by this slice.
