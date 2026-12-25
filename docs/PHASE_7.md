# Phase 7 — JARVIS Interface and Experience

## Delivered
- Standard-library Windows-compatible desktop console (run with python -m static_core.ui).
- Local API chat, status refresh, explicit research requests, and optional local text-to-speech playback.
- In-session chat history and response-display cancellation.
- Unchecked "Save conversation locally" control; it calls the assistant orchestration endpoint with explicit persistence consent.
- Emergency-stop control with explicit confirmation.
- No hidden microphone capture, background listening, model-generated tool execution, or automatic memory writes.

## User experience boundaries
The UI uses background workers so network calls do not block the window. Cancelling a response invalidates its UI generation and hides stale output; it does not claim to cancel Ollama inference. Research runs only after the user presses its button. Speech playback uses the local voice endpoint and Windows playback support; voice must be enabled and configured separately. Chat history remains in process memory unless the user explicitly opts to save it.

The desktop console is intentionally minimal and uses Tkinter from the Python standard library. Native microphone capture, rich voice visualizers, notifications, and packaged installer remain future presentation enhancements.
