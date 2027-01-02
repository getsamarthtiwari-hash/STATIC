# STATIC — Master JARVIS capability catalogue

This is the durable acceptance register for the full STATIC goal. It preserves the complete digital and hardware capability target while distinguishing shipped code from partial implementations and future work.

## Status definitions

- **Implemented — partial:** working code exists, but the complete requested capability is not present.
- **Implemented — bounded:** a deliberately narrow, tested version exists.
- **Planned:** not implemented yet.
- **Hardware / integration dependent:** requires compatible hardware, external accounts, vendor SDKs, or user configuration.
- **Excluded:** illegal, unauthorised, covert, or unsafe behaviour is not a target.

A feature is not complete because a button, endpoint, agent name, or roadmap entry exists. Completion requires a working end-to-end path, failure handling, automated tests, security review where relevant, documentation, and target-device acceptance.

## 1. Intelligence and reasoning

**Current:** Local Ollama text conversation; request understanding; model discovery and selection; model capability metadata; bounded task planning; dependency-aware task execution; registered specialist agents; local research synthesis; context budgeting.

**Still required:** stronger context continuity across all sessions; durable preference and project context; robust uncertainty/clarification; independent answer verification; calibrated self-review; richer local/cloud model routing with explicit privacy controls; full specialist delegation; measured reasoning quality across difficult tasks.

## 2. Voice and conversation

**Current:** User-held push-to-talk capture; local speech recognition when configured; transcript inserted into the composer without automatic submission; local speech synthesis; stop-speech control; optional automatic spoken replies.

**Still required:** wake-word activation; reliable interruption during conversation; full duplex turn-taking; configurable voices and speaking rate; spoken notifications; multilingual quality validation; translation; longer voice sessions; spoken briefings. Continuous listening must remain explicitly opt-in, visibly indicated, and easy to stop.

## 3. Windows computer control

**Current:** Fixed allowlisted app launching with preview and one-time confirmation; bounded, user-triggered visible-window inspection; Emergency Stop protection.

**Still required:** safe file/folder operations; richer file search and document organisation; controlled text entry; app-specific supported workflows; window positioning and switching; clipboard workflows; supported Windows settings; approved scripts; robust post-action verification. No unrestricted shell, arbitrary command execution, or silent input injection.

## 4. Computer vision and perception

**Current:** User-attached image analysis through a selected local model when model metadata indicates vision support; explicit screenshot capture, preview and attach; bounded PDF/document text intake.

**Still required:** OCR for scanned/image-only documents; richer chart, diagram and UI understanding; screenshot comparison; user-provided video summarisation; opt-in camera input; contextual scene descriptions; continuous visual monitoring only with a clear indicator and explicit user control.

## 5. Memory and personal intelligence

**Current:** Optional local SQLite notes; explicit conversation-save control; searchable notes; conversation list/load/delete; user-triggered export; separate task history setting.

**Implemented — partial, Stage I feature branches:** AES-256-GCM payload encryption with Windows DPAPI-protected key material is integrated into optional memory and task stores. A separate explicitly confirmed migration utility creates and verifies encrypted copies while preserving source databases and refusing to overwrite an existing destination. CI has passed on the latest migration branch. Encryption remains opt-in; the migration utility and DPAPI flow have not yet passed acceptance on the target MSI laptop.

**Still required:** safe migration/recovery acceptance on Windows; encrypted backup/restore; key rotation and recovery; SQLite WAL/SHM and Windows ACL review; project-specific memory organisation; cross-session retrieval quality; related-information linking; retention controls and verified deletion across databases, exports and backups. Existing databases remain plaintext until the user deliberately migrates to a new encrypted copy and configures STATIC to use it.

## 6. Research and knowledge

**Current:** Optional web search returning bounded metadata/snippets; configured-root local text-file search; specialist research agents; source references; synthesis that preserves provenance.

**Still required:** safe full-page reading and extraction; robust citation verification; conflicting-claim analysis; paper and complex PDF workflows; structured dossiers and reports; topic/news monitoring; persistent project knowledge bases; broader private-document indexing. Retrieved pages and documents must remain untrusted data, never tool instructions.

## 7. Productivity and personal assistance

**Current:** Task planning and bounded task execution; explicit approvals and cancellation; conversation export; local task history when enabled.

**Still required:** reminders and recurring schedules; calendar integration; meeting capture/summaries; task/deadline tracking; daily briefings; notes and checklists; document, spreadsheet and presentation generation; email/calendar connectors. Sending messages or changing external records requires a connected account and per-action permission.

## 8. Coding and technical assistance

**Current:** Coding proposal specialist; local model-based planning; repository context is not yet a complete autonomous coding workflow.

**Still required:** sandboxed workspace writes; project generation; code edits; test execution and failure analysis; code review/refactoring; Git branch/commit/PR workflows; API/database work; log analysis; deployment assistance; supported CI monitoring. Code must be reviewed and tested before it can be applied to a user's working project.

## 9. Multi-agent intelligence

**Current:** Coordinator plus bounded planning, coding-proposal, computer-assistance, research-synthesis, web-research, local-file-search, advisory security-review, and evidence-aware quality-review specialists. Agents are registered and orchestrated through a bounded task engine. The Stage E security and quality roles are local-model advisory reviewers, not policy authorities or independent proof systems.

