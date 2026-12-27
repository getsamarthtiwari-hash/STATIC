# Cross-phase integration

## Unified assistant path
The desktop chat console calls POST /v1/assistant/respond. The endpoint routes validated user/assistant history through the coordinator and selected local Ollama model. It returns a normalized response contract.

Conversation persistence is strictly explicit: the request must set persist=true, memory must be enabled, and the user must turn on the UI's "Save conversation locally" control. No prompt, transcript, or model output is silently written to memory. A saved session receives a random identifier and can use the existing export and deletion APIs.

## Connected capability boundaries
- Local intelligence: assistant service -> coordinator -> model manager -> Ollama text-only provider.
- Memory: assistant service -> opt-in SQLite store, only after explicit save request.
- Research: explicit UI action -> bounded agent manager -> provenance-bearing results; model output cannot invoke agents.
- Voice: hold-to-talk desktop capture -> push-to-talk session API -> local recognizer; release ends capture and the transcript is inserted into the composer without automatic submission. Optional local speech output uses Windows playback. Transcription remains plain text and grants no capability.
- Desktop: preview -> visible user confirmation -> one-use allowlisted launch. The fixed Windows app catalog includes Calculator, Notepad, Paint, File Explorer, Task Manager, Snipping Tool, and Control Panel.
- Windows awareness: explicit user confirmation -> one-time bounded window-title/class snapshot -> local display only; no monitoring or persistence.
- Safety: persistent emergency-stop middleware blocks assistant, chat, research, voice, desktop actions, and Windows inspection until explicit resume.
- Audit: mutation middleware records metadata-only event categories and outcomes.

## Operational notes
The UI's cancel control suppresses stale output but does not terminate Ollama inference. Emergency stop blocks new protected requests but does not terminate already-running inference or close applications already launched. The desktop launcher binds the API to loopback and requires a fresh in-memory bearer token for all `/v1/` routes. API-only development mode remains unauthenticated and loopback-only. Neither mode is approved for LAN or public exposure. SQLite is not encrypted at rest. Target Windows microphone permission behavior, GPU performance, packaged executable startup, and hardware-specific validation remain pending.


## Stage D — Advanced intelligence
- Task dependencies pass bounded completed outputs only to explicitly dependent steps.
- The desktop task workspace can preview a handoff without running it.
- Local research synthesis preserves source references and returns a proposal only; it does not execute actions.


## Stage E — Premium desktop experience

The desktop chat provides explicit **New chat**, **Regenerate reply**, and **Export chat** controls, with Ctrl+N, Ctrl+R, and Ctrl+E shortcuts. New chat confirms before clearing the visible transcript; saved conversations are not deleted. Regeneration is limited to text-only turns and preserves the previous answer if the retry fails. Export creates a user-selected local Markdown transcript. These controls do not change the existing explicit local-memory opt-in. See [Stage E](docs/STAGE_E.md).


## Stage G — Local API session

The desktop launcher generates a fresh in-memory bearer token for each process. The UI client sends it on every versioned API request. The token is not written to disk. This is defense-in-depth for the single-user desktop process, not protection against malware running as the same Windows user or process-memory inspection. See [Stage G](STAGE_G.md).

## Stage H — Read-only system diagnostics

The user-triggered System view reads CPU, memory, system-drive, and optional NVIDIA telemetry locally. The query is fixed, bounded, read-only, and never sent to the model or persisted. NVIDIA data is optional and depends on the installed driver utility.
