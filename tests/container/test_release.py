# SPDX-License-Identifier: GPL-3.0-only
"""Offline tests of immutable digest, release and CI gates."""

import re
import runpy
import subprocess
import tomllib
from pathlib import Path

import pytest
import yaml

pytestmark = pytest.mark.container
script = runpy.run_path("scripts/release.py")


def test_release_guards():
    assert script["version"]("v1.0.0", "1.0.0") == "1.0.0"
    for tag in ("v01.0.0", "1.0.0", "v1.0.0-rc1", "v1.0.1", "v1.0.0\n"):
        with pytest.raises(SystemExit):
            script["version"](tag, "1.0.0")
    assert script["newer"]("1.9.0", ["1.10.0"])
    assert script["newer"]("1.0.0", ["1.0.0"])
    assert not script["newer"]("1.0.0", ["latest", "0.9.9"])
    manifests = [
        {
            "platform": {"os": "linux", "architecture": arch},
            "digest": "sha256:" + str(i) * 64,
        }
        for i, arch in enumerate(("amd64", "arm64"))
    ]
    index = {"schemaVersion": 2, "manifests": manifests}
    with pytest.raises(SystemExit):
        script["platforms"](index)  # missing attestations
    manifests.extend(
        [
            {
                "platform": {"architecture": "unknown", "os": "unknown"},
                "digest": "sha256:" + str(i + 2) * 64,
                "annotations": {
                    "vnd.docker.reference.type": "attestation-manifest",
                    "vnd.docker.reference.digest": manifest["digest"],
                },
            }
            for i, manifest in enumerate(manifests)
        ]
    )
    assert set(script["platforms"](index)) == {"amd64", "arm64"}
    manifests.pop()
    with pytest.raises(SystemExit):
        script["platforms"](index)
    manifests.append(manifests[0])
    with pytest.raises(SystemExit):
        script["platforms"](index)


def test_release_workflows():
    for path in Path(".github/workflows").glob("*.yml"):
        data = yaml.load(path.read_text(), Loader=yaml.BaseLoader)
        assert data["permissions"] == {"contents": "read"}
        assert "pull_request_target" not in data["on"]
        if path.name == "ci.yml":
            assert "write" not in path.read_text()
        else:
            assert set(data["on"]) == {"push"}
            assert set(data["on"]["push"]) == {"tags"}
        for job in data["jobs"].values():
            for step in job.get("steps", []):
                if "uses" in step:
                    assert re.search(r"@[0-9a-f]{40}$", step["uses"])
                if "run" in step:
                    assert "${{" not in step["run"]
                    subprocess.run(
                        ["bash", "-n"], input=step["run"], text=True, check=True
                    )
    yaml.safe_load(Path(".github/dependabot.yml").read_text())
    subprocess.run(["bash", "-n", "scripts/get-ci-tool.sh"], check=True)


def test_compose_hardening():
    for path in ("deploy/synology/compose.yaml", "tests/container/compose.yaml"):
        service = yaml.safe_load(Path(path).read_text())["services"]["publisher"]
        assert "ports" not in service
        assert service["read_only"]
        assert service["cap_drop"] == ["ALL"]
        assert service["security_opt"] == ["no-new-privileges:true"]
        assert not any("docker.sock" in v for v in service["volumes"])
        assert any(":/secrets:ro" in v for v in service["volumes"])


def test_dependency_update_boundaries():
    project = tomllib.loads(Path("pyproject.toml").read_text())
    updates = yaml.safe_load(Path(".github/dependabot.yml").read_text())["updates"]
    assert sorted(item["package-ecosystem"] for item in updates) == [
        "docker",
        "github-actions",
        "uv",
    ]
    for item in updates:
        assert item["schedule"]["interval"] == "weekly"
        if item["package-ecosystem"] in {"uv", "github-actions"}:
            assert any(group["patterns"] == ["*"] for group in item["groups"].values())
    assert project["build-system"]["build-backend"] == "uv_build"
    (backend_requirement,) = project["build-system"]["requires"]
    backend_bound = re.fullmatch(r"uv_build<(\d+)\.(\d+)", backend_requirement)
    assert backend_bound
    groups = project["dependency-groups"]
    assert len(groups["build"]) == 1
    assert groups["build"][0].startswith("uv-build==")
    backend_version = groups["build"][0].split("==")[1]
    assert tuple(map(int, backend_version.split(".")[:2])) < tuple(
        map(int, backend_bound.groups())
    )
    assert len(groups["bootstrap"]) == 1
    assert groups["bootstrap"][0].startswith("uv==")
    assert any(pin.startswith("ruff==") for pin in groups["dev"])
    assert any(pin.startswith("coverage==") for pin in groups["dev"])
    lock = tomllib.loads(Path("uv.lock").read_text())
    versions = {p["name"]: p["version"] for p in lock["package"]}
    for pin in groups["build"] + groups["bootstrap"]:
        name, version = pin.split("==")
        assert versions[name] == version
    assert not any(
        Path(name).exists()
        for name in (
            "build.in",
            "build.txt",
            "lint.in",
            "lint.txt",
            "coverage.txt",
        )
    )


def test_image_exports_runtime_dependencies_from_project_lock():
    dockerfile = Path("Dockerfile").read_text()
    assert "COPY uv.lock ./" in dockerfile
    assert "COPY pyproject.toml ./" in dockerfile
    assert "python bootstrap_uv.py" in dockerfile
    assert "uv export --locked --only-group build" in dockerfile
    assert "uv export --locked --no-dev --no-emit-project" in dockerfile
    assert "pip download --require-hashes --only-binary=:all:" in dockerfile
    assert not Path("requirements.txt").exists()


@pytest.mark.parametrize("existing", ["1.0.0", "2.0.0", "0.9.9"])
def test_promotion_only_copies_scanned_index(tmp_path, monkeypatch, existing):
    digest = "sha256:" + "a" * 64
    sha = "b" * 40
    for k, v in {
        "CANDIDATE": "candidate-1-1",
        "GITHUB_SHA": sha,
        "GITHUB_REF_NAME": "v1.0.0",
        "VERSION": "1.0.0",
        "DIGEST": digest,
        "GITHUB_STEP_SUMMARY": str(tmp_path / "summary"),
    }.items():
        monkeypatch.setenv(k, v)
    image = script["IMAGE"]
    calls = []

    def fake(*command):
        if command[:2] == ("gh", "api"):
            return "candidate-1-1\n" + existing
        if command[:4] == ("docker", "buildx", "imagetools", "create"):
            calls.append(command[4:])
            return ""
        assert command[:4] == ("docker", "buildx", "imagetools", "inspect")
        return "Digest: " + digest + "\n"

    namespace = script["main"].__globals__
    monkeypatch.setitem(namespace, "run", fake)
    monkeypatch.setitem(namespace, "inspect", lambda _: {"amd64": "a", "arm64": "b"})
    if existing != "0.9.9":
        with pytest.raises(SystemExit):
            script["main"]("promote")
        assert not calls
    else:
        script["main"]("promote")
        assert calls == [
            ("--tag", image + ":" + name, image + "@" + digest)
            for name in ("1.0.0", "sha-" + sha, "1.0", "latest")
        ]
