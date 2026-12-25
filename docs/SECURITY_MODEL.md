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
