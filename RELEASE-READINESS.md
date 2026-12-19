# Release readiness • 1.0.0 candidate • 19 December 2026

**Hold GHCR release and deployment. Source publication is authorised.** [Hosted CI](https://github.com/nedrichards/karakeep-publisher/actions/runs/50537208975) passed all 337 tests with zero skips, standard branch coverage, actionlint, source secret scanning and dependency auditing. Docker image builds, hardened Compose smoke tests, image scans and rootless Podman builds passed on native AMD64 and ARM64. The images had no fixable HIGH/CRITICAL findings under the configured policy; 283 OS findings per architecture remain recorded for later release review. The Release workflow is disabled, no image was published and deployment templates still require a reviewed image digest.

## Hosted verification

The maintainer now accepts unresolved Debian stable OS findings provided every available stable/security package update is installed. The [dated record](docs/debian-stable-risk-acceptance.json) and [updated preflight](docs/release-preflight.md) define the scope and review date. The release build now performs a full upgrade and must prove no held packages or pending changes on both architectures. Those new build/release gates remain to be executed; bookmark publication is still disabled.

The [subsequent release preflight](docs/release-preflight.md) verified both final-run artifact checksum sets and found 60 HIGH and one CRITICAL OS package finding per architecture among the 283 reports. No risk exceptions have been approved. The maintainer's conditional release/deployment permission does not satisfy these open gates; private deployment configuration and historical privacy review are also outstanding. Bookmark publication must remain disabled.

The public [source repository](https://github.com/nedrichards/karakeep-publisher) contains the reviewed source, synthetic fixtures and GPL-3.0-only licence metadata. See [public source review](docs/public-source-review.md). GitHub secret scanning and push protection are enabled, private vulnerability reporting is enabled, and default Actions credentials are read-only with PR approval disabled. Gitleaks found no secrets in the full source history. No production credentials are configured for these checks.

Ubuntu 24.04 runners used Python 3.13.18, Docker Engine 28.0.4, Compose 2.38.2 and rootless Podman 4.9.3. The installed wheel passed all 337 unit, packaging and integration checks. The genuine loopback SSH/rrsync and Apache tests now execute; these tests were previously blocked locally. Ruff lint/format, strict mypy, lock/export consistency, sdist/wheel building, installation and dependency checks passed. Pip-audit reported no known vulnerabilities after upgrading the transitive filelock dependency from 3.32.7 to 4.7.0. The image scan also exposed vulnerable libraries vendored inside pip in the base image; the final runtime now removes pip and ensurepip's bundled wheel after installation, with smoke assertions and no scanner exclusions.

[PR #12](https://github.com/nedrichards/karakeep-publisher/pull/12) consolidated the initial overlapping Dependabot updates after all five CI jobs passed. The verified set includes HTTPX 0.29.0, mypy 2.5.0, PyYAML 6.0.5, uv-build 0.13.16, Ruff 0.17.7, refreshed certifi/charset-normalizer/idna/urllib3 and setup-uv v10.4.2 at its verified upstream commit. Future Python and Actions changes are grouped weekly; pip updates only Ruff, while uv owns project dependencies. The regression check verifies updater ownership and matching build/tool pins.

Coverage.py reports 97% combined statement/branch coverage. The separate acceptance gate checks branch outcomes individually: policy 40/40, API 111/112, configuration 26/26, state 47/48, orchestration 21/22 and transport 34/36. Each exceeds 90%. Doctor and CLI coverage is lower and remains visible in the full report.

Each Docker job scans the same local image ID used by its smoke test. Per-architecture Actions artifacts contain SPDX SBOMs, OS package inventories, image metadata, complete vulnerability reports and SHA256SUMS. These are local image IDs, not published registry manifests or release attestations. OS findings without a vendor fix are retained; passing the fixable HIGH/CRITICAL gate does not waive their review before any later release.

The full hardened smoke includes a non-root UID, read-only root/config/secrets, dropped capabilities, no-new-privileges, no external networking, persistent state through recreation, a 256 MiB memory limit and 0.5 CPU limit. With the refreshed dependencies, the 50,000-link synthetic scan completed in 13.50 seconds with 75,708 KiB peak child RSS on AMD64 and 10.89 seconds with 74,952 KiB on ARM64. It made two 500-page passes and published 50 links into disposable local output, using in-process response generation. This does not measure real network throughput or the NAS CPU. Rootless Podman builds and hardened CLI startup are separate checks; Compose lifecycle tests use Docker.

## Initial sandbox evidence, before hosted CI

Linux x86_64, Fedora 44 Toolbx, uid 1000, Python 3.14.7, SQLite 3.51.2, uv 0.13.9, uv-build 0.9.20, Ruff 0.17.6, mypy 1.20.2, pytest 9.2.0, PyYAML 6.0.3, HTTPX 0.28.1 and tldextract 5.4.0. Python 3.13 is the image and CI target. No 3.13 interpreter was installed locally.

Followed the [README](README.md) installation in a local virtual environment with a writable copy of the existing uv cache under /tmp and offline mode. These are the reproducible commands from the project root. For a new connected workstation install Python 3.13 and uv first. An offline run needs the same artifacts cached locally.

```sh
uv lock --check
uv sync --frozen --no-install-project
. .venv/bin/activate
uv pip install --require-hashes -r build.txt -r lint.txt
ruff check .
ruff format --check .
mypy src
uv build --no-build-isolation
uv pip install --reinstall --no-deps dist/*.whl
uv pip check
karakeep-publisher --help
karakeep-publisher --version
python -m pytest -q tests/unit/test_walkthrough.py -s
python -m pytest -q --tb=short
python scripts/check_branches.py tests/unit tests/container tests/integration/test_pipes.py tests/integration/test_server.py::test_apache_configtest
python tests/measure_scan.py
```

- Lock consistency passed. Frozen development sync installed 23 packages, followed by two hash-checked build and lint tools. The runtime export matched requirements.txt. A separate empty venv with `uv sync --frozen --no-install-project --no-dev` installed 13 runtime packages. Wheel installation and `uv pip check` passed in both environments. A standalone offline `uv pip install --require-hashes -r requirements.txt` into the empty venv failed because the local simple index lacked anyio. Frozen sync had the lock metadata and cached artifacts. Hosted Docker builds subsequently verified the pip wheelhouse installation.
- Ruff check and format check passed. Strict mypy passed on 11 source files. The sdist built and produced an installable wheel, with GPL-3.0-only metadata, full LICENSE and notices verified. CLI version 1.0.0 and help passed.
- Local wheel SHA256 was `207dfaaa045fd3208bda7bab8dbcc8e9bdd6683b9159ed502640c0dd0a42ba48`. Local sdist SHA256 was `490318119b3518990d5a105788c7fa2b6838b06fc74e206a62dec5fc3e28e8e5`. These identify the local build only.
- Full installed-wheel pytest result was **299 passed, 2 failed in 2.43 seconds**, 301 collected, zero skipped. The passing subset has 291 unit cases, six packaging definition checks and two integration cases. The walkthrough is included in this total. It used the checked-in synthetic account, temporary secret, in-process HTTP transport, config, state and local delivery. It exercised disabled publication, both doctor modes, summary, private full JSON, generation, enable, transfer, unchanged check, health, status, backup and a failed scan preserving the public files.
- The supplementary [if/loop trace](scripts/check_branches.py) on that passing subset recorded policy 40/40, API 110/112, state 47/48, orchestration 21/22, transport 34/36, config 25/26 and render 11/12 outcomes. This measures explicit source decisions only. It omits expression branches, child processes and exception paths. An exploratory CPython bytecode trace also counted interpreter-generated branches and produced lower figures. Neither is a coverage.py result. Run the [standard branch report](docs/release.md) and review the 90% target before release.
- The installed wheel processed 50,000 short synthetic links, 500 pages per pass, two full account passes and one three-file local publication of 50 links in 5.55 seconds with 78,952 KiB peak process RSS. The separate runtime-only environment measured 5.60 seconds and 80,072 KiB. These host runs use in-memory response generation, no real network and no container CPU or memory limits. Long URLs, descriptions, large tags, many tombstones or full-history review can require more resources.

## Acceptance matrix

Test functions below live under [tests/unit](tests/unit), [tests/integration](tests/integration) and [tests/container](tests/container).

| ID | Result and representative evidence |
|---|---|
| A01 | Pass on synthetic API. test_union_and_window, test_invalid, test_failures, test_changed exercise both mandatory controls, request shape, no redirects, role and tag identity. |
| A02 | Pass. test_malformed, test_invalid_required_fields, test_bounds_and_cursor, test_deadline, test_wrong_media_type_or_encoding, test_empty_verified_account and test_recovery. |
| A03 | Pass. test_union_and_window, test_full_history, test_full_withdrawal_and_readd and test_pending_retry_with_private_tracking_variant. |
| P01 | Pass locally. test_private_walkthrough, test_individual_unsafe, test_process_isolation, test_cli_boundaries and both independent retry cases inspect staging, logs, state or delivered bytes for canaries. |
| P02 | Pass on tested URL policy. test_veto, test_canonical, test_unsafe_tracking_only_veto, test_tracking_flood_preserves_functional_veto and test_account_path_variants. No destination lookups. |
| P03 | Pass. test_text, test_format_contract and test_modified_bundle_rejected cover Unicode, markup, XML text, JSON and tampered output. |
| P04 | Pass on synthetic and disposable-service tests. test_config_rejected, test_modes_symlinks, test_synology_example, test_signal_interrupt, test_disabled_during_scan, test_tls_keylog_forbidden and test_key_rotation_with_symlink_rejected. T02 verifies real SSH host/key rejection on loopback. |
| S01 | Pass. test_lifecycle_window_and_delay, test_full_history and test_full_withdrawal_and_readd cover delay, identity, re-entry, withdrawals and empty output. |
| S02 | Pass. test_reordered_duplicate_stability and test_lifecycle_window_and_delay cover ordering, byte stability, unchanged checks and config updates. |
| S03 | Pass with fault injection, real pipes and disposable SSH. test_crash_boundaries, test_pending_retry_with_private_tracking_variant, test_local_crash_recovery, test_restricted_pipe and test_sshd_rrsync. |
| S04 | Pass. test_backup_and_guard, test_migration_rollback, test_backup_failure_removes_incomplete_copy, test_corrupt_state_never_transfers, test_missing_schema_column_prevents_transport and test_damaged_pending_metadata. |
| S05 | Pass locally. test_schedule_health, test_scheduler_single_instance, test_scheduler_rechecks_between_ticks, test_signal_interrupt and test_process_isolation. |
| T01 | Pass. test_exact_files, test_bad_arguments, test_argv, test_local_atomic, test_private_copy and test_process_isolation. |
| T02 | Pass on disposable services. test_restricted_pipe and hosted test_sshd_rrsync verify host pinning, wrong-key and wrong-source rejection, dry run, 0644 files, shell/forward/read/parent/delete denials, munged symlink isolation, interrupted transfer and replacement. The harness waits for the interrupted receiver's sessions and temporary file to drain before retry. The fixed destination is `user@host:.`. Production StrictModes, account policy and tailnet routing remain deployment checks. |
| T03 | Pass on the disposable Apache/CGI/rewrite harness. test_apache_configtest and test_apache verify aliases, MIME types, headers, HEAD/conditional GET, forbidden methods and paths, handler isolation, symlink denial and independent blog files. PHP and the live vhost merge remain untested. |
| F01 | Pass on generated bytes. test_format_contract and test_modified_bundle_rejected plus cross-format validation during every ordinary render, including the empty case. |
| C01 | Pass on native AMD64 and ARM64 Docker. Compose validation and smoke verify CLI/API operation, UID, read-only filesystem and mounted secrets, dropped caps, no ports/socket/external network, persistence and recreation within the configured resource limit. See hosted evidence for the workload and memory measurement. |
| C02 | Source/image checks pass; release checks deferred. actionlint, test_release_guards, test_release_workflows, test_promotion_only_copies_scanned_index, test_ci_tool, test_image_scan and test_branch_gate pass. Native Docker and rootless Podman builds/startup pass on both architectures; both Docker images have scanned inventories. Actual GHCR index creation, provenance, attestation verification, promotion and DSM/older-CPU compatibility remain separate. |
| O01 | Offline walkthrough passed, including the disabled Synology TOML with disposable keys. [Operations](docs/operations.md), [Synology](deploy/synology/README.md), [server](deploy/server/README.md) and [weblog snippet](examples/blog-links.html) are ready for operator review. Real paths, UI, account, certificates and routes remain assumptions. |

## Independent review and remediation

A separate reviewer initially reproduced two failed pending-retry cases. An excluded tracking variant with a long fbclid lost its canonical key. A veto-only path now suppresses the clean copy without making the unsafe URL eligible. Both list and AI-tag regressions pass. Other confirmed defects led to full SQLite schema checks before transfer, revalidation of scheduler inputs and credential permissions, refusal of TLS key logging, canonical bytes plus parsed output checks, and same-filesystem temporary siblings for local replacements. SIGKILL no longer leaves an extra file inside local output. See test_review.py and the state, CLI, API, transport and renderer regressions. Do not infer live safety from these synthetic cases.

## Open gates and operator handoff

1. Source-only CI now provides the complete installed-wheel suite, loopback service tests, standard coverage, audits and native Docker/Podman checks that the sandbox could not run. All service inputs, keys and state are disposable synthetic fixtures.
2. Before the conditionally authorised GHCR release, close the [release preflight](docs/release-preflight.md) security gates, configure main/tag protections and the approved release environment, re-enable the Release workflow deliberately and run the [release checks](docs/release.md) on both exact candidate manifests. Require BuildKit SBOM/provenance, verified attestations and matching promoted digests. No GHCR image, release or attestation exists from this work. Confirm actual DSM engine and DS218+ CPU compatibility during hardware acceptance.
3. Before any later authorised deployment verify the [v0.36.0 contract and scopes](docs/compatibility.md), both persistent private controls, full historical and future exposure, title and URL sensitivity, DSM ACLs and mounts, tailnet grants and route, ordinary OpenSSH endpoint and independent host fingerprint, Apache merge, DNS/TLS, cookies, public feed checks and main-blog discovery and visible subscription links. Keep the scheduler stopped until those prerequisites and deliberate enablement. A server administrator must handle urgent removal during failure. Per-file replacement may leave mixed generations and subscribers retain copies.
4. Reviewed source was committed and pushed to the authorised public repository. Only synthetic inputs and disposable local/hosted services were used for application tests. No live account, NAS, deployment server, DNS, weblog or registry was modified. GHCR publication and deployment are conditionally authorised once gates pass; bookmark publication remains explicitly disabled pending privacy review and deployment configuration.
