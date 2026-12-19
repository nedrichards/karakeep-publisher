# Contributing

Use a private Linux checkout and synthetic accounts only. Read [AGENTS.md](AGENTS.md) and the [specification index](docs/specifications/README.md) first. Keep code GPL-3.0-only, add the SPDX identifier and accompany behavioural changes with failing regression cases. Never contribute private configuration, raw API dumps, release credentials, SQLite data or logs.

Use [the locked install](README.md#try-it-offline) in a clean Python 3.13 environment. Fedora Toolbx is suitable for Python work. See [build and release](docs/release.md) for tool versions, hash regeneration, the coverage run, security audit, Docker and Podman commands. Rebuild and reinstall the wheel with `uv pip install --reinstall --no-deps dist/*.whl` after changes. To test source directly during development use `PYTHONPATH=src python -m pytest tests/unit`.

Run the following with the installed wheel from the project root

```sh
ruff check .
ruff format --check .
mypy src
python -m pytest -q tests/unit tests/container
python -m pytest -q tests/integration
python tests/measure_scan.py
```

The unit marker includes the synthetic CLI walkthrough, malicious responses and crash injections. The container marker checks release definitions and scripts. The actual image gate requires the separate Docker smoke command. Integration needs the disposable [server harness](deploy/server/README.md). Missing prerequisites are failures. Do not run the service harness on production hosts. A focused offline subset when loopback is unavailable is

```sh
python scripts/check_branches.py tests/unit tests/container tests/integration/test_pipes.py tests/integration/test_server.py::test_apache_configtest
```

This supplementary trace pairs each explicit if/for/nonconstant while header with entry into its body or fallthrough. It measures source decisions in the main process. It does not count subexpressions, exception edges, comprehensions or child processes. Keep the standard coverage.py branch report in CI. Never count a filtered test as passing.

Dependabot groups uv-managed Python updates and Actions updates weekly. Its pip updater is limited to the separate Ruff tool lock. Regenerate `requirements.txt` from `uv.lock` when runtime packages change; keep the build backend pin aligned across `pyproject.toml`, `build.in` and `build.txt`. Run the documented hash-generation commands for both tool locks and review their changes together.

Before proposing a release, update the [readiness report](RELEASE-READINESS.md). Review adversarial cases, dependency changes, the API contract, rollback, platform inventories and all open blockers. Do not publish through a PR.
