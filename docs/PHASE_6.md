# Phase 6 — Windows Desktop Integration

## Delivered
- Optional desktop controller, disabled by default.
- Fixed allowlist: Calculator, Notepad, Paint, File Explorer, Task Manager, Snipping Tool, and Control Panel.
- Two-step API: create a short-lived preview, then explicitly confirm by submitting its one-use token.
- Preview tokens expire after 30 seconds and are single-use. Pending previews are bounded.
- Windows-only execution; non-Windows hosts fail closed.
- Every launch uses one fixed executable name with `shell=False`; caller-supplied arguments and arbitrary commands are not accepted.

## API
- GET /v1/desktop/status
- POST /v1/desktop/preview with an allowlisted app_id
- POST /v1/desktop/execute with the preview token

Set STATIC_DESKTOP_ENABLED=true to enable. The user must still explicitly confirm each launch. The model has no desktop tool interface and cannot create or consume confirmation tokens.

## Limits
This phase does not provide general shell access, arbitrary process launch, script execution, keystroke injection, unattended automation, or filesystem writes. Window awareness is delivered separately in [Stage C](STAGE_C.md). Localhost API access is not a substitute for an authenticated multi-user deployment.
