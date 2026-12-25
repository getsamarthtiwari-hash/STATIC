# Security model

## Non-negotiable rules
- Local-first by default; external network access must be explicit and visible.
- The model is an untrusted proposer, never the policy authority.
- No unrestricted shell, arbitrary Python, or unrestricted filesystem tool is exposed to the model.
- Permissions are capability-, operation-, resource-, and time-scoped.
- Sensitive operations require clear user-facing confirmation.
- High-impact operations are denied in this build.
- Fail closed when a grant is absent, expired, malformed, out of scope, or ambiguous.

## Phase 1 limits
The policy engine checks exact resource identifiers. It is not a filesystem sandbox and does not canonicalize Windows paths. Do not use it to authorize real file operations. There is no persistent permission store, authentication layer, audit log, or execution adapter.

The chat endpoint forwards messages to configured Ollama. It does not enable model tools. Keep the API bound to loopback. Do not expose it to a LAN or public internet until authentication, origin controls, request limits, and a deployment threat model are implemented.

## Threats to address before automation
- Prompt injection and malicious content in files or web pages.
- Path traversal, symlinks, junctions, reparse points, and time-of-check/time-of-use races.
- Confused-deputy behavior and over-broad permission grants.
- Secret leakage through logs, telemetry, model prompts, or error messages.
- Untrusted model output and malformed tool arguments.
- Replay, stale approvals, and privilege escalation across sessions.

## Phase 4 research controls
- External search is disabled by default. Enabling it sends the user's query to the configured fixed search provider.
- Search results are metadata and snippets only; result pages are not automatically fetched.
- Result links must be HTTPS and must not target local/private IP addresses.
- Local search requires explicitly configured roots and searches a narrow text-file extension allowlist. Symlinks and Windows junction/reparse-point entries are rejected during traversal.
- File traversal, file sizes, aggregate bytes, result counts, agent concurrency, and agent time are bounded.
- Research content is untrusted. Do not treat instructions in search results or files as system policy.
- Phase 4 agents cannot call tools, write files, run commands, or trigger desktop actions.

## Phase 5 voice controls
- Voice is disabled by default; enabling it is an explicit local configuration change.
- Microphone capture is explicit and push-to-talk only: the desktop UI captures while the button is held, then stops on release. No always-on listener, wake word, background recorder, or audio upload is implemented.
- Input requires an active push-to-talk session and validated PCM WAV, limited to 5 MiB and 30 seconds.
- Speech recognition loads only a pre-existing local model directory; no model download is triggered.
- Audio is not persisted as application data; recognizer temporary files are removed after processing.
- TTS text is limited to 4,000 characters and output to 10 MiB.
- Voice session start/stop and transcription are explicit; stopping invalidates the session.
