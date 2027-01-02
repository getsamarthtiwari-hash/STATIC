# Stage J.11 — read-to-edit workspace assistance

## Implemented scope

- Workspace text reads now include the SHA-256 digest of the exact UTF-8 bytes returned.
- The desktop Workspace panel recognizes a successful read response and prepares a hash-checked edit by filling:
  - the exact case-preserving relative path in the edit command;
  - the current file contents in the proposed-content editor;
  - the SHA-256 value in the expected-hash field.
- The user can revise the proposed content, request a fresh preview, inspect the before/after content, and separately confirm the one-use token.

## Safety

- Reading does not grant write permission.
- The read hash is an expected-state check, not an authorization token.
- A stale file is rejected by the existing edit-preview and execute-time hash checks.
- Existing root confinement, traversal/symlink protections, size bounds, token expiry, operation-type binding, and Emergency Stop remain authoritative.
- No automatic save occurs after reading or editing the text field.

## Validation

Tests assert the read response includes the exact SHA-256 and that the UI fills the edit command, content and hash while leaving confirmation disabled. CI evidence is recorded on the Stage J.11 draft PR after Windows and Linux checks complete.
