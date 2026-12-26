# Stage B.1 — specialist task orchestration

## Delivered foundation

- A typed task plan supports up to 12 ordered steps, bounded queries, unique step IDs, and dependencies on earlier steps only. This prevents cycles and forward-reference ambiguity.
- The task engine delegates only to registered specialist agents. It has no shell, Python, arbitrary filesystem-write, desktop-control, or model-tool execution path.
- Each completed step records its output and a checkpoint. Failed steps stop the plan; completed steps are not repeated when a paused task resumes.
- A step marked `requires_approval` pauses before agent invocation. It resumes only after an explicit approval call.
- Cancellation marks unstarted work skipped. Terminal tasks cannot be restarted or cancelled.
- Task history is held in a bounded in-memory ledger (default API instance lifetime); it is not durable across application restarts in this first increment.

## Trust and safety

Agent outputs, web results, and local-file results are untrusted evidence. The engine does not convert their contents into instructions or permissions. Approval is a workflow checkpoint, not a grant of operating-system authority. The currently registered research and file agents remain read-only.

## Next Stage B increments

1. Add API lifecycle endpoints and Emergency Stop integration.
2. Add durable, privacy-aware task metadata/history and restart recovery.
3. Add planning and coding specialists that produce proposals only.
4. Add coordinator delegation, progress events, and UI task visibility.
5. Add permission-scoped computer assistance only after the approval and audit model is independently tested.
