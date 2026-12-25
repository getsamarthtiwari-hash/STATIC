# STATIC

A local-first, privacy-conscious JARVIS-style desktop AI assistant for Windows 11.

## Development roadmap
1. **Core foundation** — API, coordinator, provider boundary, configuration, policy, tests, and CI.
2. **Local AI intelligence** — Ollama integration, model selection, prompt management, and request understanding.
3. **Memory and personalization** — opt-in local memory, conversation history, memory search, export, and deletion controls.
4. **Research and multi-agent system** — cited web research, File Hunter, specialist agents, and bounded orchestration.
5. **Voice intelligence** — speech-to-text, text-to-speech, interruption handling, and microphone controls.
6. **Windows desktop integration** — permission-gated application launching, window awareness, and safe file/system workflows.
7. **JARVIS interface and experience** — desktop UI, chat, voice visualizer, task/model managers, settings, logs, and notifications.
8. **Security, integration, and optimization** — permission hardening, emergency stop, audit trail, recovery, packaging, performance, and regression coverage.

## Safety architecture
The model is an untrusted proposer, not an authority. It cannot grant itself permissions or execute operating-system actions. A separate policy layer evaluates proposed capabilities. High-impact actions are denied in this build.

## Phase 1 status
Phase 1 implementation is complete on work/phase-1-foundation. GitHub Actions verifies linting, formatting, and 28 automated tests (88% measured coverage on the CI run). Desktop automation, persistent memory, web research, and voice are intentionally deferred to later phases. Windows laptop end-to-end validation is deferred until all planned phases are implemented.

## Requirements
- Python 3.11+
- Ollama installed locally for model-backed chat (optional for API and policy development)

## Setup (PowerShell)
    py -3.11 -m venv .venv
    .\.venv\Scripts\Activate.ps1
    python -m pip install --upgrade pip
    pip install -e ".[dev]"
    Copy-Item .env.example .env
    pytest
    ruff check .
    ruff format --check .
    python -m static_core

OpenAPI docs: http://127.0.0.1:8765/docs

See docs/DEVELOPMENT.md, docs/ARCHITECTURE.md, docs/SECURITY_MODEL.md, and docs/PHASE_GATES.md.

The API binds to loopback by default. Do not expose it to a network until authentication and a deployment threat model are implemented.
