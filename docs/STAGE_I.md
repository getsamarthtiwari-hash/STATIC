# Stage I — encrypted local data and protected key management

## Objective

Protect opt-in memory, saved conversations, and task history at rest on supported Windows installations without silently weakening existing privacy controls.

## Threat model and limits

- Protect database contents and exported key material from offline inspection by another local account or someone who obtains only the database files.
- Use a random per-install data-encryption key (DEK); never derive it from a username, machine name, hardware identifier, or hard-coded constant.
- On Windows, protect the DEK with the current Windows user's DPAPI using application-specific entropy. The protected key belongs in the STATIC user-data directory with restrictive ACLs.
- Authenticated encryption must detect modified, truncated, swapped, or corrupted records. Bind ciphertext to its store, schema version, and record identity using authenticated associated data.
- This does not protect against malware or a process already running as the same Windows user, memory inspection while STATIC is running, screenshots, or plaintext deliberately exported by the user.
- Never log keys, plaintext records, decrypted payloads, or cryptographic exception details that could reveal content.

## Storage design

1. Introduce a small storage-crypto boundary independent of UI, API, and model code.
2. Generate a cryptographically random 256-bit DEK once, protect it with Windows DPAPI, and load it only when an encrypted store is opened. Keep key bytes in memory only for the lifetime of the store.
3. Encrypt sensitive memory, conversation, and task payloads with an authenticated AEAD construction (AES-256-GCM or an equivalently reviewed standard). Generate a fresh nonce for every encryption. Reject invalid tags and unsupported format versions.
4. Keep only the minimum operational metadata in SQLite. Do not claim that metadata such as record counts, approximate timestamps, or access patterns is hidden unless it is encrypted too.
5. Do not silently fall back to plaintext if DPAPI, key loading, or decryption fails. Persistence must fail closed with a safe, actionable UI/API error.
6. Make encryption mandatory whenever memory or task-history persistence is enabled in a Windows desktop release. Development/test paths must use explicit test key providers and must not weaken production defaults.

## Existing-data migration

- Detect the current plaintext schema before opening it as encrypted storage.
- Require an explicit, clearly worded migration confirmation before converting existing user data.
- Create a recoverable migration checkpoint; never overwrite the only readable copy until the encrypted replacement has been fully written, authenticated, closed, and verified.
- Ensure SQLite WAL/SHM state is checkpointed and handled before migration or replacement.
- Make migration idempotent and crash-safe. On restart, detect incomplete migration state and offer safe recovery without automatically deleting source data.
- Do not silently import plaintext backups or exports into the encrypted store.
- Provide a documented recovery path. If the DPAPI-protected key is lost or the Windows user profile is unavailable, encrypted data is intentionally unrecoverable without a separately protected user-controlled recovery mechanism.

## Export, deletion, and backup

- Keep user-requested exports explicit. Warn that a normal JSON/Markdown export is plaintext and ask the user to choose its destination.
- Deletion must remove the logical record and document SQLite/WAL and backup limitations; do not promise forensic secure erasure on SSDs.
- Backups must remain encrypted and include the protected key envelope only where the user explicitly chooses a supported backup workflow. Never copy a raw DEK into a backup.
- Do not introduce cloud key escrow, telemetry, or automatic uploads.

## Acceptance gates

- Unit tests for key creation, DPAPI adapter behavior (mocked on non-Windows CI), AEAD round trips, nonce uniqueness, wrong-key rejection, tamper detection, record binding, and version handling.
- Memory and task-store tests prove plaintext payloads do not appear in database pages, WAL files, logs, or normal diagnostics.
- Migration tests cover success, cancellation, interrupted migration, restart recovery, duplicate execution, and preservation of the original source until verification.
- Verify fail-closed behavior for missing/corrupt key envelopes, DPAPI errors, invalid ciphertext, and unsupported schema versions.
- Linux and Windows CI pass lint, formatting, tests, dependency audit, and secret scanning.
- Target MSI Windows 11 acceptance verifies DPAPI-protected key creation, restart persistence, migration of representative existing memory/conversations/tasks, and recovery behavior.
- Update the security model and master capability catalogue. No stage is complete until target-device acceptance is recorded.

## Explicit non-goals

- No claim of protection from malware running as the same Windows user, administrator compromise, live-process memory access, or user-selected plaintext exports.
- No automatic deletion of the user's original plaintext database during an unverified migration.
- No passphrase prompt on every launch, cloud key management, or silent downgrade to plaintext.
