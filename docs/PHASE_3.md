# Phase 3 — Memory and Personalization

## Delivered scope
- Opt-in SQLite storage for user-authored memory notes and explicitly saved conversations.
- Memory creation, bounded search/list, individual deletion, bulk memory deletion, and JSON export.
- Conversation save/upsert, list, retrieve, individual deletion, and bulk deletion.
- Strict input validation, parameterized SQL, bounded payloads, and stable UTC timestamps.
- No automatic conversation capture and no automatic promotion of model responses into memory.
- Memory is disabled by default and is activated only with STATIC_MEMORY_ENABLED=true followed by an application restart.

## Configuration
Add these settings to .env:

```dotenv
STATIC_MEMORY_ENABLED=true
STATIC_MEMORY_DB_PATH=data/static_memory.db
```

Keep the database on a local disk in a user-controlled directory. The database file is created with restrictive POSIX permissions where supported; on Windows, access is governed by the parent directory's Windows ACL. SQLite data is not encrypted at rest by this implementation. Use Windows device encryption and protect the account that owns the data directory. Do not place the database in a shared or synchronized folder unless that is an intentional choice.

## API
- POST /v1/memory — create a user-authored note.
- PUT /v1/memory/{id} — replace a note's title, content, and tags.
- GET /v1/memory?query=...&limit=50 — search or list notes.
- DELETE /v1/memory/{id} — delete one note.
- DELETE /v1/memory — delete all notes.
- GET /v1/memory/export — export notes and saved conversations as JSON.
- POST /v1/conversations — explicitly save or replace a conversation session.
- GET /v1/conversations — list saved sessions.
- GET /v1/conversations/{session_id} — retrieve a saved session.
- DELETE /v1/conversations/{session_id} — delete one session.
- DELETE /v1/conversations — delete all saved sessions.

All memory routes return HTTP 403 while memory is disabled. The API remains loopback-only. Do not expose it to a network.

## Privacy and trust boundaries
- Saving is an explicit API operation; chat requests are never persisted automatically.
- Only user/assistant roles are accepted in saved conversations; system/tool roles are rejected.
- Model output remains untrusted and is never silently written to durable memory.
- Search is a local SQLite text match, not semantic/vector retrieval.
- No automatic expiry or background retention policy is applied. Users control retention through deletion and export.
- Export contains personal content; store and share it carefully.
- SQLite is not encrypted at rest. Windows ACLs and device encryption are deployment protections, not app-level encryption.

## Validation
GitHub Actions CI passed on the final Phase 3 implementation: lint, formatting, and 51 automated tests passed with 88% total coverage. Tests cover storage round-trips, search, export, input validation, and deletion; API tests cover the disabled-by-default gate and enabled CRUD/export workflows. Target-device validation remains part of final integration after all phases are implemented.

## Explicit limitations
No embeddings, semantic retrieval, automatic profile inference, memory ranking, automatic summarization, cloud sync, or app-level encryption are included. Memory does not alter system prompts or grant capabilities. A future personalization layer must retrieve only user-approved records and must never treat retrieved text as policy or executable instructions.
