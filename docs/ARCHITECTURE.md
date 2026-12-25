# Architecture

## Phase 1 components
- API: FastAPI routes for health, status, chat, and policy evaluation.
- Configuration: environment-backed settings with loopback-only bind validation.
- Coordinator: separates request routing from policy and provider implementations.
- Provider protocol: a small interface so Ollama can be replaced without changing the coordinator.
- Ollama adapter: sends ordinary chat messages to the local Ollama HTTP API. No tool/function execution is enabled.
- Policy engine: evaluates capability, operation, exact resource scope, expiry, timestamps, risk, and confirmation.
- Models: immutable Pydantic contracts shared across boundaries.

## Trust boundaries
The model provider is untrusted. Its output is plain text and is not interpreted as executable instructions. The coordinator has no general-purpose shell, Python execution, or filesystem adapter. The policy engine returns a decision only; no code path in this phase turns an approval into an OS action.

## Future extension points
1. Model manager and health checks for local inference services.
2. Opt-in memory with explicit retention controls.
3. Research and file-search agents behind narrow service interfaces.
4. Voice input/output adapters.
5. Desktop capability adapters with OS-level isolation and per-action approvals.
