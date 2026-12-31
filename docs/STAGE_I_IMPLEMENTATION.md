# Stage I implementation — encrypted local storage

## Implemented in this increment

- AES-256-GCM authenticated payload encryption with fresh 96-bit nonces.
- Windows current-user DPAPI protection for a randomly generated 256-bit per-install key.
- Associated data binds every encrypted field to its store, schema version, record identity, and field identity.
- Task-history payload encryption when an encrypted codec is supplied.
- Memory title/content/tags and conversation title/messages encryption when an encrypted codec is supplied.
- Application wiring: `STATIC_STORAGE_ENCRYPTION_ENABLED=true` creates one DPAPI-backed codec and supplies it to enabled memory and task-history stores.
- Encrypted databases are checked at startup; wrong keys, corrupt ciphertext, or legacy plaintext rows fail closed.
- Search over encrypted memory is performed after decryption in process; SQLite does not receive plaintext search terms.

## Configuration

On Windows, set:

```ini
STATIC_STORAGE_ENCRYPTION_ENABLED=true
```

The protected key envelope defaults to `%LOCALAPPDATA%\\STATIC\\storage-key.json`. The memory and task-history stores remain opt-in independently:

```ini
STATIC_MEMORY_ENABLED=true
STATIC_TASK_HISTORY_ENABLED=true
```

Encryption is currently opt-in to avoid silently changing existing user databases. When enabled, Windows DPAPI is required. On non-Windows platforms, key-provider initialization fails rather than falling back to plaintext.

## Migration and recovery boundary

There is no automatic conversion of legacy plaintext databases. If encryption is enabled against a database containing legacy plaintext rows, startup fails closed and preserves the original database. The separate draft follow-up, PR #42, adds a non-destructive migration utility that requires explicit confirmation, copies rather than modifies the source, verifies encrypted records, refuses to overwrite an existing destination, and prints the matching database-path setting to update. Its implementation head passed the recorded Linux tests, Windows tests/smoke, dependency audit, and secret scan; a new CI run is required after this branch-history reconciliation. The utility is not wired into a user-facing workflow and has not been tested on the target MSI device. Do not use it for an existing installation until the refreshed CI checks and target-device testing pass. Keep the original database as a protected backup until the migrated store has been verified. Encrypted backup/restore and key rotation remain outstanding.

The key envelope is tied to the Windows user profile. Losing the profile/key envelope can make encrypted records unrecoverable. Back up only through a future encrypted backup workflow; copying the database without its protected key is not a recovery plan.

## Validation still required

- GitHub Actions passed on the exact implementation head `0f30fb6028a2b8444bae762c8838633e78590507` (push run `52340031178` and pull-request run `52340034363`): Linux tests, Windows smoke/tests, dependency audit, and secret scan all completed successfully. This validates the CI environment, not target-device acceptance.
- Real DPAPI integration test and app startup/stop checks on the target Windows MSI device.
- Migration, encrypted backup/export, restore, deletion semantics, and key rotation.
- Review of SQLite WAL/SHM lifecycle and Windows file ACLs.
- Installer lifecycle acceptance and a full security review.

This is meaningful encrypted-storage integration, but Stage I is not complete or release-ready until these gates pass.

## Explicit migration command (draft)

After installing the updated package on Windows, the migration utility can create a new encrypted copy. First stop STATIC so the database is not being changed while migrating. Example for saved memory:

```powershell
static-storage-migrate --store memory --source "$env:LOCALAPPDATA\\STATIC\\static_memory.db" --destination "$env:LOCALAPPDATA\\STATIC\\static_memory.encrypted.db" --confirm-migration
```

For task history, use `--store tasks` and the task database paths. The command does not change `.env`, does not remove the source, and does not overwrite a destination. After a successful copy, update the corresponding `STATIC_MEMORY_DB_PATH` or `STATIC_TASK_HISTORY_DB_PATH` setting to the destination, then enable encryption. Do not delete the source until the encrypted store is confirmed to open and its records have been checked. The command currently depends on the Windows user's DPAPI key and is not a backup/restore or key-rotation feature.
