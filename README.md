# STATIC

A local-first, privacy-conscious desktop AI assistant for Windows 11.

## Roadmap
1. Core foundation: API, coordinator, provider boundary, configuration, policy, tests, and CI.
2. Local intelligence: opt-in local memory and allowlisted file search.
3. Research and agents: cited web research and bounded specialist-agent orchestration.
4. Voice: speech-to-text, text-to-speech, and conversational turn management.
5. Windows integration and experience: permission-gated desktop workflows and desktop UI.
6. Security and release readiness: integration, packaging, regression testing, and optimization.

## Safety architecture
The model is an untrusted proposer, not an authority. It cannot grant itself permissions or execute operating-system actions. A separate policy layer evaluates proposed capabilities. High-impact actions are denied in this build.

## Phase 1 status
This branch provides a local API, typed contracts, an Ollama provider adapter, and policy evaluation. It does not perform desktop automation, persistent memory, web research, or voice interaction.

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
    uvicorn static_core.api:app --host 127.0.0.1 --port 8765

OpenAPI docs: http://127.0.0.1:8765/docs

See docs/DEVELOPMENT.md, docs/ARCHITECTURE.md, docs/SECURITY_MODEL.md, and docs/PHASE_GATES.md.

The API binds to loopback by default. Do not expose it to a network until authentication and a deployment threat model are implemented.
