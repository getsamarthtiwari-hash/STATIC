# Phase 4 — Research and Multi-Agent System

## Delivered
- Web Hunter with an optional DuckDuckGo HTML search adapter. External web search is disabled by default and only enabled with explicit configuration.
- File Hunter searches only configured local roots, with a text-extension allowlist, symlink and Windows reparse-point/junction filtering, bounded depth, file count, per-file size, and aggregate bytes.
- Specialist agents for web research and local file search.
- Agent Manager runs only requested, configured agents with concurrency and per-agent timeout bounds.
- Research responses preserve source title, URI, type, snippet, and retrieval timestamp.
- API endpoints: GET /v1/agents and POST /v1/research.
- Agent failures are isolated and reported as status values rather than exposing internal exception details.

## Configuration
External web search remains off unless explicitly enabled:

```dotenv
STATIC_RESEARCH_WEB_ENABLED=false
STATIC_RESEARCH_TIMEOUT_SECONDS=15
# Optional; semicolon-separated local folders to search, for example:
# STATIC_FILE_SEARCH_ROOTS=C:\Users\You\Documents;D:\ProjectNotes
STATIC_FILE_SEARCH_ROOTS=
```

When web search is enabled, queries are sent to DuckDuckGo over HTTPS. Search results are untrusted references; STATIC does not automatically fetch result pages. Keep this setting off if no external network requests are desired.

File roots must be directories the user intentionally authorizes. Search is read-only and only indexes matching text lines in allowlisted extensions. It does not read arbitrary paths supplied by the request. Do not configure broad roots such as an entire drive or a Windows profile root unless that scope is intentional.

## API
- GET /v1/agents — list configured agents and feature availability.
- POST /v1/research — run requested web and/or local-file search.

Example request:

```json
{
  "query": "STATIC local-first architecture",
  "include_web": true,
  "include_files": true,
  "max_results": 5
}
```

The response contains per-agent status and a flat source list. Local file URIs are opaque root-relative identifiers; the service does not expose a file-open or file-execution endpoint.

## Trust and safety boundaries
- Web search results and local file contents are untrusted data. They may contain prompt injection, malicious instructions, misleading claims, or secrets.
- Phase 4 agents only gather evidence. They have no model tool-calling, shell, file-write, desktop-control, or policy-bypass interface.
- The search backend contacts one fixed search host, does not follow redirects, and returns only validated HTTPS public result URLs.
- File search is restricted to explicit roots and bounded text-file reads.
- Agent concurrency, result counts, file traversal, payload sizes, and execution time are bounded.
- Agent outputs preserve provenance; citations are not proof of correctness. Verify important claims against the original source.

## Explicit limitations
No autonomous browser/page crawling, arbitrary URL fetching, PDF/Office parsing, embeddings, vector database, automatic source trust scoring, background research, or multi-step task execution. Windows junction/reparse-point entries are pruned during traversal. A full filesystem race/TOCTOU threat-model review and target-Windows validation remain outstanding. The current research adapter is a lightweight search-results collector, not a full browser.

## Validation
GitHub Actions CI passed on commit `7fbcaa9ccdeb449c186a5582fe49adb646b379e8`: lint passed, formatting passed, **62 automated tests passed**, and total coverage was **87%**. Tests cover source URL filtering, mock web search, allowlisted local text search, symlink/reparse-point handling, agent selection, timeouts, disabled-agent reporting, and API behavior. Target Windows validation remains deferred until all eight phases are implemented.
