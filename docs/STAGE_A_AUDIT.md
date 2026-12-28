# Stage A — repository audit and verified baseline

**Audit date:** 2026-12-28  
**Repository:** `getsamarthtiwari-hash/STATIC`  
**Audit branch:** `work/stage-a-audit`  
**Baseline:** `work/stage-i-encrypted-local-data` at `5a928f0e738a031096ade91cdd38878612ea0b3d`  
**Base integrity:** `main` was not modified by this audit.

## 1. Executive result

The repository contains a substantial Windows desktop assistant foundation, but it is not yet the full JARVIS-style product defined in [STATIC_VISION.md](STATIC_VISION.md). The strongest verified candidate baseline is the cumulative Stage H implementation plus three documentation-only Stage I commits.

The audit branch is based on that Stage I candidate, not on the minimal default-branch README. The Stage I delta from Stage H changes only:
- `docs/JARVIS_CAPABILITY_CATALOGUE.md`
- `docs/PHASE_GATES.md`
- `docs/STAGE_I.md`

No Stage I encryption implementation was found in the inspected memory or task persistence modules. The Stage I material is a design and acceptance specification, not a completed security feature.

## 2. Repository and integration map

| Item | Observed state | Audit conclusion |
|---|---|---|
| Default branch `main` | Fetched README contains only the `# STATIC` heading. | Do not treat `main` as the integrated application baseline. |
| Cumulative implementation | `work/stage-i-encrypted-local-data` | Best available audited code baseline. |
| Stage H parent | `work/stage-h-system-diagnostics`, SHA `0e131de236fb87b0f70247718b625a45be107a5f` | Stage H CI evidence is recorded below. |
| Stage I head | SHA `5a928f0e738a031096ade91cdd38878612ea0b3d` | Three documentation commits beyond Stage H; no encryption code. |
| UI refresh | PR #32 / `work/ui-refresh-diagnostics` | Ancestor of Stage H; the Stage H/I cumulative line includes this focused UI refresh. It is not the full premium redesign. |
| Stage G | PR #33 | Included in the Stage H ancestry; desktop session-token protection is implemented in the candidate line. |
| Stage H | PR #34 | Included in the Stage I ancestry; bounded read-only diagnostics are implemented. |
| Stage I | Branch exists; no Stage I PR was found in the PR search. | Documentation-only design work; implementation remains open. |
| Earlier stages | PRs #8–31 and earlier phase branches | Multiple incremental PRs remain open/unmerged; inspect their cumulative ancestry before any integration or release. |

**Important integration distinction:** PRs #31–34 and other development PRs are not merged to `main`. The Stage I candidate line contains cumulative work through Stage H, but the default branch remains unchanged. Do not merge all open PRs independently: some are successive or ancestor changes, and merging them separately can duplicate or conflict with cumulative history.

## 3. Current capability baseline

### Working, bounded implementations found in the candidate source tree

- Local Ollama text conversation and installed-model discovery/selection.
- Model capability metadata and context budgeting.
- Request understanding and bounded task planning.
- Registered specialist proposals and checkpointed task orchestration.
- Explicit, opt-in SQLite notes and conversation history.
- Optional bounded web search and allowlisted local text-file search.
- Evidence-aware task handoffs and local-model research synthesis.
- User-triggered image intake and local vision path for a selected vision-capable model.
- User-triggered screenshot capture with preview/attach flow.
- Bounded PDF, text, and Markdown extraction; scanned/image-only PDF OCR is not implemented.
- Opt-in local speech recognition and synthesis; explicit push-to-talk.
- Fixed allowlisted Windows app launches with preview and one-time confirmation.
- Optional user-triggered visible-window awareness.
- Persistent Emergency Stop latch and bounded activity metadata.
- User-triggered CPU, memory, system-drive and optional NVIDIA GPU diagnostics.

These are bounded components, not proof that the complete capability divisions are finished.

### Major capability gaps against the approved vision

- General natural-language task completion is not yet connected to a broad, safe tool-execution layer. The current model is a text proposer; specialists are non-executing and do not grant operating-system authority.
- Broad file/folder operations, controlled text entry, clipboard workflows, and general supported application workflows are not implemented as end-to-end capabilities.
- Encrypted memory and task history are not implemented.
- Full OCR/scanned-document understanding, video analysis, and camera workflows are not implemented.
- Full research extraction and citation verification, persistent knowledge bases, and topic monitoring are not implemented.
- Reminders, calendar, email, meeting, document/spreadsheet/presentation, and full productivity integrations are not implemented.
- The full 12-role specialist architecture is not implemented as distinct, independently tested agents.
- Reusable/scheduled automation, robust recovery across diverse external actions, and autonomous verification are not implemented.
- Smart-home and connected-device integrations are not implemented.
- Broad system diagnostics, AMD GPU telemetry, per-process monitoring, crash diagnosis, and automatic alerts are not implemented.
- Knowledge graph and proactive assistance are not implemented.
- Full premium multi-workspace interface and complete model ecosystem management remain future work.

The detailed target is recorded in [STATIC_VISION.md](STATIC_VISION.md). The existing capability catalogue should remain a truthful current-vs-planned register and be expanded as implementation evidence is added.

## 4. Security and privacy findings

### Positive controls found

