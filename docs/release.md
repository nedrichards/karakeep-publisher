# Release maintenance

[Release readiness](../RELEASE-READINESS.md) records the current public image and verified deployment. Operators can use the [upgrade runbook](operations.md#upgrade-and-back-up) for a pinned image update.

## Tests and dependency updates

[CI](../.github/workflows/ci.yml) tests the installed wheel on the Python 3.15 baseline and runs linting, branch coverage, loopback SSH and Apache integration, secret scanning and the dependency audit. Native AMD64 and ARM64 jobs build, smoke and scan the Python 3.15 Docker image and check rootless Podman startup. The weekly run checks current dependencies and base packages. Ordinary CI never pushes an image or touches the live deployment.

Use the [contributor commands](../CONTRIBUTING.md) for local tests. The container smoke harness in [`tests/container/smoke.py`](../tests/container/smoke.py) covers hardening, an isolated 50,000-link synthetic scan and persisted state. Use a disposable Linux runner for the loopback service tests.

For Python dependencies, update the pins in `pyproject.toml` and run `uv lock` or use `uv lock --upgrade-package NAME` for a targeted transitive update. Runtime, development, build and bootstrap tools share `uv.lock`. CI and the image builder install uv from the wheel hashes in the lock. The builder exports hashed build and runtime requirements. Sync the build group and use `uv build --no-build-isolation` to build with the locked backend. Review the Dependabot changes, package hashes and any public suffix data changes before merging.

## Publish a new image

1. Merge the reviewed source with green CI. Align the package version, CLI version, Dockerfile default and changelog before pushing a new protected `vX.Y.Z` tag from `main`.
2. Use the [protected release workflow](../.github/workflows/release.yml). It builds a fresh candidate, applies all available Debian stable and security updates, and runs native smoke and Trivy scans on both candidate platform digests. The [standing Debian risk acceptance](debian-stable-risk-acceptance.json) covers unresolved Debian stable OS findings on a fully updated image. Missing update proof and high or critical findings outside that scope block release.
3. Approve the `ghcr` environment only after its required checks. GitHub signs the index and the workflow promotes that same digest after verifying provenance. Treat published version tags as immutable. If promotion is partial, inspect mappings before reconciling any alias and leave the version tag intact.
4. Record the new index, attestation and checksummed platform evidence in [Release readiness](../RELEASE-READINESS.md). Confirm public pulls and provide the digest for the NAS. Deploy by digest without a registry token on the NAS. Publication of a new container does not update an installed publisher.

To check a recorded release digest on a trusted workstation:

```sh
ref="ghcr.io/nedrichards/karakeep-publisher@sha256:${PUBLISHER_DIGEST:?set verified hex}"
docker buildx imagetools inspect "$ref"
gh attestation verify "oci://$ref" -R nedrichards/karakeep-publisher
```
