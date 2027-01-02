# Phase acceptance gates

A phase is accepted only when implementation, documentation, automated tests, and CI are complete. Target Windows hardware validation is a final integration activity after all phases are implemented.

| Phase | Scope | Acceptance gate |
|---|---|---|
| 1 | Core foundation | Typed contracts, loopback API, provider boundary, fail-closed policy, CI |
| 2 | Local AI intelligence | Local model discovery/selection, trusted prompt, bounded requests |
| 3 | Memory | Opt-in storage, explicit save/search/export/delete, privacy tests |
| 4 | Research agents | Read-only allowlists, provenance, bounded concurrency/time |
| 5 | Voice | Opt-in local recognition/synthesis, explicit session lifecycle, bounded audio |
| 6 | Desktop integration | Fixed app allowlist, preview, one-time confirmation, no shell |
| 7 | Interface | Local desktop chat, status, response cancellation semantics, emergency-stop affordance |
| 8 | Security/integration | Persistent emergency stop, route blocking, audit metadata, recovery tests |

## Stage C — Expanded Windows intelligence

| Increment | Scope | Acceptance gate |
|---|---|---|
| C.1 | Read-only desktop awareness | Explicit one-time user request, bounded visible-window metadata, disabled by default, non-persistent, Emergency Stop protected |
| C.2 | Expanded Windows app catalog | Fixed executable allowlist, shell-free launch, one-use preview and confirmation, unknown targets rejected |

## Stage D — Advanced local intelligence

| Increment | Scope | Acceptance gate |
|---|---|---|
| D.1 | Evidence-aware specialist handoffs | Only explicitly declared completed dependencies; bounded summaries/proposals/sources; read-only preview; dependency failure blocks downstream execution |
| D.2 | Local research synthesis | Uses local coordinator; preserves source provenance; treats inherited data as untrusted; produces proposals only; no action authority |

## Global constraints
- The model is never an authorization authority.
- High-impact actions remain denied.
- No automatic memory writes, hidden recording, or unrestricted operating-system control.
- The API remains loopback-only until authentication is designed and reviewed.
- Conversation persistence requires explicit user opt-in on each assistant request.
- Automated tests/CI run during development; target-machine validation is deferred until the eight phases are implemented.


## Stage E — Specialist agents and multi-agent intelligence

| Increment | Scope | Acceptance gate |
|---|---|---|
| E.1 | Advisory security-review specialist | Requires explicit completed dependency context; local-model review only; cannot grant permissions, approve actions, or override the policy engine; bounded inputs and outputs; failure and no-context tests |
| E.2 | Evidence-aware quality-review specialist | Requires explicit completed dependency context; distinguishes observations from assumptions; identifies verification gaps; cannot certify task success; bounded inputs and outputs; failure and no-context tests |
| E.3 | Coordinator registration and orchestration | Both specialists appear in the registered task-agent directory, can be invoked only through validated task plans, and preserve dependency provenance; Linux/Windows CI passes |


## Stage F — Production readiness

| Increment | Scope | Acceptance gate |
|---|---|---|
| F.1 | Configuration hardening | Reject non-loopback API/Ollama endpoints, malformed ports, URL credentials/query/fragments, and unknown log levels; cover with tests |
| F.2 | Dependency hygiene | CI audits the resolved third-party dependency set for known vulnerabilities; known vulnerable versions are upgraded and failures block the security job |
| F.3 | Operational and release readiness | Document safe defaults, recovery boundaries, installer lifecycle, unsigned-artifact warning, and a target-device acceptance checklist; no unsupported production claims |

Stage F engineering acceptance does not equal release approval. Before daily use, complete the target Windows checklist in [Stage F](STAGE_F.md). Network exposure, encrypted-at-rest storage, code signing, reproducible dependency locking, and automatic update delivery remain future work.


## Stage G — Local API session hardening

| Increment | Scope | Acceptance gate |
|---|---|---|
| G.1 | Per-launch desktop API session | Random in-memory bearer token; every `/v1/` route protected in desktop mode; production fails closed without token; tests prove unauthorized requests are rejected; no token persistence |

## Stage H — Read-only system diagnostics

| Increment | Scope | Acceptance gate |
|---|---|---|
| H.1 | Local resource telemetry | User-triggered CPU, memory, system-drive, optional NVIDIA GPU snapshot; fixed no-shell GPU query; bounded output; no identity/path disclosure; no model transfer or persistence; Linux and Windows tests |


## Stage I — encrypted local data and protected key management

