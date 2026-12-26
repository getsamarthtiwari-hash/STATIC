# Stage C — Windows desktop intelligence

## C.1: user-triggered window awareness

STATIC can take a one-time, read-only snapshot of visible, titled top-level Windows desktop windows when the user explicitly chooses **Inspect desktop**.

- Uses the Windows User32 API; no additional third-party package is required.
- Reports bounded window titles and window-class names, the foreground window title, and whether the list was truncated.
- Returns at most 30 windows; titles are capped at 160 characters and class names at 80.
- Does not read window contents, controls, keystrokes, clipboard, process command lines, or hidden windows.
- Does not capture screenshots, persist results, monitor continuously, or send metadata to a model or external service.
- The UI warns that window titles can contain private information and asks for confirmation before inspection.
- The feature is disabled by default and requires `STATIC_WINDOWS_INTELLIGENCE_ENABLED=true`.
- Emergency Stop blocks the inspection endpoint and closes any displayed inspection window.

API:
- `GET /v1/windows/status`
- `POST /v1/windows/inspect`

## C.2: expanded fixed Windows app catalog

The preview-and-confirm desktop controller now includes Calculator, Notepad, Paint, File Explorer, Task Manager, Snipping Tool, and Control Panel.

- Every application is selected by a fixed STATIC application ID.
- Launch uses one fixed executable name, `shell=False`, no caller-supplied arguments, a short-lived preview, and a one-use confirmation token.
- Unknown executables, shells, terminals, scripts, and arbitrary command arguments remain rejected.
- Desktop launching remains separately disabled by default with `STATIC_DESKTOP_ENABLED=false`.

## Trust and privacy boundaries

Window titles can contain personal or confidential information. Inspection is a user-triggered local operation, not a background feature. Results are displayed only in the desktop UI and are not saved to chat history, task history, or the activity log. Do not expose STATIC's unauthenticated API beyond loopback.

## Validation

Automated tests cover opt-in defaults, non-Windows behavior, bounded output, blank-title filtering, safe native-error handling, Emergency Stop blocking, and exact executable allowlisting. Actual enumeration and launch behavior still require validation on the target Windows laptop.