- Application API configuration is restricted to loopback hosts.
- The desktop launcher creates a fresh in-memory bearer token; desktop-mode `/v1/` routes require it, while `/health` remains the startup probe.
- Production mode fails closed when the desktop API token is absent.
- The model provider exposes text/image requests, not model tool execution.
- Task plans are bounded, schema-validated, dependency-checked, and dispatched only to registered specialists.
- Desktop app launching uses a fixed allowlist, shell-free invocation, short-lived preview, and one-time confirmation.
- Emergency Stop blocks supported routes and task activity.
- Web research is disabled by default; local search requires explicitly configured roots and bounded traversal.
- Voice is opt-in and push-to-talk; no always-on capture or cloud audio upload is implemented.
- Diagnostics are user-triggered, read-only, bounded, and not sent to the model or persisted.
- CI includes lint, formatting, tests, Windows smoke imports, dependency audit, and full-history secret scanning.

### Confirmed gaps and caveats

1. **Plaintext memory:** `SQLiteMemoryStore` writes note and conversation fields as plaintext SQLite values and enables WAL. The best-effort `chmod(0o600)` is not encryption and does not establish a Windows ACL policy.
2. **Plaintext task history:** `SQLiteTaskStore` stores serialized task payloads in plaintext SQLite. It has no encryption/key provider.
3. **Stage I is design only:** DPAPI key wrapping, authenticated encryption, record-bound associated data, migration, recovery, and encrypted backups are specified but not implemented.
4. **Local API boundary:** desktop mode has a per-launch token, but API-only development mode remains unauthenticated and must stay loopback-only. The token does not protect against malware running as the same Windows user or live-process inspection.
5. **Documentation drift:** some architecture/development text still describes local API access as unauthenticated without distinguishing desktop mode from API-only development mode. Synchronise documentation with the Stage G behaviour.
6. **Dependency governance:** dependency ranges are used; no hash-locked fully reproducible dependency set or SBOM was identified in the inspected files.
7. **Known dependency exception:** CI currently has a documented temporary Pillow advisory exception (`CVE-2026-137940`) pending an upstream fixed release. The audit job passed with that explicit exception; this is not a clean bill of health for every possible Pillow code path.
8. **Installer trust:** the installer is unsigned. SHA-256 checks verify integrity against a known digest, not publisher identity or antivirus reputation. Never bypass security software to install it.
9. **External research:** explicit queries go to a fixed external search provider when web research is enabled. This is optional internet use and should be disclosed in the UI; local model inference remains the default.
10. **Target-device validation:** hosted Windows CI is not a substitute for the target MSI laptop's real GPU, microphone, speakers, Windows dialogs, installer, and device workflows.

No code path should be described as a complete security boundary merely because prompts or UI warnings exist. Permissions must be enforced by application code outside the model.

## 5. CI and test evidence

### Stage H exact head
- Commit: `0e131de236fb87b0f70247718b625a45be107a5f`
- GitHub Actions run: [52103928273](https://github.com/getsamarthtiwari-hash/STATIC/actions/runs/52103928273)
- Linux and Windows: lint and format passed; 284 automated tests passed on each platform.
- Dependency audit and full-history secret scan passed.
- Windows desktop launcher and microphone adapter import smoke passed.

### Stage I documentation-only head
- Commit: `5a928f0e738a031096ade91cdd38878612ea0b3d`
- GitHub Actions push run: [52104319191](https://github.com/getsamarthtiwari-hash/STATIC/actions/runs/52104319191)
- All four jobs completed successfully: test, Windows smoke, dependency audit, and secret scan.
- This run validates the documentation-only commit against CI; it does not validate encryption, target MSI hardware, or new application code.

### Earlier Windows package evidence
PR #31 records a successful Windows packaging/install/launch/upgrade/uninstall smoke workflow for its exact earlier Stage F head. That evidence does not automatically validate the later Stage H/I source or the user's current installed copy.

## 6. Build and release readiness

**Current status: not release-ready.**

Outstanding before a release claim:
- Integrate the cumulative branch chain deliberately and review the final merge base/ancestry.
- Implement and test Stage I encrypted memory/task storage and safe migration before enabling persistent sensitive data by default.
- Resolve stale security documentation and dependency governance gaps.
- Review GitHub security alerts and current full repository history; CI secret scanning passed on the audited candidate but is not a substitute for account-level alert review.
- Complete target MSI Windows 11 acceptance, including local Ollama and RTX 5080, audio devices, screenshot/document workflows, app permissions, Emergency Stop, and installer lifecycle.
- Decide and implement code signing and a trustworthy update/release process.
- Complete end-to-end acceptance against all 18 capability divisions.

No changes were made to `main`, and no installer was published or promoted by this audit.

## 7. Stage A disposition

**Repository inspection and baseline selection: complete.**  
**Product vision and acceptance principles: recorded in [STATIC_VISION.md](STATIC_VISION.md).**  
**Implementation, security, integration, and release gaps: documented above.**  
**Runtime validation on the user's MSI laptop: pending and intentionally not claimed as complete.**

Stage B should begin from this audited candidate line and first strengthen the natural-language coordinator/task-execution architecture, while preserving the Stage A permission model. Encrypted persistence must be treated as a blocking security milestone before expanding memory use.
