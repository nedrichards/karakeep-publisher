# Project specifications

These documents preserve the requirements used to build and review the publisher. They remain the acceptance baseline for maintenance. The current implementation notes and operator instructions live beside them in `docs/` and `deploy/`.

| Document | Requirement area | Current companion |
|---|---|---|
| [01 — Design](01-DESIGN.md) | Product, API boundaries, configuration and CLI contract | [Architecture](../architecture.md), [configuration](../configuration.md) |
| [02 — Privacy](02-PRIVACY.md) | Threat model, exclusion policy, URL and output safety | [Security](../security.md), [API compatibility](../compatibility.md) |
| [03 — State and output](03-STATE-AND-OUTPUT.md) | SQLite, retries, formats and recovery | [Architecture](../architecture.md), [operations](../operations.md) |
| [04 — Deployment](04-DEPLOYMENT.md) | Apache, Synology, SSH and Tailscale requirements | [Server](../../deploy/server/README.md), [Synology](../../deploy/synology/README.md) |
| [05 — Build and release](05-BUILD-RELEASE.md) | Packaging, image and CI/release requirements | [Build and release guide](../release.md) |
| [06 — Test acceptance](06-TEST-ACCEPTANCE.md) | Acceptance IDs and release gates | [Release readiness](../../RELEASE-READINESS.md) |
| [07 — Sources](07-SOURCES.md) | Upstream references to verify | [API compatibility](../compatibility.md), [release guide](../release.md) |

The numbered documents state required behavior. The companion guides describe implementation choices and current operator steps. When verification discovers a discrepancy, update the implementation, the affected specification or document the unresolved gate in `RELEASE-READINESS.md`. Do not mark an unmet requirement as passed.
