# Stage I implementation — cryptographic foundation

This increment adds a tested AES-256-GCM payload codec and a Windows current-user DPAPI key-envelope provider.

Implemented:
- Cryptographically random 256-bit per-install key creation.
- DPAPI protection with STATIC-specific optional entropy; key envelope creation is exclusive and race-safe.
- AES-256-GCM authenticated encryption with fresh 96-bit nonces.
- Associated data binds ciphertext to store name, schema version, and record identity.
- Invalid key envelope, unsupported version, wrong key, tampering, and authentication errors fail closed.
- Unit tests cover round-trip, nonce freshness, record/store/schema binding, tampering, and invalid key length.

Not yet implemented:
- Memory/conversation/task-store integration; existing SQLite stores still write plaintext.
- Explicit consent and crash-safe migration of existing databases.
- Encrypted export/backup workflow and deletion semantics.
- Windows MSI/DPAPI acceptance on the target device.

Therefore this is a cryptographic foundation, not completion of Stage I and not a claim that existing user data is encrypted. The new dependency is the maintained `cryptography` package. Never silently fall back to plaintext.
