# Phase 12.2 — confirmed minimize and restore

Phase 12.2 extends the user-triggered Windows window picker with two reversible window-state actions.

## User flow

1. The user opens **Windows** and selects a visible window.
2. The user chooses **Minimize** or **Restore**.
3. STATIC displays a preview naming the selected window and requested action.
4. The action runs only after the user confirms.

## Safety boundaries

- Both actions are user-triggered and require a separate confirmation.
- Each preview token is short-lived and single-use.
- Before execution, STATIC verifies the window handle, visibility, and original process identity.
- The only supported state changes are minimize and restore.
- STATIC does not close windows, send keystrokes, click controls, inspect window contents, or run commands.
- Emergency Stop blocks both preview and execution endpoints and clears outstanding tokens.
- Window titles are not written to the activity log.

## Limitations

Windows may refuse a state change or the window may disappear before confirmation. STATIC reports the failure and does not attempt a fallback action.
