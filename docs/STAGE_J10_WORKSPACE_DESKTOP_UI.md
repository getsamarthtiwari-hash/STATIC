# Stage J.10 — desktop workspace interface

## Implemented scope

Adds a dedicated Workspace window to the STATIC desktop application. The panel provides:

- One-command input for the deterministic Stage J.9 grammar.
- A text editor for proposed create/edit content.
- An expected SHA-256 field for existing-file edits; reading a file returns its current SHA-256 and pre-fills the edit command, content, and hash fields.
- A preview result area that displays the API response, including the proposed edit and one-use token.
- A separate confirmation button for create/edit previews; confirmation uses only the matching workspace endpoint.
- Explicit confirmation prompt before a write request is submitted.

The desktop app refreshes `/v1/workspace/status`. The Workspace button remains discoverable when the capability is disabled so the panel can explain the local configuration needed to enable it. Preview is disabled until the API reports the workspace enabled.

## Safety

- Workspace remains disabled by default and confined to its configured root.
- Emergency Stop closes the workspace window, clears the pending preview in the UI, and disables workspace controls.
- No write occurs during preview. A separate confirmation prompt and one-use token are required.
- The UI only permits the two workspace confirmation endpoints; it cannot submit a workspace token to another action endpoint.
- The backend remains responsible for path/symlink/size/hash/token checks and final authorization.
- A successful API response is displayed as an operation result; the UI does not claim rollback or reversibility.
- No delete, move, rename, shell, script execution, or arbitrary host-file access.

## Validation

UI controller tests cover capability visibility under disabled/enabled safety states, preview request construction (including empty-file content), explicit confirmation, refusal when the user declines, and rejection of an unexpected confirmation endpoint. CI evidence is recorded in the PR after Linux and Windows workflows complete.


## Stage J.11 usability follow-up

Workspace reads now return the SHA-256 of the exact bytes read. The desktop panel uses that digest to prepare a hash-checked edit: after a successful read, it fills the edit command, proposed-content editor, and expected-hash field. The user can revise the content and still must request a fresh preview and separately confirm the write. A file changed after reading is rejected by the existing stale-hash check.
