# Stage J.5 — Safe action execution framework

## Purpose

Introduce a narrow execution boundary for explicitly registered actions. A model-generated plan is a proposal only; it cannot invoke this executor directly or grant itself authority.

## Implemented action

Only one action is registered in this increment: `desktop.launch` / `launch` for an application already on the existing fixed Windows desktop allowlist. The resource must be an exact `app:<allowlisted-id>` value. The request must declare the trusted medium-risk class and contain no extra parameters.

## Preview and confirmation lifecycle

1. The caller submits a typed action proposal to `POST /v1/actions/preview`.
2. STATIC validates the exact capability, operation, resource shape, risk class, and empty parameter set, then asks the existing desktop controller for a preview.
3. The preview returns a short-lived, random, one-use token. No application is launched.
4. `POST /v1/actions/execute` requires the token and `confirmed=true`. A false confirmation does not execute or consume the preview.
5. STATIC consumes the token before delegating to the fixed desktop controller. Replays and expired previews are rejected.

Every action requires explicit per-action confirmation. This increment does not create persistent permission grants or let a task plan self-authorize.

## Safety invariants

- Emergency Stop is checked before preview and immediately before execution. Existing desktop Emergency Stop clears the underlying desktop preview token; a prior outer token cannot revive it after resume.
- No shell, arbitrary executable, command line, script, caller-supplied arguments, arbitrary path, file deletion, process termination, or keyboard/mouse injection is supported.
- Only the fixed desktop allowlist is delegated to the existing controller, which launches with `shell=False`.
- Tokens are random, short-lived, one-use, and kept in memory only.
- Activity middleware records request outcome, not token contents or user-supplied action parameters.
- A preview or model plan is never treated as approval.

## Validation coverage

Unit tests cover preview-only behavior, explicit confirmation, replay rejection, unsupported capability/operation/risk/resource/parameters, expiry, and Emergency Stop.
API tests cover preview, confirmation gating, one-use execution, and Emergency Stop invalidation.

## Limits and remaining work

- Only fixed Windows application launch is executable; task steps and specialist agents remain non-executing advisory/research roles.
- No durable grant registry, general policy-to-adapter routing, workspace file writes, general Windows automation, or high-impact operation support is added.
- Concurrency and target-device acceptance still require CI and MSI validation.