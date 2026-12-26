# Stage B.3 — opt-in task history and restart recovery

## Persistence model

- Task history persistence is disabled by default and enabled only with `STATIC_TASK_HISTORY_ENABLED=true`.
- When enabled, task plans, step states, timestamps, outputs, proposals, and checkpoints are stored in a separate SQLite database under the per-user STATIC data directory by default.
- The store is bounded (100 tasks by default) and records each state transition/checkpoint.
- The task API provides `DELETE /v1/tasks` to clear all task history explicitly.
- Task history is separate from conversational memory. Enabling task history does not enable conversation memory.

## Recovery behavior

- Completed tasks and approval-paused tasks survive application restarts.
- A task found in the running state is recovered to planned. Its in-flight non-executing specialist step is reset to pending and can be retried by an explicit user request.
- Completed earlier steps remain completed and are not repeated.
- STATIC never automatically resumes a task on startup.
- If persistent storage cannot be written, the engine refuses to continue the task rather than proceeding without a saved checkpoint.

## Privacy and safety

Task records can contain user queries, local file-search snippets, research metadata, and local-model coding proposals. Persistence is therefore opt-in. SQLite is not encrypted at rest; use the Windows account and device encryption controls appropriate for the device. The API remains loopback-only.

All registered specialists remain non-executing. Restart recovery can retry only read-only research or proposal generation; it cannot replay a desktop action, shell command, file write, or other operating-system side effect.
