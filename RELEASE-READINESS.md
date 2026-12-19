# Release readiness • 1.0.0 candidate • 19 December 2026

**Hold release and deployment.** The installed wheel passed 299 checks. Two additional tests failed during setup because this managed sandbox denies TCP socket creation. No tests were skipped. Image execution, conventional branch coverage, dependency audit and actionlint remain unverified. The templates leave publication disabled and require a reviewed image digest.

## Evidence from this workspace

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

- Lock consistency passed. Frozen development sync installed 23 packages, followed by two hash-checked build and lint tools. The runtime export matched requirements.txt. A separate empty venv with `uv sync --frozen --no-install-project --no-dev` installed 13 runtime packages. Wheel installation and `uv pip check` passed in both environments. A standalone offline `uv pip install --require-hashes -r requirements.txt` into the empty venv failed because the local simple index lacked anyio. Frozen sync had the lock metadata and cached artifacts. Docker's pip wheelhouse installation remains untested.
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
| P04 | Local pass. test_config_rejected, test_modes_symlinks, test_synology_example, test_signal_interrupt, test_disabled_during_scan, test_tls_keylog_forbidden and test_key_rotation_with_symlink_rejected. Real remote key rejection still needs T02. |
| S01 | Pass. test_lifecycle_window_and_delay, test_full_history and test_full_withdrawal_and_readd cover delay, identity, re-entry, withdrawals and empty output. |
| S02 | Pass. test_reordered_duplicate_stability and test_lifecycle_window_and_delay cover ordering, byte stability, unchanged checks and config updates. |
| S03 | Pass with fault injection and real pipe transport. test_crash_boundaries, test_pending_retry_with_private_tracking_variant, test_local_crash_recovery and test_restricted_pipe. The real SSH interruption remains under T02. |
| S04 | Pass. test_backup_and_guard, test_migration_rollback, test_backup_failure_removes_incomplete_copy, test_corrupt_state_never_transfers, test_missing_schema_column_prevents_transport and test_damaged_pending_metadata. |
| S05 | Pass locally. test_schedule_health, test_scheduler_single_instance, test_scheduler_rechecks_between_ticks, test_signal_interrupt and test_process_isolation. |
| T01 | Pass. test_exact_files, test_bad_arguments, test_argv, test_local_atomic, test_private_copy and test_process_isolation. |
| T02 | **Partial.** test_restricted_pipe passed with real rsync 3.5.0-g41cb6b71 protocol 32 and Fedora's /usr/share/doc/rsync/support/rrsync, -wo -no-del -munge. Checked dry run, 0644, same-size/mtime checksum transfer, reverse read, parent and delete denials, killed transfer and successful replacement. Fedora rejected ./ as unsafe, so the fixed destination is the equivalent current directory spelled `user@host:.`. OpenSSH client 10.2p1 was available. test_sshd_rrsync failed before starting the listener. |
| T03 | **Partial.** Apache 2.4.68 test_apache_configtest passed with the vhosts and CGI/rewrite modules, omitting Listen. test_apache failed before HTTP requests. Actual aliases, handler isolation, denial paths, headers, symlink tests and conditional responses still need loopback verification. PHP and the live vhost merge have not been exercised. |
| F01 | Pass on generated bytes. test_format_contract and test_modified_bundle_rejected plus cross-format validation during every ordinary render, including the empty case. |
| C01 | **Blocked at runtime.** test_compose_hardening passed YAML assertions only. Compose config, Docker smoke, mounted secret protections, persistence, resource limits and recreation in the container are unverified. |
| C02 | **Partial.** test_release_guards, test_release_workflows and test_promotion_only_copies_scanned_index passed offline, including YAML parsing, Bash syntax and simulated promotion. Six action.yml blobs matched at their pinned SHAs and annotated version tags. The Docker index and both runtime digests were checked in [upstream metadata](docs/release.md). Image pull, build, CPU compatibility, scans and hosted promotion are unverified. |
| O01 | Offline walkthrough passed, including the disabled Synology TOML with disposable keys. [Operations](docs/operations.md), [Synology](deploy/synology/README.md), [server](deploy/server/README.md) and [weblog snippet](examples/blog-links.html) are ready for operator review. Real paths, UI, account, certificates and routes remain assumptions. |

## Independent review and remediation

A separate reviewer initially reproduced two failed pending-retry cases. An excluded tracking variant with a long fbclid lost its canonical key. A veto-only path now suppresses the clean copy without making the unsafe URL eligible. Both list and AI-tag regressions pass. Other confirmed defects led to full SQLite schema checks before transfer, revalidation of scheduler inputs and credential permissions, refusal of TLS key logging, canonical bytes plus parsed output checks, and same-filesystem temporary siblings for local replacements. SIGKILL no longer leaves an extra file inside local output. See test_review.py and the state, CLI, API, transport and renderer regressions. Do not infer live safety from these synthetic cases.

## Open gates and operator handoff

1. The sandbox returns `PermissionError: [Errno 1] Operation not permitted` when creating an IPv4 socket, including loopback. sshd is also absent. Run the complete suite with a non-root isolated account on a disposable runner with loopback, maintained sshd, rsync/rrsync and Apache. Confirm source-IP enforcement, pinned authentication, forwarding denial, symlink isolation and interrupted replacement. No production access is needed.
2. Obtain Python 3.13, Docker with Compose v2, rootless Podman, platform runners or QEMU, actionlint, coverage.py and pip-audit. Network downloads via the shell are restricted. The coverage wheel is absent from cache. Run [the full build and release checks](docs/release.md), including both exact candidate manifests, before any promotion. Require working scans, SBOMs, provenance, attestation verification and matching promoted digests. No GHCR image, remote CI run, release or attestation is claimed.
3. Before any later authorised deployment verify the [v0.36.0 contract and scopes](docs/compatibility.md), both persistent private controls, full historical and future exposure, title and URL sensitivity, DSM ACLs and mounts, tailnet grants and route, ordinary OpenSSH endpoint and independent host fingerprint, Apache merge, DNS/TLS, cookies, public feed checks and main-blog discovery and visible subscription links. Keep the scheduler stopped until those prerequisites and deliberate enablement. A server administrator must handle urgent removal during failure. Per-file replacement may leave mixed generations and subscribers retain copies.
4. The supplied workspace has no usable Git metadata. No repository was initialized, committed or pushed. Only synthetic inputs and local temporary services or processes were used for application tests. Public upstream references were read for verification. No live account, NAS, deployment server, DNS, weblog or registry was modified.
