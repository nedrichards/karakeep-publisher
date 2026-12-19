# SPDX-License-Identifier: GPL-3.0-only
"""An aggregate percentage cannot hide a poorly covered security boundary."""

import copy
import runpy

import pytest

pytestmark = pytest.mark.container
script = runpy.run_path("scripts/check_coverage.py")


def test_branch_gate():
    report = {
        "meta": {"branch_coverage": True},
        "files": {
            f".venv/site-packages/karakeep_publisher/{module}.py": {
                "summary": {"num_branches": 10, "covered_branches": 9}
            }
            for module in script["MODULES"]
        },
    }
    script["check"](report)
    for fault in ("below", "missing", "duplicate", "statements", "empty"):
        damaged = copy.deepcopy(report)
        files = damaged["files"]
        path = next(iter(files))
        if fault == "below":
            files[path]["summary"]["covered_branches"] = 8
        elif fault == "missing":
            files.pop(path)
        elif fault == "duplicate":
            files[path.replace(".venv/site-packages", "src")] = files[path]
        elif fault == "statements":
            damaged["meta"]["branch_coverage"] = False
        else:
            files[path]["summary"]["num_branches"] = 0
        with pytest.raises(SystemExit):
            script["check"](damaged)