| Increment | Scope | Acceptance gate |
|---|---|---|
| I.1 | Protected data-encryption key | Random per-install key protected with Windows DPAPI; no hard-coded or identity-derived keys; fail closed on key errors |
| I.2 | Authenticated encrypted memory and task payloads | AEAD encryption, unique nonces, record-bound associated data, tamper detection, no plaintext payload leakage to DB/WAL/logs |
| I.3 | Safe legacy migration and recovery | Explicit user consent, crash-safe migration, verified encrypted replacement, original plaintext retained until verification, documented recovery limits |
| I.4 | Export and deletion boundaries | Explicit plaintext export warning, encrypted backup policy, accurate SQLite/SSD deletion limitations |

See [Stage I](STAGE_I.md). Stage I remains in progress until code, Linux/Windows CI, security tests, and target Windows 11 DPAPI/migration acceptance pass.


## Future interface milestone

The earlier premium desktop experience scope (new chat, regeneration, transcript export, and keyboard shortcuts) remains planned and is not part of Stage E. It will be tracked with the later interface redesign milestone in the master capability catalogue.


### Stage F — Windows integration acceptance extension

| Increment | Scope | Acceptance gate |
|---|---|---|
| F.4 | End-to-end allowlisted desktop workflows | API preview does not launch; one-use token launches only a fixed executable with shell disabled; replay and unknown apps rejected; Emergency Stop invalidates pending previews and explicit re-arm does not revive them; Windows/Linux CI passes |

See [Stage F Windows integration](STAGE_F_WINDOWS_INTEGRATION.md). The original [Stage F production-readiness record](STAGE_F.md) remains intact.


## Stage J — Natural-language task planning

| Increment | Scope | Acceptance gate |
|---|---|---|
| J.1 | Unified natural-language planning preview | A user goal is classified and converted by the local planner into a strictly validated plan using registered specialists only; response is explicitly preview-only and creates no task, grants no permission, persists no content, and executes nothing; Emergency Stop blocks the route; malformed plans and unavailable specialists fail closed; Linux and Windows CI pass |

The `/v1/assistant/plan` endpoint is a planning interface, not general-purpose execution. The user must inspect the proposal and separately create and start a task. Arbitrary shell, generated code execution, unrestricted file mutation, and unbounded desktop control remain out of scope.


### Stage J.2 / J.6 / J.9 — bounded workspace operations

| Increment | Scope | Acceptance gate |
|---|---|---|
| J.2 | Opt-in workspace listing/reading and preview-confirm creation of new UTF-8 text files | Configured root only; 256 KiB file bound; traversal and symlinks rejected; no overwrite/delete/move/rename; one-use expiring token; Emergency Stop invalidates pending tokens |
| J.6 | Bounded text search and preview-confirm edit of existing UTF-8 text files | 200-file / 2 MiB / 100-match search caps; expected SHA-256; full before/after preview; stale-content refusal; one-use token |
| J.9 | Deterministic natural-language workspace command preview | Exact list/search/read/create/edit command grammar; no write during preview; create/edit require separate one-use confirmation; tokens bound to operation type; Emergency Stop and opt-in defaults preserved |

See [Stage J.2 workspace implementation](STAGE_J2_WORKSPACE.md) and [Stage J.9 natural-language workspace preview](STAGE_J9_NATURAL_LANGUAGE_WORKSPACE.md). This is a bounded API integration, not a general natural-language executor or desktop UI integration.


### Stage J.10 — desktop workspace interface

| Increment | Scope | Acceptance gate |
|---|---|---|
| J.10 | Desktop Workspace window for the J.9 deterministic command API | Disabled-by-default status is visible; preview is non-mutating; create/edit requires separate UI confirmation; only workspace confirmation endpoints accepted; Emergency Stop closes the panel and clears pending preview; UI tests and Windows/Linux CI pass |

See [Stage J.10 desktop workspace UI](STAGE_J10_WORKSPACE_DESKTOP_UI.md). This is an interface to the bounded workspace API, not general desktop automation.


### Stage J.11 — read-to-edit assistance

| Increment | Scope | Acceptance gate |
|---|---|---|
| J.11 | Reads return SHA-256 and the desktop panel prepares hash-checked edits from read results | Digest matches exact returned bytes; UI pre-fills case-preserving path/content/hash; preview remains non-mutating; stale content is rejected; explicit confirmation remains separate; Windows/Linux tests pass |

See [Stage J.11 workspace edit assistance](STAGE_J11_WORKSPACE_EDIT_ASSIST.md).
