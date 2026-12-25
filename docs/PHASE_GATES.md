# Phase gates

A phase is complete only when its acceptance criteria are implemented, documented, and covered by automated tests. Tests are part of development; dedicated end-to-end testing on the target Windows laptop is deferred until all planned phases are implemented.

| Phase | Scope | Exit criteria |
|---|---|---|
| 1. Core foundation | API, coordinator, provider boundary, configuration, policy, tests, CI | Stable contracts; local chat provider; fail-closed policy; loopback default; automated tests and CI |
| 2. Local intelligence | Opt-in local memory, allowlisted file search | Explicit memory controls; export/deletion; path-safe read-only search; privacy tests |
| 3. Research and agents | Cited web research, specialist agents | Source provenance; untrusted-content isolation; bounded orchestration; timeouts and budgets |
| 4. Voice | Speech input/output | Clear recording state; local processing preference; mute/stop controls; no always-on capture by default |
| 5. Windows integration and experience | Permission-gated workflows and desktop UI | Narrow adapters; per-action previews; scoped grants; audit trail; emergency stop |
| 6. Security and release readiness | Integration, packaging, performance | Threat-model review; regression suite; packaging; recovery behavior; hardware validation |

No phase is declared complete solely because a demo works. Hardware-specific model selection and performance validation happen on the target laptop after implementation is ready.
