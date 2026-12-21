# Release readiness

**1.1.0 is published.** For setup and routine use, see [Operations](docs/operations.md).

| State | Evidence |
|---|---|
| Released image | [v1.1.0](https://github.com/nedrichards/karakeep-publisher/tree/v1.1.0) passed the [protected release workflow](https://github.com/nedrichards/karakeep-publisher/actions/runs/50695946939), including native AMD64 and ARM64 checks, 357 tests and signed digest-preserving promotion. |
| Included in 1.1.0 | [PR #13](https://github.com/nedrichards/karakeep-publisher/pull/13) uses Karakeep save times and removes repeated feed text. The [feature CI run](https://github.com/nedrichards/karakeep-publisher/actions/runs/50689916831) passed all five jobs and 356 tests. A synthetic upgrade retained item IDs and refreshed the files once. [PR #14](https://github.com/nedrichards/karakeep-publisher/pull/14) groups links by UTC day in a railway departures layout. |

## Published image

Pin the public 1.1.0 index for a fresh installation using that release:

```text
ghcr.io/nedrichards/karakeep-publisher@sha256:2ddea814c365023e8523b9267a788aaf534bfb02bfbe0137fd4f95591ccb3fec
```

The [signed attestation](https://github.com/nedrichards/karakeep-publisher/attestations/84328600) covers this index. The [release run](https://github.com/nedrichards/karakeep-publisher/actions/runs/50695946939) includes checksummed `release-amd64` and `release-arm64` artifacts with platform digests, SPDX SBOMs, installed package lists, patch proofs and full scan results. All 14 evidence checksums matched. Anonymous pulls verified both platform manifests and the version, minor, commit and latest tags. Both images used fully updated Debian 13.8. The 1.1.0 release evidence records the 22 unresolved OS CVEs accepted for that release. The [standing Debian stable policy](docs/debian-stable-risk-acceptance.json), confirmed on 21 December 2026, covers unresolved Debian stable OS findings when every rebuilt image installs all available stable and security updates. Fixable findings and application vulnerabilities remain outside that acceptance.

## Where the checks live

The public source is GPL-3.0-only. GitHub secret scanning and push protection are enabled, and CI scans the full Git history with Gitleaks. [Automated acceptance requirements](docs/specifications/06-TEST-ACCEPTANCE.md), [CI](.github/workflows/ci.yml) and the [protected release workflow](.github/workflows/release.yml) retain the repeatable checks for changed code and images. [Release maintenance](docs/release.md) describes their use for future versions.
