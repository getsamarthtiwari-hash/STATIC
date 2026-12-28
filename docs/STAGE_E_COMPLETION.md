# Stage E — specialist agents and multi-agent intelligence

## Scope delivered

Stage E adds two distinct, locally orchestrated specialist roles to the existing bounded task-agent registry:

1. **Security review** (`security_review`)
   - Reviews only explicitly declared completed dependency results.
   - Considers privacy, security, permission, reversibility, prompt-injection exposure, mitigations, and unknowns.
   - Returns an advisory proposal; it cannot approve an action, issue a permission, or override the application policy engine.
   - Makes no model call when no completed dependency context is supplied.

2. **Quality review** (`quality_review`)
   - Reviews whether supplied evidence supports the requested outcome.
   - Separates observations from assumptions and identifies missing tests, independent verification, contradictions, and remaining work.
   - Cannot certify task completion or claim that actions succeeded without observable evidence.
   - Makes no model call when no completed dependency context is supplied.

Both specialists use the configured local coordinator (Ollama), accept the existing bounded `AgentRequest` contract, limit inherited context to five results and two bounded source snippets per result, preserve dependency step IDs, and return proposals rather than executable actions. Both are registered in the task engine and therefore remain subject to strict task-plan validation, explicit dependencies, task checkpoints, cancellation, and Emergency Stop.

## Security boundaries

- The model and inherited task data remain untrusted.
- The security specialist is not an authorization authority. Application-owned policy remains the only source of risk classification and enforcement.
- The quality specialist is not a test runner or proof system. Its review is advisory and independent observable verification is still required.
- No shell, arbitrary Python, file mutation, package installation, general desktop input, or external side effect was added.
- No agent can grant itself or another agent permissions.
- Existing SQLite task history and memory remain plaintext at rest; Stage E does not resolve the separate encryption milestone.

## Validation

Added tests for:
- security review uses completed dependency context and explicitly disclaims permission authority;
- security review refuses to invoke the model without context;
- quality review identifies the distinction between proposals and verified outcomes;
- quality review refuses to invoke the model without evidence.

Existing specialist, task-planner, dependency-handoff, cancellation, Emergency Stop, and task-engine tests remain part of the full CI suite. Hosted Linux and Windows CI must pass, along with dependency audit and full-history secret scan, before this stage is called CI-validated.

## Not included / future work

This is an incremental expansion, not delivery of the complete 12-role catalogue. Memory, vision, voice, productivity, document creation/analysis, full Windows execution, and sandboxed coding specialists remain future work or are limited to existing partial capabilities. The premium interface milestone is also separate. Actual MSI laptop acceptance is still pending.
