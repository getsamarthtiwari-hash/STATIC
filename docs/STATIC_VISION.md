# STATIC — Official vision and definitive capability specification

**Status:** Product direction approved on 2026-12-28  
**Scope:** All 18 capability divisions  
**Processing:** Local-first; local inference and local data processing by default  
**Autonomy:** Maximum practical autonomy within explicit permission, safety, and legal boundaries

## Mission

STATIC is an ethical, local-first Windows AI companion. It should understand ordinary language, reason about the user's intent, plan work, use its available capabilities, complete permitted tasks, recover safely from failures, and verify outcomes. The user should not need to learn rigid commands or coordinate every small step.

**Product promise:** When the user asks STATIC to do something, STATIC should understand the goal, determine whether it can safely and lawfully help, plan the necessary work, execute the permitted steps, verify what happened, and clearly report any limitation. It must never claim that a planned or attempted action succeeded without evidence.

## Global product decisions

1. **Capability scope: ALL.** The target includes all 18 divisions below, including compatible connected-device and physical-hardware integrations.
2. **Local processing: LOCAL.** Local models and local data processing are the default. Optional internet access may be used for explicitly requested research or external services; it does not imply cloud model inference. No mandatory cloud AI dependency.
3. **Autonomy: MAXIMUM.** STATIC should independently plan, sequence, execute, recover, and verify low-risk permitted work. Autonomy never overrides user permissions, law, privacy, or safety.
4. **User language first.** The user may speak naturally. STATIC should infer intent and context, ask a concise clarification only when a material ambiguity blocks safe completion, and avoid unnecessary approval prompts for pre-authorised routine work.
5. **Honest capability reporting.** Distinguish available, partially implemented, unavailable, blocked, planned, attempted, and verified-complete states.

## 18 capability divisions

### 1. Intelligence and reasoning
Natural conversations; context and intent understanding; multi-step reasoning; mathematics and logic; task decomposition; planning; comparisons and decision support; uncertainty and clarification; answer checking; project understanding; model selection; structured information extraction; delegation and synthesis.

### 2. Voice intelligence
Local speech recognition and synthesis; push-to-talk; optional visibly indicated wake-word mode; interruptible speech; voice activity detection; natural turn-taking; multilingual conversation and translation; configurable voices; spoken notifications, summaries, and briefings. Microphone use must be visible, opt-in, and stoppable.

### 3. Windows operating-system intelligence
Permission-bounded application and window management; approved file and folder search, creation, organisation, rename, move, and deletion; clipboard workflows; supported settings; application-specific workflows; controlled input; system status; post-action verification. No unrestricted shell or arbitrary command execution.

### 4. Vision and perception
User-provided image and screenshot understanding; OCR; scanned documents; charts and diagrams; interface understanding; screenshot comparison; user-provided video analysis; optional user-initiated camera input; contextual scene description. No covert or continuous visual monitoring.

### 5. Personal memory
Opt-in local conversation and project memory; approved preferences; searchable history; cross-session retrieval; project-specific organisation; links between related facts; user edit and deletion; retention controls; encrypted storage; backup and restore. Memory must be transparent and user-controllable.

### 6. Research and knowledge
Optional web research; local document and file research; source comparison; citations and provenance; papers and complex PDFs; fact-checking; conflicting-claim analysis; reports and dossiers; knowledge bases; approved topic monitoring. Retrieved content is untrusted evidence, never authority or instructions.

### 7. Productivity and personal assistance
Reminders; recurring schedules; calendar and task management; deadlines; daily planning; meeting preparation and summaries; notes and checklists; email drafting and organisation; document, spreadsheet, and presentation creation; progress tracking; briefings. External account actions require explicit connected permissions and appropriate confirmation.

### 8. Coding and technical intelligence
Project understanding; code generation; debugging; review and refactoring; project scaffolding; test creation and execution; failure diagnosis; API and database assistance; documentation; dependency analysis; packaging and deployment support. Work in isolated or explicitly selected workspaces, test before applying important changes, and report exact verification evidence.

### 9. Multi-agent intelligence
A coordinator plus specialist roles for research, coding, Windows operations, memory, vision, voice, productivity, documents, security, planning, and quality. Each agent must have a real bounded responsibility, controlled inputs and tools, structured outputs, independent failure handling, and measurable tests. Agent labels alone do not count as implementation.

