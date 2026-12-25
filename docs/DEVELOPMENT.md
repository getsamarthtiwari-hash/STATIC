# Development guide

## Branching
- Keep main stable.
- Implement each phase on a named development branch.
- Add or update tests with each behavior change.
- Open a pull request with scope, security implications, and verification results.
- Merge only after review and passing CI.

## Local workflow (PowerShell)
    py -3.11 -m venv .venv
    .\.venv\Scripts\Activate.ps1
    pip install -e ".[dev]"
    pytest
    ruff check .
    ruff format --check .

## API boundaries
- GET /health: process health only; it does not imply Ollama is reachable.
- GET /v1/status: non-secret runtime configuration.
- POST /v1/chat: forwards user-supplied messages to configured local Ollama.
- POST /v1/policy/evaluate: evaluates a proposed action; it never executes it.

Do not log message bodies, credentials, or file contents. The chat endpoint has no authentication or session management yet. Keep it bound to loopback.
