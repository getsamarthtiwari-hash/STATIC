# Architecture

## Phase 1 components
- API: FastAPI routes for health, status, chat, and policy evaluation.
- Configuration: environment-backed settings with loopback-only bind validation.
- Coordinator: separates request routing from policy and provider implementations.
- Provider protocol: a small interface so Ollama can be replaced without changing the coordinator.
- Ollama adapter: sends ordinary chat messages to the local Ollama HTTP API. No tool/function execution is enabled.
- Policy engine: evaluates capability, operation, exact resource scope, expiry, timestamps, risk, and confirmation.
- Models: immutable Pydantic contracts shared across boundaries.

## Phase 2 components
- Model manager: lists locally installed Ollama models and selects only exact installed names.
- Prompt builder: adds STATIC's trusted system instruction; external chat contracts accept only user/assistant roles.
- Request router: deterministic intent hints for UI/routing. It is heuristic, non-authoritative, and never executes actions.
- Provider health: checks Ollama availability through its local model-list endpoint.

## Trust boundaries
The model provider is untrusted. Its output is plain text and is not interpreted as executable instructions. The coordinator has no general-purpose shell, Python execution, or filesystem adapter. The policy engine returns a decision only; no code path in these phases turns an approval into an OS action.

User-supplied messages cannot create a system role. The trusted prompt explicitly says that STATIC has no tools and cannot claim external actions. Prompt text is defense-in-depth, not a security boundary; actual safety comes from not exposing execution tools.

## Future extension points
1. Opt-in memory with explicit retention controls.
2. Research and file-search agents behind narrow service interfaces.
3. Voice input/output adapters.
4. Desktop capability adapters with OS-level isolation and per-action approvals.