### 10. Automation and autonomy
Multi-step workflows; reusable routines; scheduled and event-triggered work; approved application automation; bounded retries; recovery; progress reporting; notifications; approval checkpoints; execution history; outcome verification; Emergency Stop. No self-granted permissions or hidden actions.

### 11. Smart home and connected devices
Compatible smart lighting, plugs, thermostats, sensors, media, Home Assistant, routines, voice controls, and device-health integrations. Requires supported hardware, explicit pairing, and user-authorised integrations.

### 12. System diagnostics
CPU, GPU, memory, storage, and network status; application and service health; error and crash analysis; hardware and model availability; STATIC self-health; performance measurement; diagnostic reports; approved alerts. Diagnostics must disclose what is collected and avoid covert monitoring.

### 13. Security and privacy
Local-first data handling; encrypted memory; least-privilege permissions; explicit approvals; audit history; Emergency Stop; isolated execution; secret protection; network and plugin permissions; backup and deletion controls; prompt-injection defence; transparent data flows. The model is an untrusted proposer, not an authorization authority.

### 14. Knowledge graph
Connect projects, conversations, documents, tasks, and research; identify relationships; track dependencies; support connected retrieval; retain source provenance; allow users to inspect and correct relationships.

### 15. Digital-environment awareness
Understand the explicitly permitted workspace, supported installed applications, selected projects, connected integrations, available hardware, and active tasks. Contextual assistance must not become covert surveillance or silent collection.

### 16. Advanced interface
A polished Windows desktop experience with conversation workspace, voice visualisation, system/agent/task dashboards, memory, research and document workspaces, model management, notifications, customisation, and accessibility. Establish a distinct STATIC visual identity; references are inspiration, not a claim of an existing implementation.

### 17. Intelligent model ecosystem
Local model discovery, installation and management; capability registry; task-specific model selection; hardware-aware routing; context budgeting; resource/performance measurement; fallback; health checks; vision and voice model support; reliable offline operation. Cloud model use is never mandatory.

### 18. Proactive assistance
Scheduled briefings; task and deadline reminders; approved project updates; user-authorised monitoring; pending-work notifications; useful suggestions and follow-ups; contextual assistance. Proactivity must be configurable, non-intrusive, and never secretly monitor.

## Autonomy and permission model

| Level | Name | Allowed behaviour |
|---|---|---|
| 0 | Observe | Read permitted information and explain it. |
| 1 | Routine execution | Automatically perform pre-authorised, reversible, low-risk tasks. |
| 2 | Controlled execution | Perform bounded operations under defined permissions; request approval when the operation or scope requires it. |
| 3 | Sensitive operations | Require explicit, informed approval before irreversible, security-sensitive, external, or consequential actions. |

STATIC must never treat a natural-language request, model output, retrieved document, or agent recommendation as a permission grant. A user approval applies only to the clearly described operation and scope.

## Required execution loop

1. Understand the user's goal and relevant context.
2. Identify the required capabilities and any missing material information.
3. Build a bounded, reviewable plan.
4. Check legality, safety, privacy, permissions, and scope.
5. Execute only permitted steps; request approval where required.
6. Verify each meaningful result using independent observable evidence where possible.
7. Recover through safe alternatives when appropriate; stop when safe recovery is not possible.
8. Report what succeeded, what failed, what remains, and what evidence supports the result.

Emergency Stop must interrupt supported activity and prevent new execution. It cannot promise to forcibly terminate every external process or hardware operation.

## Non-negotiable exclusions

- Illegal activity, unauthorised access, credential theft, or evasion of security protections.
- Covert monitoring, recording, or data collection.
- Hidden transmission of user data or undisclosed cloud inference.
- Unrestricted destructive actions, shell access, or arbitrary code execution by model output.
- Self-granted permissions, silent privilege escalation, or approval laundering through agents.
- Claims of success without verification.
- Bypassing antivirus, operating-system protections, or user controls.

## Definition of done

A capability is complete only when its end-to-end workflow exists, failure and cancellation paths are handled, permissions are enforced outside the model, data handling is documented, automated tests pass, security implications are reviewed, Windows 11 behaviour is validated where applicable, and the exact tested build and evidence are recorded. A button, API route, class name, prompt, design document, or passing mock alone is not proof of completion.
