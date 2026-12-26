# Architecture

## Core and intelligence
- FastAPI exposes a loopback-only API; the coordinator routes text to Ollama through a text-only provider protocol.
- Model manager selects only exact installed local models; STATIC adds its trusted system prompt.
- Request understanding is heuristic and non-authoritative.
- The assistant service provides one normalized response path from validated chat history through coordinator/model manager/provider.
- SQLite memory is opt-in; notes and conversation history are explicit user operations. The assistant only persists a conversation when the request explicitly sets persist=true.
- Web and file research agents are bounded and provenance-bearing. External search is disabled by default.
- The task engine accepts bounded, ordered plans for registered specialists and records step outputs and checkpoints in a bounded ledger. Research/file agents gather read-only evidence; planning creates deterministic outlines; coding returns local-model proposals only; computer assistance explains the preview flow without launching apps. Task history is optionally persisted to a separate SQLite store; in-flight work is recovered for explicit retry, never auto-resumed. Task endpoints do not expose operating-system execution.
- Voice uses optional local faster-whisper and pyttsx3 adapters with explicit push-to-talk sessions; no always-on capture or audio retention.

## Windows desktop and UI
- Desktop controller supports only Calculator, Notepad, and Paint on Windows.
- Every launch uses a short-lived preview and a one-use confirmation token.
- Launches use a fixed executable name with shell disabled; no arbitrary command or argument input exists.
- Tkinter desktop console communicates with the loopback API, keeps chat history in process memory, and discards stale displayed responses when cancelled.
- Conversation saving is controlled by an unchecked UI option and requires memory to be enabled.
- The model has no desktop or research tool interface and cannot mint approval tokens.

## Safety and audit
- Emergency stop is a persistent local latch. When active, middleware blocks assistant/chat, research, voice, and desktop action routes.
- Re-arming requires a separate explicit confirmation request.
- Activity log stores only event category, outcome, and timestamp. It excludes prompts, transcripts, model output, file contents, and credentials.
- Activity log is bounded and rotates one backup.
- Policy evaluation remains separate from action execution.

## Trust boundaries
All model output, saved content, search results, and local file content are untrusted data. Prompt instructions are defense-in-depth, not a security boundary. The application does not expose shell, Python execution, arbitrary filesystem writes, keystroke injection, or unrestricted process control.

## Data protection and limitations
Memory is disabled by default and SQLite is not encrypted at rest. Local API access is not authenticated; loopback binding reduces exposure but is not a multi-user security boundary. Native microphone capture, window scraping, GPU tuning, packaged installation, and target-Windows hardware validation remain deployment tasks.
