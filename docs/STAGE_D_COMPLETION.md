# STATIC Stage D — advanced local intelligence completion record

## Scope

Stage D implements the repository's defined D.1 and D.2 scope from `STAGE_D.md`:

- Evidence-aware specialist handoffs between explicitly declared task dependencies.
- Local research synthesis over completed specialist results, with source provenance.
- Read-only preview of the exact handoff context.
- Untrusted-data framing for inherited content and model prompts.

This is not the separate encrypted-storage milestone. SQLite memory and task-history payloads remain unencrypted at rest; that remains a security blocker for sensitive persistence.

## Implementation present in the cumulative candidate

### D.1 Evidence-aware handoffs

- Task steps may declare up to five dependency IDs.
- Only explicitly declared dependencies are considered; each must be completed and have an output.
- The engine constructs bounded context: summary and proposal up to 1,000 characters each; at most two sources per dependency; source title, URI and snippet are bounded.
- Each handoff preserves dependency step ID and specialist identity.
- The task engine exposes a read-only preview of the exact context.
- The API preview reports that it is preview-only, does not execute work, and exposes untrusted evidence.
- The desktop task workspace includes the handoff preview flow.
- Missing, incomplete, failed or undeclared dependency results fail closed.

### D.2 Local research synthesis

- The registered `research_synthesis` specialist uses the configured local coordinator.
- Synthesis requires at least one completed dependency.
- It de-duplicates source records by URI and assigns stable source labels for the prompt.
- The prompt limits synthesis to supplied evidence, frames all inherited material as untrusted, requests fact/inference separation and missing/conflicting evidence disclosure, and prohibits invented sources or claims of independent verification.
- The output retains source records and dependency step IDs and is explicitly a model-generated proposal requiring source verification.
- No cloud provider, file mutation, shell execution or autonomous desktop action is introduced.

## Validation coverage

Existing automated tests in the cumulative candidate cover:

- Explicit-only dependency selection and completed-dependency gating.
- Bounded handoff context and provenance.
- Preview API behavior without starting execution.
- Local synthesis using a fake coordinator and preservation of source provenance.
- Synthesis refusal when no prior results exist.
- Prompt-injection-resistant framing of inherited evidence.
- Existing task cancellation, checkpoint and recovery behavior.

GitHub Actions is the authoritative automated validation gate for this branch. The hosted Linux and Windows suites, lint, formatting, dependency audit and full-history secret scan must all pass before this stage is considered CI-validated.

## Boundaries and remaining work

- Synthesis quality and actual Ollama model behavior require target-device testing.
- Model-produced source labels and claims are not independently verified; users must inspect original sources for important decisions.
- Specialists still return evidence or proposals; Stage D does not create a general-purpose executor.
- Task history and memory databases are still plaintext. Do not store sensitive material until a separately implemented authenticated-encryption and safe-migration milestone is complete and validated.
- No actual MSI laptop or installer lifecycle test is claimed by hosted CI.

## Disposition

The D.1/D.2 implementation was already present in the cumulative candidate before this completion record was added. This record documents the implementation and its validation requirements; it does not claim that this documentation commit itself adds new specialist behavior. Stage D is complete only when the new branch's CI run is green. Target-device acceptance remains separate.
