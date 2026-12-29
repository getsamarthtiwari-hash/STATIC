# Stage J — Natural-language planning preview

## Implemented increment

The `POST /v1/assistant/plan` endpoint accepts a bounded natural-language goal and returns:

- The deterministic request-understanding classification.
- A locally generated task plan validated against the existing strict task-plan schema.
- Only currently registered specialist agents may appear in the plan.
- Explicit flags stating that this is a preview: no task was created, no execution started, no content persisted, and no permission granted.

The endpoint is protected by the existing Emergency Stop middleware. Invalid model output, unavailable agents, and provider failures do not create a task or start work.

## Deliberate boundary

This is not a general natural-language execution engine yet. It does not run shell commands, execute generated code, modify arbitrary files, install software, or control arbitrary desktop interfaces. A user must inspect the proposed plan and separately create and start a task through the existing task workflow. The existing task-agent contracts and policy layer remain authoritative.

## Acceptance still required

- Linux and Windows CI for this exact branch head.
- Review of the route's authentication and Emergency Stop coverage.
- Tests for malformed planner output, unavailable agents, and no side effects.
- Later increments for safe, narrow, permission-bound action adapters, recovery, and end-to-end verification.
- MSI Windows 11 acceptance after CI.

A passing CI run is necessary but does not establish full JARVIS capability completion or target-device acceptance.
