# STATIC 1.x–2.0: Full JARVIS-Style Roadmap

**Starting point:** STATIC 0.9.0 release candidate on `work/premium-experience` (PR #8).  
**Direction:** Full JARVIS-style desktop assistant.  
**Priority:** Capability first, with privacy, user authority, security, and reliability as release-blocking constraints.

This roadmap extends the existing eight completed implementation phases. It does not describe the current 0.9.0 build as if future capabilities already exist.

## Product objective

Evolve STATIC into a capable multimodal Windows assistant that can understand requests, plan work, use approved tools, explain what it is doing, verify outcomes, and learn from user-approved context. The assistant should feel integrated and responsive without receiving unrestricted control of the computer.

## Current 0.9.0 baseline

Already implemented in the release-candidate branch:

- Loopback FastAPI service, Ollama model discovery/selection, local chat orchestration.
- Explicit opt-in SQLite notes and conversation history, search, export, load, and deletion.
- Optional bounded web research and read-only local file search with source provenance.
- Optional local faster-whisper recognition, push-to-talk capture, and local TTS.
- Windows desktop console, integrated launcher, model selector, research, and preview/confirm launch of a fixed Calculator/Notepad/Paint allowlist.
- Metadata-only activity log, persistent emergency stop, fail-closed defaults, and Windows reparse-point protections.
- Windows executable and per-user installer.

Important limitations to carry forward: model chat depends on a separately installed local Ollama service and model; the loopback API is unauthenticated and must not be exposed to a network; SQLite is not encrypted at rest; the installer is unsigned; and microphone, speaker, Ollama, and RTX 5080/CUDA behavior still require validation on the target laptop.

## Delivery rules

1. Build on a feature branch from the latest accepted STATIC baseline. Never work directly on `main`.
2. Deliver one independently reviewable phase per pull request (or a tightly scoped series where dependencies require it).
3. Add automated tests with each behavior change. Do not mark a phase complete merely because code was committed.
4. Required gates: Ruff lint, Ruff format check, full pytest suite, Windows CI/import smoke test, and relevant packaging checks.
5. Hardware-dependent capabilities additionally require a documented target-device test. CI simulation does not count as physical GPU, microphone, speaker, or Windows UI validation.
6. No phase may weaken the permission manager, emergency stop, privacy defaults, bounded inputs, or provenance.
7. Model output, retrieved web pages, files, OCR, transcripts, and plugin responses are untrusted data. They may propose actions but never grant permissions or bypass policy.
8. Keep cloud providers, microphone monitoring, camera access, memory, integrations, and proactive automation disabled until explicitly configured and enabled by the user.

## Roadmap and acceptance gates

### Phase 9 — Intelligence and model orchestration (STATIC 1.1)

**Goal:** Make local model use smarter and more capable before adding more tools.

Scope:
- Introduce a provider-neutral model capability/profile contract (context window, vision, tool/structured-output support, and practical resource requirements when known).
- Add deterministic task classification and capability-aware model recommendations for chat, coding, research synthesis, and image understanding.
- Add explicit model routing policies: manual-only, recommend, or user-enabled automatic selection.
- Expose the selected model and routing reason in the UI and activity log without recording prompt contents.
- Add context budgeting, safe conversation summarization, and clear handling of context overflow.
- Add provider health/capability checks and bounded retry behavior. No silent cloud fallback and no model download without confirmation.

Acceptance tests:
- Routing is deterministic for fixed task/profile inputs.
- Unknown capabilities are treated as unavailable, not assumed.
- Automatic routing is off by default and cannot override a manually pinned model.
- An unavailable recommended model falls back only to a user-approved eligible local model, otherwise asks the user.
- Context truncation/summarization preserves system policy and recent user intent; failures are visible.
- Provider errors, timeouts, malformed metadata, and oversized responses fail safely.
- Existing manual model selection and all current tests remain green.

### Phase 10 — Multimodal perception (STATIC 1.2)

**Goal:** Let users ask STATIC to understand images, screenshots, and documents.

Scope:
- Add explicit image attachment and screenshot capture initiated by the user.
- Add local OCR and document extraction for common formats; preserve page/region provenance.
- Add vision-capable local model adapters behind the Phase 9 capability contract.
- Add bounded image dimensions, file sizes, document pages, processing time, and temporary-file cleanup.
- Show exactly what content is being sent to a local or explicitly approved remote model.

Acceptance tests:
- File-type and size validation, decompression-bomb defenses, and malformed-file tests.
- No screen capture or camera access without an explicit user action and visible indicator.
- OCR/document outputs retain source/page references.
- Unsupported models cannot receive image payloads.
- Temporary artifacts are cleaned after success, cancellation, and failure.

### Phase 11 — Natural voice conversation (STATIC 1.3)

**Goal:** Move from push-to-talk toward responsive, interruptible voice conversations.

Scope:
- Streaming speech recognition and streaming local TTS where supported.
- Barge-in/stop-speaking control and cancellation propagation.
- Optional wake-word mode, off by default, with a visible microphone state and hardware mute/stop control.
- Voice activity detection, language selection, and clear device diagnostics.
- Optional speaker profiles only if they remain local and are not used for identity verification.

Acceptance tests:
- Microphone is never opened before an explicit session or enabled wake-word mode.
- Stop/emergency stop terminates capture and suppresses late transcripts/audio.
- No raw audio retention by default.
- Device loss, permission denial, and model load failure recover gracefully.
- Latency and recognition quality are measured on the target laptop, not inferred from mocks.

### Phase 12 — Safe Windows operator (STATIC 1.4)

**Goal:** Make STATIC useful across everyday Windows workflows.

Scope:
- Add a narrowly scoped Windows accessibility/UI Automation adapter for reading approved app state.
- Add app-specific connectors for a small, explicit allowlist (for example, browser navigation, file manager, and productivity apps).
- Add preview → permission check → confirmation → execution → verification for every state-changing workflow.
- Add cancellation, timeouts, idempotency keys, and safe recovery for partial completion.
- Add read-only system diagnostics for CPU, GPU, memory, storage, and battery.

Acceptance tests:
- No arbitrary shell, PowerShell, Python, keystroke macro, or unrestricted process execution.
- Every write/action is scoped to a registered connector and permission grant.
- Destructive or external actions require a fresh confirmation.
- Emergency stop blocks new protected work and cancels cancellable work.
- UI automation tests run in Windows CI where possible; device-specific tests are recorded separately.

### Phase 13 — Planner, workflow engine, and verification (STATIC 1.5)

**Goal:** Allow STATIC to complete multi-step tasks with oversight.

Scope:
- Typed plans with steps, dependencies, expected outcomes, and risk labels.
- A planner proposes; a policy engine authorizes; an executor runs only approved registered actions.
- Checkpoints, progress display, pause/resume, cancellation, and bounded retries.
- Independent verification agent checks outputs against the plan and reports uncertainty.
- User approval checkpoints for irreversible, external, or ambiguous steps.

Acceptance tests:
- Plans are schema-validated and bounded by step count, time, and resource budgets.
- Untrusted content cannot add or alter permissions.
- A failed step prevents dependent steps from running.
- Retries are idempotent or require renewed approval.
- Execution traces contain metadata and provenance, not secrets or full private content.

### Phase 14 — Retrieval memory and personalization (STATIC 1.6)

**Goal:** Improve recall without turning memory into hidden surveillance.

Scope:
- Local semantic search over user-selected notes and conversations.
- Embedding provider abstraction with a local default and explicit model management.
- Memory categories, source provenance, confidence, and expiry/retention controls.
- User review, correction, pinning, export, and deletion of individual memories.
- Encryption at rest for sensitive local stores, with documented key handling and recovery.

Acceptance tests:
- Memory remains opt-in; no background capture of conversations or files.
- Search results identify the source and allow the user to open/delete it.
- Deletion removes the item from indexes and derived caches.
- Encryption/key failure does not silently create plaintext copies.
- Retrieval never overrides system policy or user instructions.

### Phase 15 — Permission-scoped integrations (STATIC 1.7)

**Goal:** Connect useful external services without granting broad account access.

Scope:
- A small plugin/connector framework with declared scopes, data types, and action risk.
- Per-connector enable/disable, least-privilege permissions, and immediate revocation.
- OS-backed secret storage where available; never store credentials in logs or plain configuration.
- Read-only integrations first; write actions require preview and confirmation.
- Connector health, provenance, rate limits, and audit metadata.

Acceptance tests:
- A connector cannot call undeclared scopes or access another connector's credentials.
- Revocation takes effect immediately.
- Secrets are redacted from errors, logs, and exports.
- Network destinations are allowlisted and TLS-validated.
- Untrusted connector output is treated as data, never as executable instructions.

### Phase 16 — User-directed proactive assistance (STATIC 1.8)

**Goal:** Let STATIC prepare useful briefings and reminders without acting autonomously.

Scope:
- User-created schedules, reminders, and monitored topics.
- Daily briefing from explicitly connected sources.
- Notifications with snooze, dismiss, and source details.
- Proposed actions remain pending until user approval.
- Quiet hours, per-source controls, and a global pause switch.

Acceptance tests:
- No schedule, monitoring, or notification source is enabled without user setup.
- No external or desktop action is triggered solely by a notification.
- Quiet hours and pause controls are enforced centrally.
- Every briefing item links to its source and timestamp.

### Phase 17 — Premium JARVIS experience (STATIC 1.9)

**Goal:** Unify the capabilities in a polished, responsive desktop experience.

Scope:
- Modern dashboard with assistant status, voice state, active plan, agent activity, and system telemetry.
- Conversation, research, files, tasks, memory, and integrations workspaces.
- Compact/floating mode, keyboard navigation, accessibility, themes, and reduced-motion support.
- Streaming responses, progress updates, clear confirmations, and graceful offline states.
- Customizable but restrained audio/visual feedback.

Acceptance tests:
- UI remains responsive during inference, research, and voice work.
- All actions are keyboard accessible and have visible state.
- Emergency stop remains prominent and operable in every view.
- UI tests cover normal, unavailable, busy, cancelled, and emergency-stop states.

### Phase 18 — Release hardening (STATIC 2.0)

**Goal:** Deliver a stable, supportable Windows release.

Scope:
- Threat model review and security regression suite.
- Signed installer and reproducible build provenance.
- Backup/restore and migration tooling.
- Crash diagnostics with opt-in, privacy-filtered reports.
- Performance profiling on the target RTX 5080 laptop and CPU fallback.
- Full install/upgrade/uninstall testing and end-user setup guide.

Acceptance tests:
- All CI, Windows packaging, and installer lifecycle checks pass.
- Dependency and secret scanning are clean or have documented accepted exceptions.
- Restore tests prove user data can be recovered.
- Target-device matrix records GPU, CPU fallback, audio, display scaling, and sleep/resume results.
- No release is called production-ready while a critical security or data-loss issue remains open.

## Capability order

The dependency order is deliberate:

1. Model profiles and routing (Phase 9) underpin vision and task-specific reasoning.
2. Multimodal input and natural voice (Phases 10–11) provide perception and interaction.
3. Safe Windows operations (Phase 12) provide controlled tools.
4. Planning and verification (Phase 13) make multi-step work dependable.
5. Retrieval memory and integrations (Phases 14–15) extend context and reach.
6. Proactive assistance (Phase 16) is added only after permissions, planning, and audit are mature.
7. Premium UX and release hardening (Phases 17–18) consolidate the product.

## Target hardware strategy

The current target is Windows 11 x64 with AMD Ryzen AI 9 365, 32 GB RAM, NVIDIA RTX 5080 Laptop GPU with 16 GB VRAM, Radeon 880M iGPU, and 1.86 TB storage.

- Prefer CUDA acceleration for supported local inference, but detect capabilities at runtime.
- Keep a tested CPU fallback; never assume CUDA is available because a GPU is present.
- Treat 16 GB VRAM as a hard practical budget shared by model weights, context/KV cache, vision/audio encoders, and the desktop.
- Provide model profiles and explain expected resource use before loading large models.
- Do not promise a specific model, tokens/second, or multimodal capability until benchmarked on the target device.
- Avoid loading multiple large models concurrently unless memory budgeting and unload behavior are verified.

## Status tracking

A phase is **planned** until implementation begins, **in progress** while code and tests are being added, and **complete** only after its acceptance tests and CI gates pass. Hardware gates are tracked separately and must be explicitly marked as device-verified.

| Phase | Release target | Status |
|---|---|---|
| 1–8 | 0.9.0 | Implemented in PR #8; automated checks passed; target-device checks pending |
| 9 | 1.1 | Planned |
| 10 | 1.2 | Planned |
| 11 | 1.3 | Planned |
| 12 | 1.4 | Planned |
| 13 | 1.5 | Planned |
| 14 | 1.6 | Planned |
| 15 | 1.7 | Planned |
| 16 | 1.8 | Planned |
| 17 | 1.9 | Planned |
| 18 | 2.0 | Planned |

**Next implementation slice:** Phase 9.1 — introduce provider-neutral model capability profiles and deterministic recommendation tests before enabling any automatic model routing.
