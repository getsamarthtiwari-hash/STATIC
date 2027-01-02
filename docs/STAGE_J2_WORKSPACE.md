# Stage J.2 / J.6 — bounded workspace operations

## Implemented scope

The optional local workspace exposes bounded list, read, and text-search operations, plus preview/confirm flows for creating new UTF-8 text files and editing an existing UTF-8 text file.

- Workspace access is disabled by default. Enable it explicitly with `STATIC_WORKSPACE_ENABLED=true`.
- The default workspace root is the per-user STATIC data directory's `workspace` subdirectory; set `STATIC_WORKSPACE_ROOT` only when selecting another dedicated directory.
- Each file read or write is limited to 256 KiB by default.
- Listing walks incrementally, stops at its result limit, and skips symlinks.
- Text search is case-insensitive and bounded to at most 200 listed files, 2 MiB of scanned content, 100 matches, and 240 characters per excerpt.
- Search ignores non-UTF-8 files and files exceeding the per-file read limit.
- New-file creation requires a short-lived, cryptographically random, one-use preview token. It refuses an existing destination.
- Editing requires the caller to supply the SHA-256 of the exact current file content. The preview response includes both the original and proposed UTF-8 text so the caller can inspect the complete change before confirmation. Preview verifies the hash and execution checks it again before publication.
- Editing also requires a short-lived, one-use preview token. No change is made during preview.
- Traversal, drive-qualified paths, and symbolic links are rejected.
- Emergency Stop clears pending create/edit tokens and blocks workspace routes until explicit resume.

## API surface

- `GET /v1/workspace/status`
- `GET /v1/workspace/files?limit=100`
- `POST /v1/workspace/read`
- `POST /v1/workspace/search`
- `POST /v1/workspace/preview-create`
- `POST /v1/workspace/execute-create`
- `POST /v1/workspace/preview-edit`
- `POST /v1/workspace/execute-edit`

All routes remain protected by the desktop API's per-launch session authentication.

## Safety and concurrency limits

Editing is deliberately limited to existing UTF-8 text files within the configured workspace. It does not edit files outside that root, delete, rename, move, execute scripts, launch processes, or install packages. Existing-file editing is a new explicit capability and must not be confused with unrestricted file-system access.

The expected-content hash detects stale previews and ordinary concurrent edits. Workspace writes and Emergency Stop token invalidation are serialized inside the controller, so an Emergency Stop response does not race past a write already inside its publication section; a write already in progress may finish before the stop response is returned. Publication is atomic, but Python's portable filesystem APIs do not provide a cross-platform compare-and-swap operation for arbitrary files. A separate process could still change a file in the narrow interval between the final hash check and replacement. Therefore this is not a claim of complete protection against hostile concurrent filesystem races; users should avoid editing the same file simultaneously in another application.

Stage J.9 adds a narrow deterministic natural-language command route for list, search, read, create-preview, and edit-preview operations. It is not connected to model-generated task plans or the desktop UI. A model response cannot approve or execute an edit by itself.

## Validation

Tests cover bounded case-insensitive search, invalid search bounds, preview-before-write, one-use tokens, create refusal on existing files, expected-hash validation, stale-content refusal, binary-file rejection, traversal rejection, expiry, Emergency Stop invalidation, and HTTP API search/edit flows. GitHub Actions run 53173550902 passed all four jobs on the final implementation head: Linux 335 passed and 1 Windows-only skip; Windows 336 passed; dependency audit passed; complete-history secret scan passed. Ruff lint and format checks passed on both platforms. Ruff lint and format checks passed on both platforms. MSI hardware acceptance remains outstanding.
