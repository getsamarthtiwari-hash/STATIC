# STATIC security model

## Core principles
- Local-first by default. External web search is disabled unless explicitly enabled in local configuration.
- The model is an untrusted proposer, never the policy authority.
- No unrestricted shell, arbitrary Python, keystroke injection, or unrestricted filesystem tool is exposed to the model.
- Sensitive desktop operations require a visible user confirmation.
- Deny by default when a permission, approval, configuration, or target is missing or ambiguous.
- Do not expose the local API to a LAN or public network.

## API and trust boundaries
The API binds to a loopback address only. The desktop launcher creates a fresh 256-bit-class URL-safe bearer secret in memory for each process and passes it only to the in-process desktop client. All `/v1/` routes require that token when the desktop launcher is active; `/health` is the sole unauthenticated startup probe. Tokens are not written to disk or activity logs. Production mode fails closed if no token is initialized. API-only development mode remains unauthenticated for developer tooling and must stay loopback-only. This reduces accidental access by unrelated local clients but does not isolate against malware running as the same Windows user, protect against process memory inspection, or make the service suitable for LAN/public exposure. A network deployment still requires a reviewed authentication model, origin/CSRF controls, rate limits, and a deployment threat model.

The coordinator sends user/assistant conversation messages to the configured local Ollama provider. Provider output is plain text. Model output cannot invoke research agents, grant permissions, launch applications, or execute commands.

The Stage B task engine accepts explicit bounded plans and dispatches only to registered non-executing specialists. Plans are ordered, limited to 12 steps, and may depend only on earlier steps. The local-model planner returns a schema-validated preview only; it does not create or run a task. The desktop Tasks workspace requires separate user actions to create, run, approve, and cancel work. Optional approval checkpoints pause before a specialist is invoked; approval does not grant operating-system authority. Emergency Stop cancels all non-terminal tasks and discards late in-flight results, but cannot forcibly terminate an Ollama inference already underway. Task history persistence is opt-in through STATIC_TASK_HISTORY_ENABLED and uses a separate local SQLite database; it may contain queries, snippets, and proposals, and SQLite is not encrypted at rest. On restart, in-flight read-only/proposal steps return to a retryable pending state, but STATIC never auto-resumes them.

The original policy evaluator checks structured capability/resource requests and fails closed without a valid grant. It is not a filesystem sandbox and does not authorize the separate fixed desktop allowlist.

## Local data and memory
- Notes and conversation history are disabled by default.
- Conversation persistence requires memory to be enabled in local configuration and the user to select the save control.
- Saved conversations can be loaded, deleted, or exported to a user-selected file.
- SQLite data, activity records, and the emergency-stop latch default to the per-user application data directory (LOCALAPPDATA/STATIC on Windows).
- SQLite is not encrypted at rest. Windows account permissions and device encryption remain important.
- The application does not log prompts, transcripts, file contents, tokens, or model output in its activity log.

## Research and local files
- External search is disabled by default. Enabling it sends explicit user research queries to the configured fixed search provider.
- Search results are metadata and snippets only; result pages are not automatically fetched or crawled.
- Result links are filtered to public HTTPS targets.
- Local search requires explicitly configured roots and searches a narrow text-file extension allowlist.
- File count, traversal depth, per-file size, aggregate bytes, result count, agent concurrency, and execution time are bounded.
- Symlinks and Windows junction/reparse-point entries are pruned during traversal.
- File Hunter is a read-only discovery feature, not a general-purpose filesystem sandbox or authorization service. Avoid configuring sensitive roots.
- Research content is untrusted evidence. Instructions found in files or web results never become system policy.

