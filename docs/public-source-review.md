# Public source review

The maintainer authorised a public `nedrichards/karakeep-publisher` repository and source-only GitHub Actions checks on 19 December 2026. Container registry publication, release tags and deployment remain separate work.

Before the first public push:

- Reviewed the 78 staged file paths. They contain application source, synthetic tests, dependency locks, documentation and deployment examples. Credentials, configuration with real values, state, logs, caches and built distributions are excluded.
- Confirmed the full GNU GPL version 3 text in `LICENSE`, the `GPL-3.0-only` expression and license-file declarations in `pyproject.toml`, SPDX headers on all Python source, tests and scripts, and the OCI licence label.
- Reviewed `THIRD-PARTY-NOTICES.md`. The application uses the Karakeep HTTP API and includes no Karakeep implementation code. Dependency distributions keep their own notices; binary redistribution and corresponding-source checks remain part of the later image release.
- Gitleaks 8.30.1 scanned the staged diff with its default rules, redaction and inline allow comments disabled: 494,214 bytes, no leaks. The scanner archive matched the checksum supplied by the official upstream release. An additional file scan found no private-key blocks, GitHub tokens or AWS access IDs.
- Ruff lint and formatting, strict mypy and the available installed-wheel test subset passed: 299 tests, zero skips. Loopback service and image execution checks still require CI.

Example domain names, the intended public subdomain and maintainer repository URLs are deliberately public configuration examples. Fixture IDs, API keys and privacy canaries are synthetic. These checks support source publication; they do not certify a production deployment or replace the release acceptance gates.
