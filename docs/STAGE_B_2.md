# Stage B.2 — planning, coding, and computer-assistance specialists

## Specialist directory

The task runtime now registers three additional specialists alongside the configuration-controlled web and file research agents:

- **Planning** creates a deterministic outline with checkpoints and verification guidance. It does not schedule work or run steps.
- **Coding** sends the bounded request to the configured local coordinator/model and returns a code proposal. It cannot write files, invoke a shell, install packages, or run tests.
- **Computer assistance** explains the existing fixed desktop allowlist and preview/confirmation path. It never launches an application or receives a desktop execution token.

## Shared contract

All specialists receive a validated request with a query capped at 1,000 characters and a result limit capped at 10. Results use one typed envelope containing status, summary, optional research sources, warnings, and an optional bounded proposal.

The task API advertises the research directory separately from task specialists. The coding specialist uses the selected local model; no cloud fallback is introduced.

## Safety boundaries

- A model-generated coding proposal is untrusted and must be reviewed and tested before use.
- A computer-assistance proposal is not an action or permission grant.
- Actual desktop launches continue to use the existing fixed application allowlist, short-lived preview token, and explicit UI confirmation.
- Specialist output is evidence/proposal data only; it is never parsed into executable commands or automatic permission grants.
