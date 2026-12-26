# Stage B.4 — local task planning and desktop orchestration UI

## Local planning

- `POST /v1/tasks/plan` asks the configured local model for a proposed task plan.
- The proposal is validated against the strict task schema, the 1–12 step limit, earlier-step-only dependencies, bounded query sizes, and the currently registered specialist directory.
- Invalid JSON, unknown agents, or invalid dependencies are rejected. No task is created by the planning endpoint.
- The endpoint explicitly reports `execution_started=false` and `persisted=false`.
- The user reviews the plan and separately chooses Create, then Run/Resume.

## Desktop task workspace

The Windows UI now includes a Tasks workspace for:
- entering a goal and requesting a local plan preview;
- reviewing the generated step list before task creation;
- viewing task state and step output;
- explicitly running/resuming a task;
- approving a paused checkpoint;
- cancelling a task; and
- clearing local task history after a confirmation prompt.

The UI never auto-runs a newly proposed plan. It reports whether task history is persistent or in-memory only.

## Emergency Stop

When Emergency Stop is engaged, the API cancels every non-terminal task, including in-flight steps. A running non-executing specialist may finish its current local operation, but its late result is discarded and no subsequent step is started. Emergency Stop does not forcibly terminate an Ollama inference already in progress.

## Trust boundaries

The local model is a planner, not an authority. Proposed plans are schema-validated and restricted to registered specialists. Research/file specialists are read-only; coding returns proposal text; computer assistance only describes the existing preview-first desktop path. No model-generated command, file write, or desktop action is executed.
