# Building and releasing

Use a clean Linux checkout with uv 0.13.9 and Python 3.13. Start with the locked wheel and check the installed package.

```sh
uv lock --check
uv sync --frozen --no-install-project --python 3.13
. .venv/bin/activate
uv pip install --require-hashes -r build.txt -r lint.txt -r coverage.txt
ruff check .
ruff format --check .
mypy src
uv build --no-build-isolation
uv pip install --no-deps dist/*.whl
uv pip check
karakeep-publisher --version
python -m coverage run -m pytest tests/unit tests/integration tests/container
python -m coverage report
python -m coverage json -o .coverage.json
python scripts/check_coverage.py .coverage.json
actionlint
```

The service tests require the packages and unprivileged account described in the server guide. Use a disposable Linux runner. CI enforces at least 90% branch outcomes separately for policy, API, configuration, state, orchestration and transport. It scans the complete checkout history with pinned Gitleaks, redacts findings and disables inline allow comments. CI calls the pinned [PyPA audit action](https://github.com/pypa/gh-action-pip-audit/releases/tag/v1.1.0) separately from application installation. For a local equivalent with pip-audit available, export dependencies with `uv export --frozen --no-emit-project -o audit.txt` and run `pip-audit -r audit.txt -r build.txt -r lint.txt`. This contacts advisory services. The scanner is separate from the project environment.

For reviewed updates change direct pins, run `uv lock --upgrade` then `uv export --frozen --no-dev --no-emit-project -o requirements.txt`. Use the exact commands in the headers of build.txt and lint.txt to regenerate their independent, dependency-free tool locks. Keep uv_build aligned with pyproject. Pin the pure Python coverage wheel by its [PyPI SHA256](https://pypi.org/project/coverage/7.15.4/) and check dependency metadata on updates. Review PyPI metadata, hashes, PSL changes and all Dependabot diffs before merging. The original offline lock uses previously cached PyPI entries and wheel hashes, verified locally with uv lock --check and a frozen install. Recheck resolution in connected CI.

## Image gates

```sh
docker build --pull -t karakeep-publisher:dev .
docker run --rm karakeep-publisher:dev --help
python3 tests/container/smoke.py karakeep-publisher:dev
podman build -t karakeep-publisher:dev .
podman run --rm --network none --read-only --cap-drop ALL --security-opt no-new-privileges --tmpfs /tmp:mode=1777 karakeep-publisher:dev --help
```

The Docker Compose v2 smoke uses unique volumes, an internal loopback fixture without external networking, readonly secrets, a 256 MiB limit, a 50,000-link synthetic scan with measured child RSS and a second container to check persisted state. The large scan uses an in-process fake HTTP transport and its own temporary state; it does not exercise real network throughput. The pytest container marker runs static checks only. On Fedora run Podman from the host with your rootless account. For an isolated test folder use `--userns=keep-id:uid=10001,gid=10001` and suffix private bind mounts with `:ro,Z` or `:Z` for writable data. Never relabel shared or Synology data.

Ordinary CI builds and smokes Docker images on native AMD64 and ARM64 runners, then scans the same local image ID with Trivy. Each architecture produces an SPDX SBOM, OS package inventory, image metadata, vulnerability report and SHA256SUMS as Actions artifacts. Missing inventory, scanner failure or fixable HIGH/CRITICAL findings fail CI; unfixed findings remain in the report. No image is pushed. Separate jobs build with rootless Podman and exercise startup with a read-only filesystem, no network and all capabilities dropped on both architectures. These checks do not create or attest a release index.

The final image removes pip and ensurepip's bundled installer after the hash-checked offline installation and dependency check. Package installation happens during the image build. Container smoke checks verify the Python target, installed GPL metadata and absence of installer/build tooling. The initial image scan found fixable vulnerabilities in the base image's pip-vendored libraries; those unused copies are removed with pip, without scanner exclusions.

To inventory a locally tested Docker image, set `RUNNER_TEMP` to a private disposable tool directory, run `scripts/get-ci-tool.sh trivy`, then `python3 scripts/scan_image.py karakeep-publisher:dev "$RUNNER_TEMP/image-evidence"`. The evidence directory must not already exist. Keep these inventories separate from application state, responses and logs. Tool downloads support Linux AMD64 and ARM64 and verify both a pinned checksum manifest and its selected archive.

The Python 3.13 slim trixie OCI index pin comes from [Docker Official Images metadata](https://github.com/docker-library/repo-info/blob/master/repos/python/remote/3.13-slim-trixie.md), blob `87d45b31dd58354596388afb497272da943ba8ee`. It records Python 3.13.18 with linux/amd64 manifest `sha256:493c6c74ffc9a9c235ac232846b1fef2820e08dcdf3ac3218b31a9ca074ff66d` and linux/arm64/v8 manifest `sha256:fef1bf0551bb3484ded65b80d46c43ac63aad610c92c162baccf0350554ece72`. Confirm its index with `docker buildx imagetools inspect` on the exact FROM reference before release. Registry inspection was unavailable locally. Debian packages refresh from maintained repositories on clean builds. Expect security updates to change package versions and image bytes. Weekly CI rebuilds and audits without publishing. Review build logs, history, layers, platform SBOMs and scanner results. Verify no credentials entered the build context or provenance. The Python application uses no native tuning flags. Debian baseline binaries and portable wheels still require testing on the DS218+ CPU and its actual Container Manager version. Check ARM64 natively as in CI. If DSM cannot consume the attested index, pause and review compatibility and manifest mapping before any change.

## Protected release procedure

The repository's Release workflow is currently disabled. The maintainer conditionally authorised image publication and deployment once all release gates pass. The [release preflight](release-preflight.md) records unresolved security and delivery gates; no risk acceptance is implied. Bookmark publication remains explicitly disabled pending historical review and private deployment configuration. Source-only CI is authorised and does not require production credentials.

1. Enable secret scanning and push protection. Protect main with reviews and mandatory CI. Restrict creation, update and deletion of v* tags to release maintainers, review workflows and require approval on the ghcr environment for protected tags. Use read-only default permissions. Configure GHCR package linkage to this repository and enable attestations. Allow only reviewed action commits. Check runner availability including ubuntu-24.04-arm.
2. Reconcile the package version, CLI version, Dockerfile defaults, changelog and migration notes. Only a protected stable vX.Y.Z tag at a commit reachable from main starts release gates. No prerelease or PR promotion. Keep a single monotonically increasing series across releases. GitHub concurrency serializes release jobs and can replace pending runs, so wait for each release.
3. After CI, the workflow builds a unique candidate with [BuildKit attestations](https://docs.docker.com/build/ci/github-actions/attestations/). Never put secrets in build arguments. Both platform digests must pass smoke and Trivy OS/library inventory and scan. Missing results or fixable HIGH/CRITICAL findings stop promotion. No ignore file or exception path is provided. Review unfixed findings and document any deferred risk with CVE, owner, reason and expiry before approving the attestation environment. See [Trivy releases](https://github.com/aquasecurity/trivy/releases/tag/v0.77.0) and [actionlint releases](https://github.com/rhysd/actionlint/releases/tag/v1.7.12) for checksum manifest pins. Refresh both pins and test the downloaded tools deliberately.
4. [GitHub attest](https://github.com/actions/attest/releases/tag/v4.2.2) signs the index with OIDC. Storage records are disabled for this personal repository. The promotion job verifies provenance and checks package versions before copying the same index to X.Y.Z, sha-commit, X.Y and latest. It refuses equal or newer published versions. Verify each tag and its two platform digests independently. Registry tags are mutable and promotion is sequential. On partial failure stop, inspect every mapping and reconcile under maintainer review without overwriting the version tag. Keep other writers disabled.
5. Download per-architecture evidence, verify SHA256SUMS and archive exact digests, OS package versions, SBOMs and changelog with migration instructions. Publishing GitHub release notes and standalone artifacts requires separate authorization. Configure GHCR public visibility explicitly after review, then check anonymous pulls from a clean workstation. No PAT on the NAS. Pin the index digest and verify it again before upgrades.

```sh
ref="ghcr.io/nedrichards/karakeep-publisher@sha256:${PUBLISHER_DIGEST:?set verified hex}"
docker buildx imagetools inspect "$ref"
gh attestation verify "oci://$ref" -R nedrichards/karakeep-publisher
```

Attestation establishes provenance. The separate privacy, deployment and recovery gates still apply. No real package or attestation is asserted.
