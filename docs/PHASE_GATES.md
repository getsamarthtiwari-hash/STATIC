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


## Stage E — Premium desktop experience

| Increment | Scope | Acceptance gate |
|---|---|---|
| E.1 | New chat, text reply regeneration, transcript export and keyboard shortcuts | Confirmation before clearing a non-empty transcript; no deletion of saved conversations; regenerate only text turns and preserve previous answer on failure; export only to a user-selected local path |
