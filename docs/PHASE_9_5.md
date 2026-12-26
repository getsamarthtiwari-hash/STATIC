# Phase 9.5 — live chat context integration

**Target release:** STATIC 1.1  
**Dependencies:** Phases 9.1–9.4  
**Status:** Implementation in progress; CI and target-device validation pending.

## Scope

- Applies the reported context window to actual `/v1/chat` and `/v1/assistant/respond` requests through the coordinator.
- Reserves output and system-prompt allowances before sending a request.
- Keeps the newest contiguous message suffix; never edits or truncates individual messages.
- Returns context accounting with the assistant response, including kept indices and the number of older messages omitted from this inference request.
- Preserves the original submitted conversation in opt-in conversation persistence; budgeting changes only the messages sent to inference.
- Rejects chat when the provider does not report a valid context window or when the latest user message cannot fit.
- Caches provider capability metadata for the process lifetime and clears the cache when model selection changes.

## Transparency and safety

- The byte-based estimate remains explicitly approximate, not tokenizer-exact.
- STATIC does not silently claim the entire history was considered: response metadata reports the exact kept indices and dropped-message count.
- No cloud fallback, automatic model switch, message rewrite, or summarization is performed.
- Unknown context metadata fails closed instead of guessing.
- Full conversation persistence remains opt-in and stores the original submitted messages, not a shortened inference copy.

## Validation still required

- Linux and Windows CI on the exact PR head.
- Manual Ollama metadata/context behavior validation on the target laptop.
- Desktop UI displays a clear notice when older messages are omitted from the inference request; the original chat history remains in the conversation.
