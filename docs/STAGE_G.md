# Stage G — local desktop API session hardening

## Objective

Reduce accidental access to the local assistant API by unrelated processes while preserving the single-process desktop architecture.

## Implemented in this stage

- The desktop launcher creates a fresh URL-safe random bearer token at startup.
- The token exists only in process memory and is passed directly to the desktop HTTP client.
- All `/v1/` API routes require the matching bearer token while the desktop launcher is active.
- The unauthenticated `/health` route remains available solely for launcher readiness checks.
- Production mode returns a fail-closed service error if a session token has not been initialized.
- The desktop client attaches the token to ordinary JSON requests and local speech playback requests.
- Tests cover missing tokens, accepted tokens, health-check availability, production fail-closed behavior, and client token transport.

## Explicit limitations

This is a local single-user session boundary, not a complete host security boundary. A malicious process running as the same Windows user may still inspect process memory or interfere with the desktop process. API-only development mode remains unauthenticated for developer tooling and must remain bound to loopback. The API is not approved for LAN or public exposure.

The bearer token is not written to disk, environment files, logs, or exported conversation data. It is not a user password and does not replace Windows account security.

## Acceptance gate

- [ ] Linux CI tests and lint pass.
- [ ] Windows CI tests and desktop import smoke pass.
- [ ] Dependency audit passes.
- [ ] Full-history secret scan passes.
- [ ] Target MSI laptop startup and feature regression acceptance.
- [ ] Independent security review before production/network exposure.

This stage does not encrypt SQLite, sign the installer, implement multi-user authentication, or claim target-device acceptance.
