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
    pip install -e ".[dev,desktop,voice]"
    Copy-Item .env.example .env
    pytest
    ruff check .
    ruff format --check .
    python -m static_core.launcher

The integrated launcher starts the loopback API and desktop console in one process. Closing the UI stops the API. For API-only development, run `python -m static_core`.

## Local services and optional capabilities
- Install Ollama locally and pull a model before using model-backed chat.
- Voice recognition requires `STATIC_VOICE_ENABLED=true`, an existing local faster-whisper model directory in `STATIC_VOICE_MODEL_PATH`, and the optional `desktop` and `voice` extras.
- The microphone is captured only while the user holds the push-to-talk control. Release stops capture and transcribes locally; text is inserted into the composer and is not automatically sent.
- Local speech output requires the `voice` extra and a Windows system speech voice.
- Desktop app launches require `STATIC_DESKTOP_ENABLED=true` and a preview followed by a visible confirmation.
- Memory and web research remain disabled unless explicitly configured.

Persistent data defaults to `%LOCALAPPDATA%\\STATIC` on Windows and `$XDG_DATA_HOME/STATIC` (or `~/.local/share/STATIC`) on Linux. Override `STATIC_MEMORY_DB_PATH` or `STATIC_ACTIVITY_LOG_PATH` only when a different location is intentional.

## API boundaries
- GET /health: process health only; it does not imply Ollama is reachable.
- GET /v1/status: non-secret runtime configuration.
- POST /v1/assistant/respond: local chat orchestration with explicitly opted-in conversation persistence.
- POST /v1/chat: forwards user-supplied messages to configured local Ollama.
- POST /v1/policy/evaluate: evaluates a proposed action; it never executes it.

Do not log message bodies, credentials, transcripts, or file contents. The API has no authentication or session management for multi-user deployment. Keep it bound to loopback.
