# STATIC

A local-first, privacy-conscious JARVIS-style desktop AI assistant for Windows 11, with a polished desktop console and explicit push-to-talk voice input.

## Eight-phase roadmap
1. Core foundation — API, coordinator, provider boundary, configuration, policy, tests, CI.
2. Local AI intelligence — Ollama model discovery/selection, trusted prompts, request understanding.
3. Memory and personalization — opt-in local notes and explicit conversation history, search, export, deletion.
4. Research and multi-agent — optional web research, bounded local file search, specialist agents, provenance.
5. Voice intelligence — optional local speech recognition/synthesis and explicit push-to-talk sessions.
6. Windows desktop integration — fixed allowlisted app launching with preview and one-time confirmation.
7. JARVIS interface — polished local chat console, model selector, explicit research, confirmed app launch, hold-to-talk microphone capture, local speech playback, and emergency stop.
8. Security and integration — persistent emergency-stop latch, API safety middleware, privacy-minimizing activity log.

## Stage D advanced intelligence

Task plans can pass bounded results from explicitly declared completed dependencies to later specialist steps. The local `research_synthesis` specialist can synthesize those results while preserving source references. Handoffs are previewable, marked untrusted, and do not grant tools or permissions. See [Stage D](docs/STAGE_D.md).

## Safety architecture
The model is an untrusted proposer, not an authority. It cannot grant itself permissions or execute operating-system actions. The desktop controller accepts only fixed application IDs (Calculator, Notepad, Paint, File Explorer, Task Manager, Snipping Tool, and Control Panel), requires a short-lived preview token and explicit confirmation, and never invokes a shell or caller-supplied command. Memory, web research, voice, and desktop integration are opt-in.

The assistant endpoint connects the chat coordinator to optional conversation persistence. Saving is off by default and requires the UI checkbox plus STATIC_MEMORY_ENABLED=true. The desktop includes a saved-conversation library and explicit user-selected memory export. The model cannot invoke research or desktop tools.

The desktop launcher binds the API to loopback and creates a fresh in-memory bearer token for each process; the UI receives that token directly and it is never written to disk. `/health` remains available for startup checks. API-only development mode is intentionally unauthenticated and must remain loopback-only; production mode fails closed if the desktop session token is missing. This is local-session hardening, not a substitute for a reviewed multi-user/network deployment.

## Run (PowerShell)
Requires Python 3.11+. Install Ollama locally for model-backed chat, then pull the configured default model with `ollama pull llama3.2`.

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -e ".[dev,desktop,voice]"
Copy-Item .env.example .env
pytest
ruff check .
ruff format --check .
python -m static_core.launcher
```

The launcher starts the loopback API and desktop console together. Close the STATIC window to stop both. For API-only development, use `python -m static_core`.

To analyze an image, use **Attach image**, write a question, and send it. STATIC normalizes the image locally and uses only the currently selected Ollama model when its provider metadata reports vision support. Image requests are not saved to conversation memory; no cloud fallback is used. See [Phase 10.2](docs/PHASE_10_2.md) for limits and privacy details.

To analyze the current screen, press **Capture screen**, review the primary-display preview, and explicitly attach it. The screenshot is submitted only when you separately press **Send**. Capture is one-shot, in-memory, and never runs in the background. See [Phase 10.3](docs/PHASE_10_3.md) for limits and privacy details.

To analyze a document, use **Attach document**, review the extracted text, and explicitly attach it before sending your question. STATIC supports bounded local PDF, TXT, and Markdown extraction; scanned PDFs are not OCR-processed. Extracted text may be saved only if conversation persistence is explicitly enabled. See [Phase 10.4](docs/PHASE_10_4.md) for limits and privacy details.

Hold **Hold to talk** to capture microphone audio. Releasing the button ends capture and inserts a local transcript into the message box; it is never sent automatically. Enable voice in `.env` and configure an already-downloaded local speech model before using recognition.

The voice row also offers **Speak replies automatically**, which is off by default, and a **Stop speech** control. Spoken replies use local synthesis and can be interrupted. Long replies are spoken in bounded chunks. Voice transcripts remain in the composer until you explicitly press **Send**. See [Phase 11.1](docs/PHASE_11_1.md) for details.

To inspect visible desktop windows, enable `STATIC_WINDOWS_INTELLIGENCE_ENABLED=true`, then select **Inspect desktop** and confirm the privacy prompt. STATIC shows a one-time local snapshot of window titles and classes; it does not read window contents, monitor in the background, or save the snapshot. See [Stage C](docs/STAGE_C.md).

OpenAPI docs: http://127.0.0.1:8765/docs

Windows packaging: run the **Windows desktop package** GitHub Actions workflow manually, push to the cumulative Stage F branch, or push a `v*` tag. It builds a portable STATIC.exe and a per-user Windows installer with Start Menu and optional desktop shortcuts. The hosted Windows runner checks installation, launch, upgrade, and uninstall, preserves user configuration, and generates SHA-256 checksums. The installer is not code-signed; microphone, GPU acceleration, actual desktop interaction, and device-specific validation still require the target laptop.

## Configuration defaults
- Memory: disabled; conversation saving is opt-in.
- External web research: disabled.
- Voice: disabled until explicitly enabled; microphone capture requires the optional desktop extra and local recognizer model.
- User data: stored under `%LOCALAPPDATA%\STATIC` on Windows by default; override paths only when needed.
- Desktop actions: disabled.
- Windows window inspection: disabled; one-time inspection requires explicit confirmation and is not persisted.
- API host: loopback only.
- Emergency stop: persisted locally until explicitly re-armed.

See docs/DEVELOPMENT.md, docs/ARCHITECTURE.md, docs/SECURITY_MODEL.md, docs/PHASE_GATES.md, docs/INTEGRATION.md, docs/PACKAGED_WINDOWS.md, and docs/PHASE_6.md through docs/PHASE_8.md.


## Stage E — Premium desktop experience

The desktop chat provides explicit **New chat**, **Regenerate reply**, and **Export chat** controls, with Ctrl+N, Ctrl+R, and Ctrl+E shortcuts. New chat confirms before clearing the visible transcript; saved conversations are not deleted. Regeneration is limited to text-only turns and preserves the previous answer if the retry fails. Export creates a user-selected local Markdown transcript. These controls do not change the existing explicit local-memory opt-in. See [Stage E](docs/STAGE_E.md).


## Stage F — Production readiness

Stage F adds stricter local configuration validation, a dependency vulnerability audit in CI, and an explicit production acceptance checklist covering security, privacy, recovery, packaging, and target-device checks. It does not make the loopback API authenticated, encrypt SQLite, sign the installer, or claim hardware acceptance. See [Stage F](docs/STAGE_F.md).


## Stage H — Read-only system diagnostics

The desktop footer's **System** action shows a one-time local snapshot of CPU utilization, logical cores, memory use, system-drive use, and optional NVIDIA GPU utilization/memory. GPU telemetry uses a fixed `nvidia-smi` query when the utility is installed. Metrics are read-only, are not sent to the model, and are not persisted. GPU fields may be unavailable on systems without the NVIDIA utility. See [Stage H](docs/STAGE_H.md).


## Master capability register

The complete JARVIS target, current implementation evidence, deliberate safety boundaries, and remaining stages are tracked in [the master capability catalogue](docs/JARVIS_CAPABILITY_CATALOGUE.md). A capability is not considered complete merely because it appears in a plan or UI; it must be implemented, tested, and accepted on the target Windows device.
