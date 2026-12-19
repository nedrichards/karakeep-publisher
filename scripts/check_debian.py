# SPDX-License-Identifier: GPL-3.0-only
"""Record a successful stable/security package refresh during the image build."""

import json
import platform
import re
import subprocess
from datetime import UTC, datetime
from pathlib import Path

REPORT = "/usr/share/karakeep-publisher/debian-patch-status.json"
SUITES = {"trixie", "trixie-updates", "trixie-security"}


def verify(release, policy, held, simulation):
    if (
        release.get("ID") != "debian"
        or release.get("VERSION_ID") != "13"
        or release.get("VERSION_CODENAME") != "trixie"
    ):
        raise SystemExit("expected the reviewed Debian 13 stable base")
    suites = set()
    for line in policy.splitlines():
        if not line.strip().startswith("release "):
            continue
        fields = dict(
            item.split("=", 1) for item in line.strip()[8:].split(",") if "=" in item
        )
        if fields == {"a": "now"}:
            continue
        if fields.get("o") != "Debian" or fields.get("n") not in SUITES:
            raise SystemExit("unexpected Debian package source")
        suites.add(fields["n"])
    if not {"trixie", "trixie-security"} <= suites:
        raise SystemExit("stable and security package indexes are required")
    status = re.findall(
        r"^(\d+) upgraded, (\d+) newly installed, (\d+) to remove and (\d+) not upgraded\.",
        simulation,
        re.MULTILINE,
    )
    if held.strip() or status != [("0", "0", "0", "0")]:
        raise SystemExit("held packages or pending Debian package changes")
    return {
        "codename": "trixie",
        "version_id": "13",
        "suites": sorted(suites),
        "pending_changes": 0,
        "held_packages": [],
    }


def main():
    def run(*argv):
        return subprocess.check_output(
            argv,
            text=True,
            timeout=180,
            env={"PATH": "/usr/sbin:/usr/bin:/sbin:/bin", "LC_ALL": "C"},
        )

    report = verify(
        platform.freedesktop_os_release(),
        run("apt-cache", "policy"),
        run("apt-mark", "showhold"),
        run("apt-get", "--simulate", "dist-upgrade"),
    )
    report.update(
        checked_at=datetime.now(UTC).isoformat(),
        architecture=run("dpkg", "--print-architecture").strip(),
        debian_version=Path("/etc/debian_version").read_text().strip(),
    )
    output = Path(REPORT)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(report, indent=2) + "\n")
    print(output.read_text(), end="")


if __name__ == "__main__":
    main()
