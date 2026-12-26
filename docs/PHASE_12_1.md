# Phase 12.1 — user-confirmed window focus

Phase 12.1 adds a narrow Windows desktop interaction: discover visible top-level window titles on demand and bring one selected window to the foreground after explicit confirmation.

## User flow

1. The user clicks **Windows** in the desktop console.
2. STATIC requests a one-time snapshot of visible titled windows.
3. The user selects one item and clicks **Preview focus**.
4. STATIC displays a confirmation containing the selected window title.
5. Only after the user confirms does STATIC ask Windows to focus that window.

## Safety boundaries

- Discovery is user-triggered; there is no background polling or window monitoring.
- STATIC reads window titles only. It does not read text, controls, page contents, screenshots, or process command lines.
- The API does not return raw Windows handles. It issues short-lived opaque selection tokens.
- Both the selection and focus preview are single-use and expire after the existing preview TTL.
- Focus revalidates that the selected window still exists and is visible.
- The only action is foreground focus. STATIC does not send keystrokes, click controls, close windows, minimize windows, or execute commands.
- Window titles are not written to the activity log.
- Emergency Stop blocks listing and focus endpoints and clears outstanding tokens.

## Platform and limitations

This feature is Windows-only and relies on Windows foreground-window rules. Windows may refuse to focus a window; STATIC reports that result without attempting alternate input or bypass methods.

## Validation

Automated tests cover token expiry, single-use confirmation, emergency-stop invalidation, API blocking, and non-Windows behavior.
