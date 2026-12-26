# Phase 10.3 — user-triggered screenshot capture

Phase 10.3 adds an explicit primary-display capture workflow to the Windows desktop console.

## User flow

1. The user presses **Capture screen**.
2. STATIC captures the primary display once, synchronously in response to that click.
3. A preview window shows the captured image and its normalized dimensions.
4. The user may cancel or explicitly attach the screenshot.
5. The screenshot is sent to the selected local vision model only when the user subsequently writes a question and presses **Send**.

The preview window is non-modal so the user can still reach Emergency Stop. Activating Emergency Stop closes the preview and discards any image attachment.

## Limits and privacy

- No background capture, polling, monitoring, scheduled screenshots, or automatic submission.
- Captures the primary display only; it does not capture all monitors.
- Re-encodes the image in memory as JPEG, removing source metadata.
- Limits the normalized image to 2048 pixels on its longest side, 4 megapixels, and 10 MiB.
- No screenshot file is written to disk by this feature.
- Previewing or attaching does not submit the image; submission occurs only with the user's separate Send action.
- The existing Phase 10.2 vision path enforces local Ollama model selection and capability checks, with no cloud fallback.
- Emergency Stop blocks new protected requests and clears pending screenshot state.

## Validation

Automated tests cover primary-display-only capture, dimension/pixel/byte bounds, metadata-stripping re-encoding, and capture failures. The desktop UI continues to use the shared local vision submission path.

## Not included

OCR, PDF/document extraction, multi-display capture, continuous screen observation, and automatic screenshot interpretation are not part of this phase.
