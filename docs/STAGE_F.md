# STATIC Stage F — Production readiness

Stage F hardens configuration, adds an automated dependency vulnerability check, and defines the release/operational acceptance boundary. It does not claim that STATIC is a certified secure product or that the target MSI laptop has been tested.

## F.1 Configuration hardening

- API host configuration accepts loopback addresses only. Non-loopback binds are rejected.
- Ollama must be on the same device. Remote hosts, embedded URL credentials, malformed ports, query strings, and fragments are rejected.
- Log levels are normalized and restricted to CRITICAL, ERROR, WARNING, INFO, or DEBUG.
- Invalid settings fail during configuration loading rather than silently falling back to a weaker mode.

These checks reduce accidental exposure and malformed configuration. They do not authenticate local API callers or protect against another process running as the same Windows user.

## F.2 Dependency hygiene

The CI security job installs the application and optional extras, upgrades the runner-provided setuptools, removes the editable project metadata, then runs pip-audit against the resolved third-party environment. A vulnerability finding fails that job and must be reviewed before release. The project does not yet ship a fully pinned, hash-locked dependency set, so this is not a reproducible software bill of materials. The initial audit found vulnerable versions of Pillow, pypdf, pytest, and setuptools. pypdf and pytest constraints were raised and setuptools is upgraded in CI. Pillow remains at the latest published 13.0.0 line; the audit narrowly ignores CVE-2026-137940 because it concerns Pillow ImageMath integer divide/modulo operations on crafted TIFF data, while STATIC accepts JPEG, PNG, and WebP only and does not call ImageMath. This is a temporary documented exception, not a claim that Pillow 13.0.0 is patched. Remove the exception when a fixed published Pillow release is available.

## F.3 Operational safeguards

- Keep the API on loopback. It is unauthenticated and is not suitable for LAN, public, or multi-user deployment.
- Keep Ollama local. Do not put credentials in its URL.
- Memory and task history remain opt-in. SQLite is not encrypted at rest.
- Keep backups of any saved conversations or task history that matter to you; uninstall intentionally preserves per-user data.
- Emergency Stop blocks new protected requests and cancels supported task work, but does not forcibly terminate an inference already running or close applications already launched.
- Voice, window inspection, research, and desktop capabilities remain opt-in/explicit. No wake-word or always-on microphone is introduced.
- The installer is unsigned. A checksum can detect accidental corruption only when the checksum itself is obtained through a trusted channel; it does not establish publisher identity.

## Automated acceptance configured in CI

- Configuration validation tests cover allowed and rejected values.
- Linux and Windows lint, formatting, and automated test suites run on pull requests.
- Windows CI imports the desktop launcher and microphone adapter.
- The separate Windows packaging workflow builds the portable executable and per-user installer, then performs hosted-runner install, launch, upgrade, and uninstall checks while verifying user configuration is preserved. It generates SHA-256 checksums for the executable and installer.
- Dependency audit checks known vulnerabilities in the resolved third-party dependency environment, with the explicitly documented temporary Pillow advisory exception.
- Gitleaks scans checked-out files and the complete Git history on pushes and pull requests; the workflow fetches full history and pins the scanner action and scanner version.

The initial runner-allocation failures were resolved after the repository became public. The final Stage F revision passed Linux, Windows, and dependency-audit jobs. The cumulative Windows package workflow built the executable and installer, passed hosted-runner install, launch, upgrade, and uninstall tests, and published SHA-256 checksums as an Actions artifact. A separate full-history Gitleaks job has now been added; its result must pass before the public-history security review is marked complete.

## Required target-device acceptance (not completed by CI)

On the target Windows 11 laptop, before treating a build as a daily-use release:

1. Install the chosen local Ollama build and a model that fits available system/GPU memory. Confirm STATIC reports provider availability and can complete a local chat.
2. Confirm the API listens only on loopback and that a non-loopback STATIC_HOST configuration is rejected.
3. Launch the packaged installer as a standard user; launch STATIC, close it cleanly, relaunch it, and uninstall. Confirm user data is preserved as documented.
4. Check the Tk UI at the laptop's display scaling and resolution; exercise New chat, Regenerate reply, Export chat, and keyboard shortcuts.
5. Test microphone permission, push-to-talk start/release/cancel, transcript insertion, local speech playback, and Stop speech. Verify no transcript is sent until Send is pressed.
6. Test image, screenshot, and document flows with non-sensitive sample content; confirm previews and explicit Send are required.
7. Test window inspection and allowlisted app launch only after enabling the feature; confirm preview/confirmation and Emergency Stop behavior.
8. Test Emergency Stop and explicit re-arm across application restart. Confirm saved data is not unexpectedly removed.
9. Verify NVIDIA driver/CUDA/CTranslate2 compatibility and observe GPU/CPU memory use with the intended local model. Do not assume a model fits solely from its advertised parameter count.
10. Review Windows Defender/SmartScreen behavior and the unsigned-installer warning before deciding whether to run the package.

Record the STATIC version, installer SHA-256, Windows build, GPU driver, Ollama version, model name, and pass/fail notes when performing this acceptance.

## Explicitly deferred

- API authentication, CSRF/origin protections, rate limiting, and multi-user isolation.
- Encryption at rest for SQLite and local exports.
- Code signing and publisher identity verification.
- Fully pinned/hash-locked dependencies and a generated SBOM.
- Automatic update delivery, rollback, and signed update manifests.
- Formal penetration testing, security certification, and hardware acceptance.
- Forced cancellation of in-flight Ollama inference and already-launched applications.

**Stage F engineering completion is not a claim of production certification or final release approval.**