# Stage J.7 — Verified task recovery and retry preparation

## Implemented

- Adds an explicit retry-preparation operation for one failed task step.
- Requires the task to be failed, the selected step to be failed, all earlier steps to remain completed, and all later steps to remain pending.
- Revalidates that declared dependencies are still completed before preparing the retry.
- Requires an explicit confirmation flag and refuses the operation while Emergency Stop is active.
- Clears the failed step's stale output/error/timestamps, resets the checkpoint, and persists the prepared task state when task history persistence is enabled.
- The retry endpoint does not execute an agent. A separate, explicit task-run request is required.

## Safety boundaries

- Retry applies only to the existing registered specialist agents, which remain non-executing advisory/research agents.
- It does not retry desktop actions, file writes, shell commands, external side effects, or arbitrary operations.
- It does not automatically retry, loop, or resume a failed task.
- A task whose dependencies are no longer complete must be replanned as a new task.
- Emergency Stop blocks retry preparation; existing cancellation remains authoritative.

## Validation

Automated unit and API tests cover explicit confirmation, preparation without execution, separate subsequent run, and rejection of invalid task/step state. CI evidence will be added after the branch's workflow completes.

## Remaining acceptance

Windows MSI validation, persisted encrypted-history testing with the real Windows DPAPI provider, and UI integration remain separate acceptance tasks.
