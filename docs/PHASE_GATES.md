# Phase gates

A phase is complete only when its acceptance criteria are implemented, documented, and covered by automated tests. Tests are part of development; dedicated end-to-end testing on the target Windows laptop is deferred until all eight phases are implemented.

| Phase | Scope | Exit criteria |
|---|---|---|
| 1. Core foundation | API, coordinator, provider boundary, configuration, policy, tests, CI | Stable contracts; local provider adapter; fail-closed policy; loopback default; automated tests and CI |
| 2. Local AI intelligence | Ollama, model selection, prompt management, request handling | Local model discovery and exact selection; provider health; trusted prompt; conservative intent hints; robust errors; no model-controlled tools |
| 3. Memory and personalization | Opt-in local memory and conversation history | Explicit consent; local encryption/storage design; export/deletion; retention controls; privacy tests |
| 4. Research and multi-agent | Cited web research, File Hunter, specialist agents | Source provenance; untrusted-content isolation; read-only allowlists; bounded orchestration, timeouts, and budgets |
| 5. Voice intelligence | Speech input/output | Voice disabled by default; explicit push-to-talk session lifecycle; local processing; bounded audio; stop controls; no always-on capture or audio retention |
| 6. Windows desktop integration | Permission-gated app/window/file/system workflows | Narrow adapters; canonical path validation; per-action previews; explicit approval; no unrestricted shell |
| 7. JARVIS interface and experience | Desktop UI, task/model managers, settings, activity log | Accessible UI states; transparent activity; cancellable tasks; settings persistence; no hidden recording |
| 8. Security, integration, and optimization | Audit, emergency stop, recovery, packaging, performance | Threat-model review; audit trail; emergency stop; regression suite; safe recovery; packaging and hardware validation |

No phase is declared complete solely because a demo works. Hardware-specific model selection and performance validation happen on the target laptop after implementation is ready.
