# Stage J.2 — bounded workspace file creation

## Implemented scope

The optional local workspace exposes bounded list/read operations and a preview/confirm path for creating new UTF-8 text files.

- Workspace access is disabled by default. Enable it explicitly with `STATIC_WORKSPACE_ENABLED=true`.
- The default workspace root is the per-user STATIC data directory's `workspace` subdirectory; set `STATIC_WORKSPACE_ROOT` only when selecting another dedicated directory. Leave it unset to keep the safe default.
- File creation is limited to 256 KiB of UTF-8 text per file.
- A preview returns a cryptographically random, short-lived, one-use confirmation token.
- No file is created during preview. Execution consumes the token and refuses an existing destination.
- Paths must be relative and remain under the configured root. Traversal, drive-qualified paths and symbolic links are rejected.
- Workspace listing walks incrementally and stops when its requested result limit is reached; it does not sort or materialize the entire tree first. Listing order is filesystem-dependent.
- Writes use a temporary file and exclusive publication; existing files are never overwritten.
- Emergency Stop clears pending workspace tokens and blocks workspace routes until explicit resume.

## Deliberate exclusions

This increment does not edit, overwrite, rename, move, or delete existing files. It does not execute scripts, launch processes, install packages, or expose arbitrary host paths. The workspace API is not yet connected to the natural-language planner or desktop UI.

## API surface

- `GET /v1/workspace/status`
- `GET /v1/workspace/files`
- `POST /v1/workspace/read`
- `POST /v1/workspace/preview-create`
- `POST /v1/workspace/execute-create`

The application API's per-launch session authentication still applies to these routes.

## Validation and remaining acceptance

Automated tests cover opt-in, preview-before-write, one-use tokens, overwrite refusal, traversal rejection, destination races, expiry, bounded read/list, incremental listing without full-tree materialization, and Emergency Stop invalidation. GitHub Actions passed on commit `3f573fc2128f92b89b11fd169763271a7d549507`: Linux tests (327 passed, 1 skipped), Windows automated tests and desktop import smoke check, dependency audit, and secret scan. The target MSI still needs workspace path/configuration, permissions, restart, and Emergency Stop acceptance.

A working workspace API is a bounded capability increment, not general natural-language execution or full Windows automation.
