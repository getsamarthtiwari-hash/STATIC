# Stage J.8 — Natural-language preview for bounded desktop launches

## Implemented

- Adds `POST /v1/assistant/action-preview` for explicit natural-language `open`, `launch`, or `start` requests.
- Uses the deterministic request interpreter to extract exactly one named application.
- Maps only seven native Windows targets to the existing fixed desktop allowlist: Notepad, Calculator, Paint, File Explorer, Task Manager, Snipping Tool, and Control Panel.
- Returns the existing short-lived, one-use safe-action preview; it never launches the application.
- The normal `/v1/actions/execute` endpoint remains a separate confirmation-gated step.
- Unsupported applications, ambiguous multiple targets, non-launch phrasing, unresolved requests, and compound instructions are rejected.

## Safety boundaries

- The language interpreter is not an authority source and cannot grant permission.
- The route creates no persistent grant and accepts no executable, arguments, scripts, file paths, or caller-defined command.
- A preview is not execution. User confirmation and the separate execution endpoint are still required.
- Emergency Stop blocks the preview route and the safe-action executor.
- This increment does not provide general natural-language desktop automation or keyboard/mouse control.

## Validation

Tests cover a valid Notepad preview with no launch, rejection of unsupported Excel, multiple app targets, and compound instructions. CI evidence will be recorded after workflows complete.

## Remaining acceptance

The Windows application launch itself, UI presentation, MSI installer, and physical-device acceptance still require Windows testing.
