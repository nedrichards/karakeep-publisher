# SPDX-License-Identifier: GPL-3.0-only
"""Supplementary offline if/loop outcome tracing. CI also runs coverage.py."""

import ast
import sys
from pathlib import Path

import pytest

import karakeep_publisher

ROOT = Path(karakeep_publisher.__file__).parent
MODULES = (
    "policy",
    "karakeep",
    "state",
    "orchestration",
    "transport",
    "config",
    "render",
)


def headers(path):
    """Map each line of an if/loop header to the header and first body line."""
    result = {}
    for node in ast.walk(ast.parse(path.read_bytes())):
        if not isinstance(node, (ast.If, ast.For, ast.While)):
            continue
        if isinstance(node, ast.While) and isinstance(node.test, ast.Constant):
            continue
        first = node.body[0].lineno
        assert first > node.lineno
        for line in range(node.lineno, first):
            result[line] = (node.lineno, first)
    return result


def main():
    files = {str(ROOT / f"{name}.py"): headers(ROOT / f"{name}.py") for name in MODULES}
    seen = {name: set() for name in files}

    def trace(frame, event, arg):
        filename = frame.f_code.co_filename
        if filename not in files or frame.f_code.co_name.startswith("<"):
            return None
        pending = None

        def observe(frame, event, arg):
            nonlocal pending
            line = frame.f_lineno
            if event == "exception":
                pending = None
            elif event in ("line", "return"):
                # Leaving the header for its first body line means true.
                # Exceptions during evaluation never count as outcomes.
                if pending and (
                    event == "return" or not pending[0] <= line < pending[1]
                ):
                    seen[filename].add(
                        (pending[0], event == "line" and line == pending[1])
                    )
                    pending = None
                if event == "line" and line in files[filename]:
                    pending = files[filename][line]
            return observe

        return observe

    sys.settrace(trace)
    try:
        result = pytest.main(["-q", *sys.argv[1:]])
    finally:
        sys.settrace(None)
    for name, conditions in files.items():
        total = {
            (line, outcome)
            for line, _ in conditions.values()
            for outcome in (True, False)
        }
        covered = seen[name]
        print(
            f"{Path(name).stem} if/loop outcomes {len(covered)}/{len(total)} ({len(covered) / len(total):.1%}), missing (line, outcome) {sorted(total - covered)}"
        )
    return result


if __name__ == "__main__":
    sys.exit(main())
