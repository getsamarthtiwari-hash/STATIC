# Stage E — Premium desktop experience

## E.1: Conversation controls

The desktop chat now includes three explicit conversation actions:

- **New chat** clears the current on-screen transcript and starts a fresh session. It asks for confirmation when the current transcript is non-empty. Previously saved conversations remain in local memory.
- **Regenerate reply** requests a fresh answer to the latest text-only user turn. It does not duplicate the user message. The previous assistant answer is retained if the new request fails or is cancelled.
- **Export chat** saves the current in-memory transcript as Markdown or plain-text-compatible Markdown. The user chooses the destination; the export is not sent to a service.

Keyboard shortcuts:
- `Ctrl+N`: new chat (confirmation required for a non-empty transcript)
- `Ctrl+R`: regenerate the last text reply
- `Ctrl+E`: export the current transcript

Regeneration is unavailable after an image turn because the original image is intentionally not retained in the conversation history. A saved conversation loaded from local memory can be regenerated as a text conversation.

## Privacy and safety

- No conversation is saved automatically by these controls.
- Existing explicit local-memory opt-in remains unchanged.
- New chat does not delete saved conversations.
- Export writes only to a destination explicitly selected by the user.
- Regeneration uses the currently selected local assistant endpoint and existing safety state.
- Emergency Stop continues to disable protected actions.
- No wake word, always-on microphone, cloud speech, or automatic action execution is introduced.

## Validation

Pure helper tests cover regeneration eligibility, image-turn exclusion, message order and Markdown transcript export. The Windows desktop UI still requires manual interaction testing on the target laptop for layout, dialogs, shortcuts and file-save behavior.
