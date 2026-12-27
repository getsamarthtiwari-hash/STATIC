# Architecture

## Core and intelligence
- FastAPI exposes a loopback-only API. The desktop launcher creates a fresh in-memory bearer token per process; middleware requires it for every `/v1/` route, and the UI client attaches it. `/health` remains available for startup checks. API-only development mode remains unauthenticated and loopback-only.
- Model manager selects only exact installed local models; STATIC adds its trusted system prompt.
- Request understanding is heuristic and non-authoritative.
- The assistant service provides one normalized response path from validated chat history through coordinator/model manager/provider.
- SQLite memory is opt-in; notes and conversation history are explicit user operations. The assistant only persists a conversation when the request explicitly sets persist=true.
- Web and file research agents are bounded and provenance-bearing. External search is disabled by default.
- The task engine accepts bounded plans for registered non-executing specialists and records checkpoints in an optional SQLite ledger. A local-model planner returns a validated preview; the desktop Tasks workspace requires explicit create/run/approve actions. Emergency Stop cancels non-terminal tasks. Restart recovery makes in-flight proposal/evidence steps retryable but never auto-resumes them.
- Dependent specialists receive only bounded outputs from explicitly declared, completed dependencies. Handoffs retain source attribution, are previewable without execution, and are treated as untrusted evidence.
- The local research synthesis specialist combines completed task evidence into a proposal with source labels; it cannot execute actions or grant permissions.
- Voice uses optional local faster-whisper and pyttsx3 adapters with explicit push-to-talk sessions; no always-on capture or audio retention.

## Windows desktop and UI
- Desktop controller supports a fixed Windows allowlist: Calculator, Notepad, Paint, File Explorer, Task Manager, Snipping Tool, and Control Panel.
- Optional Windows intelligence exposes a user-triggered, read-only snapshot of visible window titles and classes; it is disabled by default, bounded, local-only, and non-persistent.
- Every launch uses a short-lived preview and a one-use confirmation token.
- Launches use a fixed executable name with shell disabled; no arbitrary command or argument input exists.
- Tkinter desktop console communicates with the loopback API, keeps chat history in process memory, and discards stale displayed responses when cancelled.
- Conversation saving is controlled by an unchecked UI option and requires memory to be enabled.
- The model has no desktop or research tool interface and cannot mint approval tokens.

## Safety and audit
- Emergency stop is a persistent local latch. When active, middleware blocks assistant/chat, research, voice, desktop action, and Windows inspection routes.
- Re-arming requires a separate explicit confirmation request.
- Activity log stores only event category, outcome, and timestamp. It excludes prompts, transcripts, model output, file contents, and credentials.
- Activity log is bounded and rotates one backup.
- Policy evaluation remains separate from action execution.

## Trust boundaries
All model output, saved content, search results, and local file content are untrusted data. Prompt instructions are defense-in-depth, not a security boundary. The application does not expose shell, Python execution, arbitrary filesystem writes, keystroke injection, or unrestricted process control.

## Data protection and limitations
Memory is disabled by default and SQLite is not encrypted at rest. Local API access is not authenticated; loopback binding reduces exposure but is not a multi-user security boundary. Native microphone capture, full window-content inspection, GPU tuning, packaged installation, and target-Windows hardware validation remain deployment tasks.
