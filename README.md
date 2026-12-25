# STATIC

A local-first, privacy-conscious JARVIS-style desktop AI assistant for Windows 11, with a polished desktop console and explicit push-to-talk voice input.

## Eight-phase roadmap
1. Core foundation — API, coordinator, provider boundary, configuration, policy, tests, CI.
2. Local AI intelligence — Ollama model discovery/selection, trusted prompts, request understanding.
3. Memory and personalization — opt-in local notes and explicit conversation history, search, export, deletion.
4. Research and multi-agent — optional web research, bounded local file search, specialist agents, provenance.
5. Voice intelligence — optional local speech recognition/synthesis and explicit push-to-talk sessions.
6. Windows desktop integration — fixed allowlisted app launching with preview and one-time confirmation.
7. JARVIS interface — local chat console, model selector, explicit research, confirmed app launch, local speech playback, and emergency stop.
8. Security and integration — persistent emergency-stop latch, API safety middleware, privacy-minimizing activity log.

## Safety architecture
The model is an untrusted proposer, not an authority. It cannot grant itself permissions or execute operating-system actions. The desktop controller accepts only fixed application IDs (Calculator, Notepad, Paint), requires a short-lived preview token and explicit confirmation, and never invokes a shell or caller-supplied command. Memory, web research, voice, and desktop integration are opt-in.

The assistant endpoint connects the chat coordinator to optional conversation persistence. Saving is off by default and requires the UI checkbox plus STATIC_MEMORY_ENABLED=true. The model cannot invoke research or desktop tools.

The API binds to loopback by default. Do not expose it to a network until authentication and a deployment threat model are implemented.

## Run (PowerShell)
Requires Python 3.11+. Install Ollama locally for model-backed chat.

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -e ".[dev,desktop,voice]"
Copy-Item .env.example .env
pytest
ruff check .
ruff format --check .
python -m static_core
```

In a second terminal, launch the desktop console:

```powershell
python -m static_core.ui
```

OpenAPI docs: http://127.0.0.1:8765/docs\n\nWindows packaging: run the **Windows desktop package** GitHub Actions workflow manually or push a `v*` tag. It builds a portable `STATIC.exe` artifact; hardware-specific microphone, GPU, and packaging smoke checks are still required on the target laptop.

## Configuration defaults
- Memory: disabled; conversation saving is opt-in.
- External web research: disabled.
- Voice: disabled until explicitly enabled; microphone capture requires the optional desktop extra and local recognizer model.
- Desktop actions: disabled.
- API host: loopback only.
- Emergency stop: persisted locally until explicitly re-armed.

See docs/DEVELOPMENT.md, docs/ARCHITECTURE.md, docs/SECURITY_MODEL.md, docs/PHASE_GATES.md, docs/INTEGRATION.md, and docs/PHASE_6.md through docs/PHASE_8.md.
