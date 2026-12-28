# Release readiness

**1.2.0 is published.** For setup and routine use, see [Operations](docs/operations.md).

| State | Evidence |
|---|---|
| 1.2.0 | [Release workflow](https://github.com/nedrichards/karakeep-publisher/actions/runs/52372720374) passed all source, native platform smoke and scan, attestation and promotion gates. Both platform evidence archives passed all 14 checksums. The published index attestation was verified with GitHub CLI. |
| 1.1.1 | [PR #15](https://github.com/nedrichards/karakeep-publisher/pull/15) fixes RSS quote escaping and refreshes existing feeds while preserving item IDs. The [protected release workflow](https://github.com/nedrichards/karakeep-publisher/actions/runs/51009879365) passed native smoke tests and scans on AMD64 and ARM64, signed the index and promoted the verified digest. All 14 platform evidence checksums matched. Anonymous registry requests verified both platform manifests and all promoted tags. |
| Previous released image | [v1.1.0](https://github.com/nedrichards/karakeep-publisher/tree/v1.1.0) passed the [protected release workflow](https://github.com/nedrichards/karakeep-publisher/actions/runs/50695946939), including native AMD64 and ARM64 checks, 357 tests and signed digest-preserving promotion. |
| Included in 1.1.0 | [PR #13](https://github.com/nedrichards/karakeep-publisher/pull/13) uses Karakeep save times and removes repeated feed text. The [feature CI run](https://github.com/nedrichards/karakeep-publisher/actions/runs/50689916831) passed all five jobs and 356 tests. A synthetic upgrade retained item IDs and refreshed the files once. [PR #14](https://github.com/nedrichards/karakeep-publisher/pull/14) groups links by UTC day in a railway departures layout. |

## Published image

Pin the public 1.2.0 index:

```text
ghcr.io/nedrichards/karakeep-publisher@sha256:ade387d68f48a9cabf3c872ac249d6323c50d9cafc8620afbe065ecd3d06c215
```

For rollback to 1.1.1, use this index:

```text
ghcr.io/nedrichards/karakeep-publisher@sha256:33e97504a2d99c016641eda2cd68dca086e016814019c85c2ecb177a39bdd50e
```

The [1.1.1 release run](https://github.com/nedrichards/karakeep-publisher/actions/runs/51009879365) contains the signed attestation and checksummed `release-amd64` and `release-arm64` evidence, including package inventories, patch proofs, SPDX SBOMs and scan reports under the standing Debian stable risk acceptance.

For rollback to 1.1.0, use this index:

```text
ghcr.io/nedrichards/karakeep-publisher@sha256:2ddea814c365023e8523b9267a788aaf534bfb02bfbe0137fd4f95591ccb3fec
```

The [signed attestation](https://github.com/nedrichards/karakeep-publisher/attestations/84328600) covers this index. The [release run](https://github.com/nedrichards/karakeep-publisher/actions/runs/50695946939) includes checksummed `release-amd64` and `release-arm64` artifacts with platform digests, SPDX SBOMs, installed package lists, patch proofs and full scan results. All 14 evidence checksums matched. Anonymous pulls verified both platform manifests and the version, minor, commit and latest tags. Both images used fully updated Debian 13.8. The 1.1.0 release evidence records the 22 unresolved OS CVEs accepted for that release. The [standing Debian stable policy](docs/debian-stable-risk-acceptance.json), confirmed on 21 December 2026, covers unresolved Debian stable OS findings when every rebuilt image installs all available stable and security updates. Fixable findings and application vulnerabilities remain outside that acceptance.

## Where the checks live

The public source is GPL-3.0-only. GitHub secret scanning and push protection are enabled, and CI scans the full Git history with Gitleaks. [Automated acceptance requirements](docs/specifications/06-TEST-ACCEPTANCE.md), [CI](.github/workflows/ci.yml) and the [protected release workflow](.github/workflows/release.yml) retain the repeatable checks for changed code and images. [Release maintenance](docs/release.md) describes their use for future versions.
