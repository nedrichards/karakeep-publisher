# Release preflight — 19 December 2026

**Image release is authorised after the stable-package and release gates pass. Keep bookmark publication disabled.** The maintainer explicitly accepts unresolved Debian stable OS findings if all available stable/security package updates are installed, matching the receiving server's Debian stable policy. Private deployment configuration and the full-history/exclusion-control review remain outstanding.

## Accepted Debian stable policy

The [dated acceptance record](debian-stable-risk-acceptance.json) names Nick Richards as owner, records the compatibility reason and lists the 22 HIGH/CRITICAL CVEs from the reviewed inventory below. Review is due by 18 January 2027. This covers only unresolved OS findings in a fully updated Debian 13 trixie image. Available fixes, unreviewed HIGH/CRITICAL CVEs and Python/application findings remain blocking. Complete reports remain visible; there is no scanner ignore file.

Debian confirms [trixie 13.8 is the current stable release](https://www.debian.org/releases/). The Dockerfile now uses the latest verified Python 3.13 slim trixie index, refreshes signed stable/security indexes with download failures treated as errors, upgrades all installed packages, installs the runtime tools and checks for held packages or any remaining simulated upgrade changes. The resulting UTC patch-status JSON is included in image evidence. Actual native build results must pass before tagging a release.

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

None has a `FixedVersion` in these original reports. The 61 HIGH/CRITICAL package findings represent 22 unique CVE IDs; shared source packages account for repeated findings across binary packages. The maintainer subsequently accepted these OS findings under the stable-package condition above. They are not reclassified as fixed or dismissed as inapplicable.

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

Repeat the complete native test/scan matrix after the full stable-package refresh. The dated acceptance supplies the CVEs, reason, owner and review date required by the specification. It does not cover missing stable/security updates or findings outside its scope.

## Remaining delivery gates

- Configure and verify main/tag protection and the reviewed release environment. The Release workflow remains disabled and no GHCR writes or release tags were made in this preflight.
- Exercise the exact multi-platform candidate, BuildKit SBOM/provenance, GitHub attestation verification, digest-preserving promotion and anonymous pulls after the release gates pass.
- Obtain deployment targets, private configuration, dedicated credentials and independently verified SSH host fingerprints. Verify DSM/CPU compatibility, API version, private controls, networking, server isolation and HTTPS with publication disabled.
- Complete the full historical privacy review before deliberately enabling bookmark publication. The maintainer explicitly requested that it remain disabled for now. Main-blog changes remain separate.

No actual Karakeep account, NAS or public deployment server was contacted. No production state, configuration or secrets were uploaded.
