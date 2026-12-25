# STATIC

A local-first, privacy-conscious JARVIS-style desktop AI assistant for Windows 11.

## Development roadmap
1. **Core foundation** — API, coordinator, provider boundary, configuration, policy, tests, and CI.
2. **Local AI intelligence** — Ollama model discovery and selection, trusted prompt construction, request understanding, and provider health.
3. **Memory and personalization** — opt-in local memory, conversation history, memory search, export, and deletion controls.
4. **Research and multi-agent system** — cited web research, File Hunter, specialist agents, and bounded orchestration.
5. **Voice intelligence** — speech-to-text, text-to-speech, interruption handling, and microphone controls.
6. **Windows desktop integration** — permission-gated application launching, window awareness, and safe file/system workflows.
7. **JARVIS interface and experience** — desktop UI, chat, voice visualizer, task/model managers, settings, logs, and notifications.
8. **Security, integration, and optimization** — permission hardening, emergency stop, audit trail, recovery, packaging, performance, and regression coverage.

## Safety architecture
The model is an untrusted proposer, not an authority. It cannot grant itself permissions or execute operating-system actions. A separate policy layer evaluates proposed capabilities. High-impact actions are denied in this build.

## Phase status
- Phase 1: implemented on `work/phase-1-foundation`; CI passed on the PR run. It remains an open pull request, not merged.
- Phase 2: implemented on `work/phase-2-local-intelligence`; latest CI run passed. Live Ollama and Windows/GPU validation remain deferred to final integration.
- Phase 3: implemented on `work/phase-3-memory`; CI passed (51 tests, 88% coverage). Includes opt-in SQLite notes and explicit conversation history, search, export, and deletion. App-level encryption and automatic retention are not included.
- Phase 4: implemented on `work/phase-4-research-agents`; CI passed (62 tests, 88% coverage). Includes optional web research, allowlisted local text search, specialist agents, bounded orchestration, and source provenance. External search is disabled by default.
- Phase 5: implemented on `work/phase-5-voice-intelligence`; CI passed (75 tests, 82% total coverage). Includes optional local speech recognition/synthesis, push-to-talk session controls, bounded WAV input, and no audio retention. Voice is disabled by default.

## Requirements and setup (PowerShell)
- Python 3.11+
- Ollama installed locally for model-backed chat

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -e ".[dev]"
Copy-Item .env.example .env
pytest
ruff check .
ruff format --check .
python -m static_core
```

OpenAPI docs: http://127.0.0.1:8765/docs

See docs/DEVELOPMENT.md, docs/ARCHITECTURE.md, docs/SECURITY_MODEL.md, docs/PHASE_GATES.md, docs/PHASE_2.md, and docs/PHASE_3.md, and docs/PHASE_4.md, and docs/PHASE_5.md.

The API binds to loopback by default. Do not expose it to a network until authentication and a deployment threat model are implemented.
