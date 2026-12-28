# Stage F — Windows integration and practical workflows

## Scope

This milestone closes the Windows integration acceptance gap around the existing, deliberately narrow Windows capabilities. It validates the end-to-end API boundary rather than expanding STATIC into unrestricted desktop automation.

### Existing Windows capabilities carried forward

- **Allowlisted application launch:** Calculator, Notepad, Paint, File Explorer, Task Manager, Snipping Tool, and Control Panel. Application IDs and executable names are fixed in application code; callers cannot provide a path, command, arguments, or shell expression.
- **Preview and one-use confirmation:** STATIC first creates a short-lived random preview token. Launch occurs only when the desktop client explicitly confirms and submits that token. Tokens expire and cannot be replayed.
- **Read-only desktop awareness:** a user-triggered snapshot of bounded visible-window title/class metadata. It is disabled unless configured, is not automatic, and is not persisted.
- **Read-only system diagnostics:** bounded CPU, memory, system-drive and optional NVIDIA telemetry. No shell is used for the GPU query.
- **Emergency Stop integration:** the persistent safety latch blocks protected desktop endpoints, cancels supported task work, invalidates pending launch previews, and requires explicit confirmation to re-arm. Re-arming does not revive an old preview token.
- **Desktop UI integration:** the desktop UI obtains the enabled allowlist from the API, requests a preview, presents a confirmation dialog, and only then submits the one-use token.

### New Stage F work

Added API-level integration tests that exercise the desktop path through FastAPI:
1. Desktop status advertises the available allowlist and confirms that user confirmation is required.
2. Preview returns a token but does not launch an application.
3. A confirmed token launches only its fixed allowlisted executable with shell disabled.
4. Replaying a token is rejected.
5. Emergency Stop blocks a pending launch; after explicit re-arm, the old token remains invalid.

These tests complement existing controller-level tests for disabled-by-default behavior, unknown application rejection, expiry, fixed executable mapping, shell-free launch, and stop invalidation.

## Security boundaries

- This milestone does not add arbitrary shell, PowerShell, Python, command-line, file-write, registry, process termination, keyboard/mouse injection, or hidden monitoring.
- Visible-window inspection can expose private titles, so it remains explicit, bounded, read-only and non-persistent.
- Launching an application is a real OS side effect and therefore remains preview/confirmation gated.
- The model cannot issue preview tokens or authorize desktop operations.
- Emergency Stop prevents new supported operations but cannot close an application already launched.
- The API remains loopback-only; same-user malware/process inspection and local API authentication limitations remain documented.
- Target MSI laptop acceptance is still required. Hosted Windows CI is not a substitute for testing actual display scaling, installed applications, drivers, hardware, and installer lifecycle.

## Relationship to the earlier Stage F production-readiness milestone

The repository already contains docs/STAGE_F.md, which records the earlier configuration-hardening, dependency-audit, and release-readiness work. This document records the separate Windows-integration acceptance extension in the post-Stage-E capability sequence; it does not rewrite or misrepresent that earlier milestone.

## Validation gate

The Linux and Windows CI jobs must pass lint, formatting, automated tests, and desktop import smoke. Dependency audit and full-history secret scan must also pass. The Windows package/installer workflow and actual MSI acceptance remain separate release checks.
