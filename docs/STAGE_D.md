# Stage D — Advanced local intelligence

## D.1: Evidence-aware specialist handoffs

Task plans may connect up to five earlier steps to a dependent step. Once those dependencies complete, STATIC passes a bounded, attributed context package to the dependent specialist.

- Only step IDs explicitly listed in `depends_on` are eligible.
- A dependency must have completed successfully and have a recorded result; otherwise the dependent step fails closed.
- Each handoff includes the source step ID, agent name, a summary capped at 1,000 characters, a proposal capped at 1,000 characters, and at most two source records.
- Source titles are capped at 200 characters, URIs at 1,000, and snippets at 500.
- Original task outputs remain unchanged in task history.
- Each completed output records the dependency step IDs supplied to that specialist.
- `GET /v1/tasks/{task_id}/steps/{step_id}/context` previews the exact handoff without running the specialist.
- The desktop task workspace includes **Preview handoff**.
- Handoff data is marked untrusted. It is evidence, not authority or instructions.

## D.2: Local research synthesis

A new `research_synthesis` specialist uses the selected local model to synthesize completed task results.

- It requires at least one completed dependency.
- It preserves distinct source records and asks the model to cite supplied source labels such as `[S1]`.
- The model is instructed to distinguish facts from inference, report missing/conflicting evidence, and not invent sources.
- The synthesis is a proposal; it does not execute actions, modify files, or change model selection.
- Model-generated citations and conclusions still require verification against the original sources.

The task planner is instructed to place synthesis after research/file-search steps and declare those dependencies explicitly.

## Privacy and safety

- No new cloud provider or external transfer is introduced by synthesis; it uses the configured local coordinator.
- Task-history persistence remains opt-in through `STATIC_TASK_HISTORY_ENABLED`.
- No background monitoring, automatic memory writes, shell access, or autonomous desktop actions are added.
- Emergency Stop continues to cancel active tasks and block task mutations.
- The task context preview is read-only and does not start inference or execution.

## Validation

Automated tests cover dependency gating, explicit-only context selection, bounded source/summary/proposal handoffs, local synthesis provenance, prompt-injection-resistant framing, and the preview API. Actual synthesis quality and local model performance require testing with the user's installed Ollama models on the target laptop.
