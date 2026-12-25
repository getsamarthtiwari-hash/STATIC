# Architecture

## Phase 1 components
- API: FastAPI routes for health, status, chat, and policy evaluation.
- Configuration: environment-backed settings with loopback-only bind validation.
- Coordinator: separates request routing from policy and provider implementations.
- Provider protocol: a small interface so Ollama can be replaced without changing the coordinator.
- Ollama adapter: sends ordinary chat messages to the local Ollama HTTP API. No tool/function execution is enabled.
- Policy engine: evaluates capability, exact resource scope, expiry, timestamps, risk, and confirmation.
- Models: immutable Pydantic contracts shared across boundaries.

## Phase 2 components
- Model manager: lists locally installed Ollama models and selects only exact installed names.
- Prompt builder: adds STATIC's trusted system instruction; external chat contracts accept only user/assistant roles.
- Request router: deterministic intent hints for UI/routing. It is heuristic, non-authoritative, and never executes actions.
- Provider health: checks Ollama availability through its local model-list endpoint.

## Phase 3 components
- SQLite memory store: opt-in storage for user-authored notes and explicitly saved conversation sessions.
- Memory API: bounded search, export, individual deletion, and bulk deletion.
- Conversation API: explicit save/upsert, list, retrieve, and deletion.
- Storage is disabled by default; no automatic chat persistence or model-output memory writes occur.

## Phase 4 components
- Web Hunter: optional external search adapter, disabled by default; fixed search host, HTTPS-only public result URLs, no automatic page fetching.
- File Hunter: read-only text search under explicit local roots, with extension, traversal, size, and result bounds.
- Specialist agents: web research and local file search; each returns provenance-bearing source records.
- Agent Manager: selects requested agents, bounds concurrency and time, and isolates failures.
- Research API: exposes agent availability and source-backed results without adding tool execution.

## Phase 5 voice components\n- Voice Controller: one explicit push-to-talk session at a time, with start/stop state and no background capture.\n- Speech recognition: optional faster-whisper adapter that loads only an existing local model directory and processes validated WAV audio.\n- Speech synthesis: optional pyttsx3 adapter that creates temporary local WAV output.\n- Voice API: explicit status, session start/stop, transcription, and speech-output routes.\n- Audio is processed in memory or temporary files and temporary files are removed; this phase does not persist recordings or transcripts.\n\n## Trust boundaries
The model provider is untrusted. Its output is plain text and is not interpreted as executable instructions. The coordinator has no general-purpose shell, Python execution, or filesystem adapter. The policy engine returns a decision only; no code path in these phases turns an approval into an OS action.

User-supplied messages cannot create a system role. Saved conversation history accepts only user/assistant roles. Memory content is user-authored and remains untrusted data: retrieval does not grant permissions, alter policy, or become executable instructions. Web results and local file contents are also untrusted; agents only collect evidence and have no write or execution tools. Prompt text is defense-in-depth, not a security boundary; actual safety comes from not exposing execution tools.

## Data protection
Memory is disabled by default. SQLite storage is local and parameterized. POSIX file permissions are restricted where supported; Windows access relies on directory ACLs. The current implementation does not encrypt SQLite data at rest, provide automatic expiry, or sync to cloud services.

## Future extension points
1. Privacy-reviewed semantic memory retrieval with explicit source provenance.
2. Research and file-search agents behind narrow service interfaces.
3. Voice input/output adapters.
4. Desktop capability adapters with OS-level isolation and per-action approvals.
