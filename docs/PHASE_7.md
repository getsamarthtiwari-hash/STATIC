# Phase 7 — JARVIS Interface and Experience

## Delivered
- Windows-compatible desktop console (run with `python -m static_core.launcher` or the installed `static` command).
- Local API chat, model discovery/selection, status refresh, and in-session chat history.
- Explicit research requests through the bounded agent API.
- Allowlisted desktop application preview and visible confirmation before launch.
- Optional local text-to-speech playback through the voice API and Windows playback support.
- Explicit hold-to-talk microphone capture through the optional sounddevice adapter; release ends capture and places the local transcript in the composer without submitting it.
- Dark, high-contrast desktop styling, conversation tags, scrollable chat, and a one-click launcher that starts and stops the loopback API with the UI.
- Response-display cancellation and an unchecked "Save conversation locally" control.
- Saved conversation library with explicit load/delete and user-selected JSON memory export.
- Emergency-stop and explicit re-arm controls, plus a recent activity-log view.
- No hidden microphone capture, background listening, model-generated tool execution, or automatic memory writes.

## User experience boundaries
The UI uses background workers so network calls do not block the window. Cancelling a response invalidates its UI generation and hides stale output; it does not claim to cancel Ollama inference. Research runs only after the user presses its button. Desktop app launches require a preview and an explicit confirmation dialog. Speech playback uses the local voice endpoint and Windows playback support; voice must be enabled and configured separately. Chat history remains in process memory unless the user explicitly opts to save it. Saved conversations can be loaded or deleted in the conversation library; export requires a user-selected destination.

The desktop console uses Tkinter plus optional local audio dependencies. The primary entry point is `python -m static_core.launcher`; it starts the local API and desktop UI together. A Windows packaging workflow builds a portable single-file executable and a per-user Inno Setup installer with Start Menu and optional desktop shortcuts. Native device selection, rich voice visualizers, notifications, and code signing remain future release enhancements.
