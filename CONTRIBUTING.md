# Contributing

Use a private Linux checkout and synthetic accounts only. Read [AGENTS.md](AGENTS.md) and the [specification index](docs/specifications/README.md) first. Keep code GPL-3.0-only, add the SPDX identifier and accompany behavioural changes with failing regression cases. Never contribute private configuration, raw API dumps, release credentials, SQLite data or logs.

## Run tests locally

Use a clean Linux checkout with Python 3.15 and uv 0.13.9. Build and install the wheel before running the suite:

```sh
uv lock --check
uv sync --frozen --no-install-project --python 3.15
. .venv/bin/activate
uv pip install --require-hashes -r build.txt -r lint.txt
uv build --no-build-isolation
uv pip install --reinstall --no-deps dist/*.whl
ruff check .
ruff format --check .
mypy src
python -m pytest -q tests/unit tests/container
python -m pytest -q tests/integration
python tests/measure_scan.py
```

Use `PYTHONPATH=src python -m pytest tests/unit` for quick source tests. The container marker checks release definitions and scripts. To exercise a built Docker image, run `python3 tests/container/smoke.py karakeep-publisher:dev`. The [loopback tests](tests/integration/test_server.py) require a non-root test user, Apache, OpenSSH, rsync and rrsync on a disposable Linux runner. See [CI](.github/workflows/ci.yml) for the automated setup, image matrix and coverage gates. Missing prerequisites are failures. The supplementary offline subset runs without listeners:

```sh
python scripts/check_branches.py tests/unit tests/container tests/integration/test_pipes.py tests/integration/test_server.py::test_apache_configtest
```

This supplementary trace pairs each explicit if/for/nonconstant while header with entry into its body or fallthrough. It measures source decisions in the main process. It does not count subexpressions, exception edges, comprehensions or child processes. Keep the standard coverage.py branch report in CI. Never count a filtered test as passing.

Dependabot uses one weekly `uv` updater for project dependencies. It also checks GitHub Actions and the Docker base image weekly. Runtime requirements are exported from `uv.lock` during the image build. Maintain the separately hash-locked build and lint tools with the commands in `build.txt` and `lint.txt`. Keep the build backend pin aligned across `pyproject.toml`, `build.in` and `build.txt`, and the build-time uv version aligned with CI.

Before proposing a release, update the [readiness report](RELEASE-READINESS.md). Review adversarial cases, dependency changes, the API contract, rollback, platform inventories and all open blockers. Do not publish through a PR.
