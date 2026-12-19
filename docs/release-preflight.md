# Release preflight — 19 December 2026

**Hold image release and deployment. Keep bookmark publication disabled.** The maintainer conditionally authorised publication and deployment once everything is green and fixed. That condition is not met. The maintainer has no deployment aliases or private configuration yet and has not completed the full-history and exclusion-control review.

## What green CI establishes

The [successful main run](https://github.com/nedrichards/karakeep-publisher/actions/runs/50537746767) tested source commit `92e9e621322001998736cf8e012cc13f4a5b7f19`. Its installed-wheel suite, native AMD64/ARM64 Docker and rootless Podman jobs passed. The image gate rejects fixable HIGH/CRITICAL findings. It does not establish that all reported vulnerabilities are fixed or acceptable for release.

Downloaded both image evidence artifacts and independently verified every file against their SHA256SUMS. Each architecture reports the same counts:

| Severity | Package findings |
|---|---:|
| CRITICAL | 1 |
| HIGH | 60 |
| MEDIUM | 114 |
| LOW | 97 |
| UNKNOWN | 11 |
| Total | 283 |

None has a `FixedVersion` in these reports. The 61 HIGH/CRITICAL package findings represent 22 unique CVE IDs; shared source packages account for repeated findings across binary packages. No exception, applicability dismissal or risk acceptance is recorded.

## Required security review

| Source package | HIGH/CRITICAL CVEs requiring review |
|---|---|
| openssh | CVE-2026-60002 (scanner CRITICAL); CVE-2026-106553, CVE-2026-106555, CVE-2026-106583, CVE-2026-59999, CVE-2026-60000 |
| sqlite3 | CVE-2026-119373, CVE-2026-119374, CVE-2026-119379, CVE-2026-119586, CVE-2026-154739, CVE-2026-154740 |
| util-linux | CVE-2026-76642, CVE-2026-78408, CVE-2026-78409, CVE-2026-78410 |
| dpkg | CVE-2026-91094 |
| acl | CVE-2026-54369 |
| krb5 | CVE-2026-137717 |
| ncurses | CVE-2025-69720 |
| systemd | CVE-2026-16742 |
| perl | CVE-2026-9538 |

The installed OpenSSH client is `1:10.0p1-7+deb13u4`. The [Debian tracker for CVE-2026-60002](https://security-tracker.debian.org/tracker/CVE-2026-60002) currently lists that trixie version as vulnerable and `1:10.4p1-1` as the fixed version in unstable. Debian labels it a minor issue with no DSA for trixie. The [upstream release notes](https://www.openssh.org/releasenotes.html) document the maintained releases. Vendor priority and scanner severity differ; neither establishes applicability to this application. This client is used by the publisher, so the finding requires explicit review rather than an automatic exclusion.

Resolve relevant runtime package findings with a reviewed, maintained package strategy, repeat the complete native test/scan matrix and review the remaining findings individually. Any deferred risk must follow the specification's CVE, reason, owner and expiry requirements. The maintainer's conditional permission does not waive those requirements.

## Remaining delivery gates

- Configure and verify main/tag protection and the reviewed release environment. The Release workflow remains disabled and no GHCR writes or release tags were made in this preflight.
- Exercise the exact multi-platform candidate, BuildKit SBOM/provenance, GitHub attestation verification, digest-preserving promotion and anonymous pulls after the release gates pass.
- Obtain deployment targets, private configuration, dedicated credentials and independently verified SSH host fingerprints. Verify DSM/CPU compatibility, API version, private controls, networking, server isolation and HTTPS with publication disabled.
- Complete the full historical privacy review before deliberately enabling bookmark publication. The maintainer explicitly requested that it remain disabled for now. Main-blog changes remain separate.

No actual Karakeep account, NAS or public deployment server was contacted. No production state, configuration or secrets were uploaded.
