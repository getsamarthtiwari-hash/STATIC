# Stage C — Security and autonomy boundary hardening

**Status:** Implemented in this branch; CI validation pending.
**Scope:** The security/autonomy milestone in the approved STATIC roadmap. This is distinct from the older repository phase label "Stage C — Expanded Windows intelligence" in `PHASE_GATES.md`, which is already part of the cumulative baseline.

## Objective

Make sure that a model, caller, agent, or retrieved document cannot lower an operation's risk classification or turn a proposal into permission. Keep execution bounded until a separately reviewed tool-execution layer exists.

## Implemented

### Trusted operation-risk catalogue

- Risk is now classified by an application-owned exact `(capability, operation)` catalogue in `static_core.policy`.
- The risk value supplied in an action request must match the trusted classification. A caller cannot label a medium-risk desktop launch as low risk to avoid confirmation.
- Unknown capability/operation pairs are denied by default, even if a matching grant-shaped object is supplied.
- High-impact operations in the catalogue are denied in this build.
- Medium-risk operations require explicit confirmation even if the supplied grant says confirmation is not required.
- Existing grant checks remain: timezone-aware and active timestamps, expiry, exact capability, exact operation, and exact resource scope.
- The evaluator returns a policy decision only. It does not execute an action, issue a durable grant, or create an execution token.

### Current operation catalogue

| Capability | Operation | Trusted risk | Decision |
|---|---|---|---|
| `files.read` | `list`, `read` | Low | May pass exact grant checks |
| `system.read` | `status`, `inspect` | Low | May pass exact grant checks |
| `desktop.launch` | `launch` | Medium | Requires explicit confirmation |
| `files.write` | `create`, `update`, `rename`, `move` | Medium | Requires explicit confirmation |
| `files.delete` | `delete` | High | Denied |
| Any unlisted pair | Any | Undefined | Denied |

This catalogue is intentionally small. Adding a capability requires a reviewed code change and tests; the model cannot extend it.

## Safety boundary retained

- The local model remains a proposer, not an authority.
- Specialist agents remain non-executing; no model-generated shell, arbitrary Python, file-write, or general desktop tool is introduced.
- Desktop application launch remains a separate fixed allowlist with preview and one-use confirmation.
- Emergency Stop remains persistent and blocks protected routes and cancels supported task work.
- API binding remains loopback-only; desktop sessions use the per-launch bearer token.
- Memory and task-history persistence remain opt-in.

## Validation

New policy tests cover:
- caller-understated risk for a medium-risk operation;
- mandatory confirmation for medium-risk operations even if a grant omits it;
- default denial for unknown capability/operation pairs;
- high-risk denial; and
- existing exact-scope, expiry, timezone, and confirmation checks.

The branch's GitHub Actions run is the required validation gate. A passing hosted CI run does not prove acceptance on the physical MSI laptop.

## Explicit limitations and follow-on work

1. `/v1/policy/evaluate` is an evaluation/preview endpoint. It accepts a grant-shaped object in the request and does not establish a trusted server-side grant registry. Its positive result must never be used as an execution credential.
2. There is no general tool executor in this stage. No arbitrary file operations, shell, or general UI automation are enabled.
3. Grant issuance, revocation, identity binding, and one-use approval tokens must be implemented before any new consequential executor is connected.
4. SQLite memory and task payloads are still plaintext at rest. Keep sensitive persistence disabled until authenticated encryption and safe migration are implemented and validated.
5. Emergency Stop cannot forcibly terminate an already-running Ollama inference or undo an application already launched.
6. Same-user malware/process inspection remains outside the protection offered by the loopback bearer token.
7. Physical MSI laptop validation remains pending.

## Completion decision

Stage C's security/autonomy hardening scope is complete when the policy catalogue change and tests pass in Linux and Windows CI, alongside dependency audit and full-history secret scan. This stage deliberately increases policy correctness without expanding operating-system execution authority.
