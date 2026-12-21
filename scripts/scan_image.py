# SPDX-License-Identifier: GPL-3.0-only
"""Inventory and scan an already smoke-tested local image, without publication."""

import hashlib
import json
import os
import subprocess
import sys
from datetime import UTC, datetime
from pathlib import Path

ACCEPTANCE = (
    Path(__file__).resolve().parents[1] / "docs/debian-stable-risk-acceptance.json"
)


def blocking(results, acceptance, today):
    if (
        acceptance.get("distribution") != "debian"
        or acceptance.get("version_id") != "13"
        or acceptance.get("codename") != "trixie"
        or not acceptance.get("owner")
        or not acceptance.get("reason")
        or not acceptance.get("approved_on")
        or acceptance["approved_on"] > today.isoformat()
    ):
        raise SystemExit("Debian stable risk acceptance requires review")
    return [
        v
        for result in results
        for v in result.get("Vulnerabilities", [])
        if v.get("Severity") in {"HIGH", "CRITICAL"}
        and (
            v.get("FixedVersion", "") != ""
            or result.get("Class") != "os-pkgs"
            or result.get("Type") != "debian"
        )
    ]


def scan(image, output):
    def run(*argv):
        return subprocess.check_output(argv, text=True, timeout=600)

    output.mkdir(mode=0o700, parents=True, exist_ok=False)
    metadata = json.loads(run("docker", "image", "inspect", image))[0]
    image_id = metadata["Id"]
    (output / "image.json").write_text(json.dumps(metadata, indent=2) + "\n")
    (output / "debian-packages.txt").write_text(
        run(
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
    )
    patch_status = json.loads(
        run(
            "docker",
            "run",
            "--rm",
            "--network",
            "none",
            "--entrypoint",
            "cat",
            image_id,
            "/usr/share/karakeep-publisher/debian-patch-status.json",
        )
    )
    if (
        patch_status.get("codename") != "trixie"
        or patch_status.get("version_id") != "13"
        or patch_status.get("pending_changes") != 0
        or patch_status.get("held_packages") != []
        or not {"trixie", "trixie-security"} <= set(patch_status.get("suites", []))
    ):
        raise SystemExit("missing verified Debian stable package refresh")
    (output / "debian-patch-status.json").write_text(
        json.dumps(patch_status, indent=2) + "\n"
    )
    scanner = str(Path(os.environ["RUNNER_TEMP"]) / "trivy")
    base = [scanner, "image", "--timeout", "5m", "--image-src", "docker"]
    run(
        *base,
        "--format",
        "spdx-json",
        "--output",
        str(output / "image.spdx.json"),
        image_id,
    )
    run(
        *base,
        "--scanners",
        "vuln",
        "--pkg-types",
        "os,library",
        "--format",
        "json",
        "--output",
        str(output / "vulnerabilities.json"),
        image_id,
    )
    print(
        run(
            scanner,
            "convert",
            "--format",
            "table",
            str(output / "vulnerabilities.json"),
        )
    )
    files = sorted(output.iterdir())
    (output / "SHA256SUMS").write_text(
        "".join(
            f"{hashlib.sha256(path.read_bytes()).hexdigest()}  {path.name}\n"
            for path in files
        )
    )
    sbom = json.loads((output / "image.spdx.json").read_text())
    report = json.loads((output / "vulnerabilities.json").read_text())
    results = report.get("Results", [])
    if (
        not sbom.get("packages")
        or not any(r.get("Class") == "os-pkgs" for r in results)
        or not any(
            r.get("Class") == "lang-pkgs" and r.get("Type") == "python-pkg"
            for r in results
        )
    ):
        raise SystemExit("incomplete image inventory")
    findings = [v for r in results for v in r.get("Vulnerabilities", [])]
    acceptance = json.loads(ACCEPTANCE.read_text())
    blocked = blocking(results, acceptance, datetime.now(UTC).date())
    (output / "debian-risk-acceptance.json").write_text(
        json.dumps(acceptance, indent=2) + "\n"
    )
    files = sorted(path for path in output.iterdir() if path.name != "SHA256SUMS")
    (output / "SHA256SUMS").write_text(
        "".join(
            f"{hashlib.sha256(path.read_bytes()).hexdigest()}  {path.name}\n"
            for path in files
        )
    )
    print(
        f"Scanned {metadata['Architecture']} {image_id}: {len(findings)} findings, {len(blocked)} blocking HIGH/CRITICAL"
    )
    if blocked:
        raise SystemExit("image vulnerability gate failed; review the scan report")


if __name__ == "__main__":
    scan(sys.argv[1], Path(sys.argv[2]))