## Voice and audio
- Voice is disabled by default. No always-on microphone, wake word, background recorder, or cloud audio upload is implemented.
- The desktop microphone control is push-to-talk: capture begins only after a voice session starts and ends when the user releases the control.
- Transcription is local. The transcript is placed in the composer and is not automatically submitted.
- Input is bounded PCM WAV: mono/stereo, 16-bit, supported sample rates, maximum 5 MiB and 30 seconds.
- The recognizer loads only a pre-existing local model directory; it never downloads a model.
- CUDA is selected when automatic detection reports an available device; failed automatic CUDA initialization falls back to CPU/int8. CUDA/cuDNN compatibility depends on the local CTranslate2 installation.
- Temporary recognizer WAV files are removed after processing. Audio is not persisted as application data.
- TTS is local and optional. Voice output does not grant execution capability.

## Windows desktop actions
- Desktop integration is disabled by default.
- Only the fixed application IDs Calculator, Notepad, Paint, File Explorer, Task Manager, Snipping Tool, and Control Panel are allowlisted.
- Each launch requires a short-lived, single-use preview token and a visible confirmation in the UI.
- Execution uses fixed executable names with shell=False; callers cannot provide arguments or arbitrary commands.
- The model cannot create or consume preview tokens.
- No general process launch, shell access, script execution, background window monitoring, window-content scraping, or keystroke injection is provided.

## Agent context handoffs
- A task step receives results only from the completed step IDs explicitly listed in its dependency list (maximum five).
- Handoffs are bounded and preserve source IDs/URIs. The preview endpoint is read-only and does not run a specialist.
- Prior summaries, proposals, snippets, and documents are untrusted data; they cannot grant permissions or override agent instructions.
- Research synthesis uses the configured local model, emits a proposal, and may still make mistakes or mislabel evidence. Verify important claims against original sources.

## Windows intelligence
- Window inspection is disabled by default and requires STATIC_WINDOWS_INTELLIGENCE_ENABLED=true.
- The user must explicitly select Inspect desktop and confirm before STATIC reads visible titled top-level windows.
- The one-time snapshot is limited to 30 window titles and class names; it does not read window contents, controls, clipboard, hidden windows, or process command lines.
- Window titles may contain sensitive information. Results are displayed locally, are not persisted, and are not sent to a model or external service.
- Emergency Stop blocks inspection and closes any displayed snapshot.
- The fixed application allowlist includes Calculator, Notepad, Paint, File Explorer, Task Manager, Snipping Tool, and Control Panel. Every launch remains preview-and-confirm, one-use, and shell-free.

## Emergency stop and audit
- Emergency stop is persisted locally and remains active across restarts until the user explicitly confirms re-arming.
- It blocks new chat, research, voice, and desktop capability requests and invalidates pending desktop previews.
- The activity log stores only event categories, outcomes, and timestamps. It is size-bounded and keeps one rotated backup.
- Emergency stop does not forcibly terminate an Ollama inference already in progress or close an application already launched. It is not a replacement for Windows process controls.

## Remaining limitations
- The local API is unauthenticated; do not expose it beyond loopback.
- SQLite is not encrypted at rest.
- File search is read-only and bounded, but not a hardened sandbox against every filesystem race or malicious local filesystem change.
- Target-device microphone permissions, CUDA runtime compatibility, GPU performance, packaged startup, and Windows hardware validation still require testing on the actual laptop.
- The Windows package workflow builds a portable executable and per-user installer, then smoke-tests install/uninstall on a GitHub-hosted Windows runner. Artifacts are unsigned. This CI check does not prove startup, audio, GPU, or UI behavior on the target laptop. Code signing, reproducible dependency locking, and update delivery remain release work.

## Repository secret scanning

The CI workflow includes a full-history Gitleaks scan. It checks the current working tree and commits reachable in the fetched repository history; it does not guarantee that every secret ever pushed to every deleted/unreachable ref has been found. A finding must be treated as exposed: revoke or rotate the credential with its provider, assess access logs, and follow GitHub's sensitive-data removal guidance if history rewriting is needed. Removing a value in a later commit does not make an earlier exposed credential safe. Do not paste discovered secret values into issues or chat.
