# Stage J.4 — Execution planning and task-state visibility

## Purpose

Make a task execution state and dependency readiness explicit and easy to inspect. This increment adds a read-only progress projection over the existing checkpointed task ledger.

## Implemented

- `build_task_progress` derives a bounded summary from a task record.
- Reports task status, total/completed/pending/awaiting-approval/running/failed/skipped/cancelled step counts, and completed-step percentage.
- Identifies the active step when a step is running or awaiting approval.
- Separates pending steps that are ready (all declared dependencies completed) from those blocked by incomplete dependencies.
- Adds `GET /v1/tasks/{task_id}/progress` for a read-only API snapshot.
- Adds tests for dependency readiness, approval checkpoints, terminal states, and no mutation/no agent invocation.

## State and safety contract

- Progress is derived from the existing task ledger; reading it does not persist, mutate, approve, resume, or execute a task.
- A step is ready only when every explicitly declared dependency has completed.
- Approval remains a separate explicit action. A progress response is never an approval.
- Existing specialist execution remains limited to registered non-executing agents; this change adds no shell, arbitrary code, file mutation, package installation, or general desktop executor.
- Emergency Stop and the existing task cancellation path remain authoritative.

## Remaining work

- This does not add general-purpose Windows action execution or automatic recovery.
- The current ledger execution and restart-recovery semantics remain as previously implemented; MSI hardware acceptance is still required.
- UI consumption of the progress endpoint and richer user-facing task history remain future integration work.