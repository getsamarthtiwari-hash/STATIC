# Phase 11.2 — reliable push-to-talk controls

This phase improves the reliability of explicit microphone capture in the Windows desktop UI.

## Included

- Releasing the mouse button anywhere in the application ends an active push-to-talk capture, not only when the pointer is still over the microphone button.
- Pressing **Esc** cancels an active capture/session and discards the pending audio.
- The UI explains both release-anywhere and Escape behavior.
- Releasing when no capture is active and pressing Escape while idle are safe no-ops.
- If cancellation happens while the local voice session is still starting, a late session response is immediately stopped rather than starting microphone capture.
- Cancellation is reflected consistently in both the voice state and status indicators.
- No always-on listening, wake-word detection, background recording, or automatic transcript submission is introduced.

## Safety and privacy

Microphone capture remains active only during an explicit hold-to-talk gesture. Audio is bounded by the existing capture duration and payload limits. Cancelling stops the active capture and asks the local voice service to close its session; the resulting transcript is not sent to chat.
