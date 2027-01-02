# SPDX-License-Identifier: GPL-3.0-only
"""Emit the hashed uv wheel requirement needed to bootstrap the project lock."""

import re
import sys
import tomllib
from pathlib import Path


def requirement(lock: dict) -> str:
    packages = [package for package in lock["package"] if package["name"] == "uv"]
    if len(packages) != 1:
        raise ValueError("expected exactly one uv package")
    package = packages[0]
    version = package["version"]
    if (
        package["source"] != {"registry": "https://pypi.org/simple"}
        or package.get("dependencies")
        or not re.fullmatch(r"\d+(?:\.\d+)+(?:[a-zA-Z0-9.]+)?", version)
    ):
        raise ValueError("unexpected uv package metadata")
    hashes = sorted({wheel["hash"] for wheel in package["wheels"]})
    if not hashes or any(not re.fullmatch(r"sha256:[0-9a-f]{64}", h) for h in hashes):
        raise ValueError("missing or invalid uv wheel hashes")
    return f"uv=={version} " + " ".join(f"--hash={h}" for h in hashes)


def main() -> int:
    try:
        with Path("uv.lock").open("rb") as lock:
            print(requirement(tomllib.load(lock)))
    except OSError, KeyError, TypeError, ValueError:
        print("Cannot bootstrap uv from uv.lock", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
