# Stage J.9 — natural-language workspace previews

## Implemented scope

Adds a deliberately small, deterministic command grammar over STATIC's opt-in workspace API:

- `list workspace files` — bounded listing.
- `search workspace for <text>` — bounded, case-insensitive search.
- `read workspace file <relative-path>` — bounded UTF-8 text read.
- `create workspace file <relative-path>` — preview only; proposed UTF-8 content is supplied separately.
- `edit workspace file <relative-path>` — preview only; proposed content and the current file SHA-256 are supplied separately.

The route is `POST /v1/workspace/assistant-preview`. It returns a clear operation label and explicit `preview_only`, `execution_started`, and `permission_granted` flags. Create/edit responses return the existing short-lived one-use preview token and the matching confirmation endpoint. The user must separately call `/v1/workspace/execute-create` or `/v1/workspace/execute-edit` with the token.

## Safety

- Workspace remains disabled by default and restricted to its configured root.
- Commands use exact deterministic prefixes; the local model is not involved and cannot grant permission.
- The natural-language route does not execute writes. Creation/editing remain separate preview and confirmation steps.
- Existing file edits require a current SHA-256 and recheck it before publication.
- Preview tokens are now bound to their operation type; a create token cannot be submitted to the edit route or vice versa.
- Existing file size, path, symlink, search, and Emergency Stop constraints remain in force.
- This increment does not add delete, move, rename, arbitrary host-file access, shell, scripts, or general desktop automation.

## Validation

New tests cover natural-language search/read, edit preview without mutation, explicit confirmed edit, compound command rejection, and create/edit token type separation. Linux and Windows CI must pass before this increment is considered automated-validation complete. MSI hardware acceptance remains separate.
