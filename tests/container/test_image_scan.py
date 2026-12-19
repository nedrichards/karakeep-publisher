# SPDX-License-Identifier: GPL-3.0-only
"""The unpublished image scan must fail closed and retain reviewable inventories."""

import hashlib
import json
import runpy
import subprocess
from pathlib import Path

import pytest

pytestmark = pytest.mark.container
scan = runpy.run_path("scripts/scan_image.py")["scan"]


@pytest.mark.parametrize(
    "case",
    [
        "clean",
        "unfixed",
        "fixable",
        "missing-os",
        "missing-python",
        "empty",
        "scanner-failure",
    ],
)
def test_image_scan(tmp_path, monkeypatch, case):
    image_id = "sha256:" + "a" * 64
    output = tmp_path / "evidence"
    calls = []
    monkeypatch.setenv("RUNNER_TEMP", str(tmp_path))
    finding = {"Severity": "HIGH", "FixedVersion": "2.0" if case == "fixable" else ""}

    def run(argv, *, text, timeout):
        assert text and timeout == 600
        calls.append(argv)
        if argv[:3] == ("docker", "image", "inspect"):
            return json.dumps([{"Id": image_id, "Architecture": "arm64"}])
        if argv[0] == "docker":
            assert argv == (
                "docker",
                "run",
                "--rm",
                "--network",
                "none",
                "--entrypoint",
                "dpkg-query",
                image_id,
                "-W",
            )
            return "rsync\tfixture\n"
        assert argv[0] == str(tmp_path / "trivy")
        if argv[1] == "convert":
            return "synthetic vulnerability table"
        assert argv[-1] == image_id
        assert argv[2:6] == ("--timeout", "5m", "--image-src", "docker")
        if case == "scanner-failure":
            raise subprocess.CalledProcessError(1, argv)
        path = Path(argv[argv.index("--output") + 1])
        if "spdx-json" in argv:
            data = {"packages": [] if case == "empty" else [{"name": "fixture"}]}
        else:
            results = [
                {"Class": "os-pkgs", "Vulnerabilities": []},
                {"Class": "lang-pkgs", "Type": "python-pkg", "Vulnerabilities": []},
            ]
            if case == "missing-os":
                results.pop(0)
            if case == "missing-python":
                results.pop()
            if case in {"unfixed", "fixable"}:
                results[0]["Vulnerabilities"].append(finding)
            data = {"Results": results}
        path.write_text(json.dumps(data))
        return ""

    monkeypatch.setattr(subprocess, "check_output", run)
    if case == "scanner-failure":
        with pytest.raises(subprocess.CalledProcessError):
            scan("local:tested", output)
        assert not (output / "SHA256SUMS").exists()
        return
    if case in {"fixable", "missing-os", "missing-python", "empty"}:
        with pytest.raises(SystemExit):
            scan("local:tested", output)
    else:
        scan("local:tested", output)
    for line in (output / "SHA256SUMS").read_text().splitlines():
        checksum, name = line.split("  ")
        assert hashlib.sha256((output / name).read_bytes()).hexdigest() == checksum
    assert len(calls) == 5
    with pytest.raises(FileExistsError):
        scan("local:tested", output)
