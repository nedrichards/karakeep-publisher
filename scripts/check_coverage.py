# SPDX-License-Identifier: GPL-3.0-only
"""Enforce the acceptance target on branch outcomes in each security boundary."""

import json
import sys
from pathlib import Path

MODULES = {"policy", "karakeep", "config", "state", "orchestration", "transport"}


def check(report):
    modules = {}
    for name, data in report["files"].items():
        path = Path(name)
        if path.parent.name == "karakeep_publisher" and path.stem in MODULES:
            if path.stem in modules:
                raise SystemExit("duplicate coverage module")
            modules[path.stem] = data["summary"]
    if set(modules) != MODULES or not report["meta"]["branch_coverage"]:
        raise SystemExit("incomplete branch coverage report")
    failed = False
    for name, summary in sorted(modules.items()):
        total = summary["num_branches"]
        covered = summary["covered_branches"]
        if not total or covered * 10 < total * 9:
            failed = True
        print(f"{name}: {covered}/{total} branch outcomes")
    if failed:
        raise SystemExit("branch coverage below 90% in a security boundary")


if __name__ == "__main__":
    check(json.loads(Path(sys.argv[1]).read_text()))