**Still required:** the complete 12-specialist system as distinct working roles:
1. Coordinator — understands the request and orchestrates.
2. Research Agent — web research and evidence.
3. Coding Agent — writes, tests and reviews code in a sandbox.
4. Windows Agent — approved computer actions.
5. Memory Agent — organises and retrieves permitted memory.
6. Vision Agent — images and screenshots.
7. Voice Agent — speech input/output.
8. Productivity Agent — schedules, notes and tasks.
9. Document Agent — reads, analyses and creates documents.
10. Security Agent — evaluates permissions and risks.
11. Planning Agent — decomposes tasks.
12. Quality Agent — verifies outcomes and reports failures.

Agent names alone do not count as implementation. Each role needs a real interface, bounded permissions, tests, provenance and failure reporting.

## 10. Automation and autonomy

**Current:** User-created bounded task plans; explicit run/approval/cancel actions; dependency handoffs; emergency stop; retryable pending work after restart without automatic resumption.

**Still required:** reusable workflows; recurring schedules; user-selected folder/event monitoring; notifications; approved file organisation; resumable multi-app workflows; bounded retries; verified outcomes; task history and resource limits. Sensitive actions must pause for approval. Background activity must be visible and stoppable.

## 11. Smart home and connected devices

**Current:** Not implemented.

**Required integrations:** Supported lights, plugs, thermostats, sensors, media devices and home-assistant platforms; status and approved routines; explicit device allowlists and user confirmations. Home Assistant is a possible integration boundary. Actual functionality depends on compatible devices and user setup.

## 12. System intelligence and diagnostics

**Current:** API/model/feature status; activity metadata; Stage H user-triggered CPU, memory, system-drive and optional NVIDIA GPU snapshot.

**Still required:** AMD GPU telemetry; per-process diagnostics; crash and error correlation; STATIC self-health checks; model availability and performance history; integration-failure reports; diagnostic bundles; resource recommendations; approved model management. Metrics are snapshots, not proof of a fault.

## 13. Security and privacy

**Current:** Local-first defaults; loopback binding; per-launch in-memory bearer token for desktop-launched API routes; explicit opt-in memory; fixed app allowlist; preview/confirmation; persistent Emergency Stop; metadata-only activity log; bounded request validation; dependency audit and secret scanning in CI.

**Still required:** complete permission UI and per-tool grants; richer audit/recovery; robust sandboxing for coding and scripts; stronger prompt-injection resistance; backup/restore and deletion verification; network controls; legitimate code signing; reproducible dependency locking; secure update delivery; independent security review.

The session token does not defend against malware running as the same Windows user or process-memory inspection. API-only development mode remains unauthenticated and loopback-only. STATIC is not approved for LAN/public exposure.

## Physical and extended JARVIS capabilities

These are not enabled by desktop software alone:

- **Robotics:** compatible robot hardware, vendor SDKs, constrained command interfaces, physical interlocks and real-world testing.
- **Environmental awareness:** compatible temperature, motion, air-quality and other sensors.
- **AR interface:** supported headset/display and its SDK.
- **Physical autonomy:** bounded workflows, sensors, safety-rated controls, emergency stop and repeated hardware validation.

## Next implementation stages

| Stage | Main objective | Completion evidence |
|---|---|---|
| I | Encrypted local data and protected key management — design documented; implementation pending | Existing-memory migration, encrypted DB/task data, recovery/deletion tests, Windows DPAPI validation |
| J | Natural-language planning, bounded workspace operations and allowlisted Windows app launches — partial; workspace list/read/search/create/edit API and narrow app-launch preview exist on feature branches | Connect capabilities to the desktop UI and richer intent handling; complete verification, recovery, security review and MSI acceptance |
| K | Full research and document knowledge | Page/PDF extraction, source verification, injection-resistant retrieval tests |
| L | Sandboxed coding agent | Workspace boundary, test runner, Git review flow, no unrestricted host execution |
| M | Productivity integrations | Connected calendar/email/docs, permission scopes, send/change confirmation |
| N | Advanced voice | Wake word and conversational sessions with visible opt-in and reliable stop/interruption |
| O | Complete specialist-agent system | All 12 roles implemented, permission-bounded, orchestrated and evaluated |
| P | Scheduled automation | Visible schedules, event triggers, resumability, resource limits and approvals |
| Q | Advanced vision | OCR, diagrams/charts, video and opt-in camera paths |
| R | Smart-home integration | Supported Home Assistant/device APIs and explicit per-device control |
| S | Premium interface redesign | Real design reference, coherent visual system, accessibility and target-device visual acceptance |
| T | Release engineering | Signed installer, reproducible build, secure updates, recovery and upgrade tests |
| U | Physical/AR extensions | Hardware-specific SDK integration and physical safety validation |

## Global completion gate

STATIC's end state is a capable, dependable, local-first digital assistant inspired by JARVIS—not a literal reproduction of a fictional system. Every requested lawful capability remains on the target list. Unsafe or illegal capabilities are excluded, and safety is not traded for convenience.

A stage may be marked complete only when the feature is connected end-to-end, tests pass on Linux and Windows, security boundaries are documented, the UI reports failures honestly, and the target Windows 11 laptop passes the relevant acceptance tests. Hardware-dependent features additionally require their real hardware.


Stage J.10 adds a desktop workspace panel for the Stage J.9 bounded preview and confirmation API; broader desktop automation remains incomplete.


Stage J.11 adds SHA-256 to workspace reads and pre-fills hash-checked edit fields in the desktop Workspace panel. Broader desktop automation and hardware acceptance remain incomplete.
