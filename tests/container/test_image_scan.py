# SPDX-License-Identifier: GPL-3.0-only
"""The unpublished image scan must fail closed and retain reviewable inventories."""

import hashlib
import json
import runpy
import subprocess
from datetime import date, datetime
from pathlib import Path

import pytest

pytestmark = pytest.mark.container
script = runpy.run_path("scripts/scan_image.py")
scan = script["scan"]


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
        "patch-pending",
        "patch-held",
        "patch-sources",
    ],
)
def test_image_scan(tmp_path, monkeypatch, case):
    image_id = "sha256:" + "a" * 64
    output = tmp_path / "evidence"
    calls = []
    monkeypatch.setenv("RUNNER_TEMP", str(tmp_path))
    finding = {"Severity": "HIGH", "FixedVersion": "2.0" if case == "fixable" else ""}
    finding["VulnerabilityID"] = "CVE-2026-60002"

    def run(argv, *, text, timeout):
        assert text
        assert timeout == 600
        calls.append(argv)
        if argv[:3] == ("docker", "image", "inspect"):
            return json.dumps([{"Id": image_id, "Architecture": "arm64"}])
        if argv[0] == "docker":
            if argv[-1] == "/usr/share/karakeep-publisher/debian-patch-status.json":
                assert argv[-2] == image_id
                status = {
                    "codename": "trixie",
                    "version_id": "13",
                    "pending_changes": 0,
                    "held_packages": [],
                    "suites": ["trixie", "trixie-security"],
                }
                if case == "patch-pending":
                    status["pending_changes"] = 1
                elif case == "patch-held":
                    status["held_packages"] = ["package"]
                elif case == "patch-sources":
                    status["suites"] = ["trixie"]
                return json.dumps(status)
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
                {"Class": "os-pkgs", "Type": "debian", "Vulnerabilities": []},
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

    class ScanClock:
        @staticmethod
        def now(tz):
            return datetime(2026, 12, 21, tzinfo=tz)

    monkeypatch.setitem(scan.__globals__, "datetime", ScanClock)
    monkeypatch.setattr(subprocess, "check_output", run)
    if case.startswith("patch-"):
        with pytest.raises(SystemExit, match="Debian stable package refresh"):
            scan("local:tested", output)
        assert len(calls) == 3
        return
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
    assert len(calls) == 6
    with pytest.raises(FileExistsError):
        scan("local:tested", output)


def test_standing_acceptance_is_scoped():
    acceptance = json.loads(script["ACCEPTANCE"].read_text())
    finding = {"Severity": "CRITICAL", "FixedVersion": "", "VulnerabilityID": "CVE-new"}
    debian = {"Class": "os-pkgs", "Type": "debian", "Vulnerabilities": [finding]}
    later = date(2027, 2, 1)
    assert not script["blocking"]([debian], acceptance, later)
    del finding["FixedVersion"]
    assert not script["blocking"]([debian], acceptance, later)
    for row in (
        dict(debian, Class="lang-pkgs", Type="python-pkg"),
        dict(debian, Type="ubuntu"),
        dict(debian, Vulnerabilities=[dict(finding, FixedVersion="patched")]),
        dict(debian, Vulnerabilities=[dict(finding, FixedVersion=None)]),
    ):
        assert script["blocking"]([row], acceptance, later) == row["Vulnerabilities"]
    with pytest.raises(SystemExit):
        script["blocking"]([debian], acceptance, date(2026, 12, 20))
