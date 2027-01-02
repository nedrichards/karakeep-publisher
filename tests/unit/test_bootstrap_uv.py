# SPDX-License-Identifier: GPL-3.0-only
"""Validate the lock metadata used to install the bootstrap tool."""

import copy
import runpy
import tomllib
from pathlib import Path

import pytest

pytestmark = pytest.mark.unit
bootstrap = runpy.run_path("scripts/bootstrap_uv.py")
requirement = bootstrap["requirement"]


def test_real_lock_bootstrap():
    lock = tomllib.loads(Path("uv.lock").read_text())
    package = next(p for p in lock["package"] if p["name"] == "uv")
    result = requirement(lock)
    assert result.startswith(f"uv=={package['version']} ")
    assert all(f"--hash={wheel['hash']}" in result for wheel in package["wheels"])


@pytest.mark.parametrize(
    "change",
    ["missing", "duplicate", "source", "dependency", "version", "hash", "wheels"],
)
def test_invalid_bootstrap_metadata_fails_closed(change):
    package = {
        "name": "uv",
        "version": "0.1.0",
        "source": {"registry": "https://pypi.org/simple"},
        "wheels": [{"hash": "sha256:" + "a" * 64}],
    }
    packages = [package]
    if change == "missing":
        packages.clear()
    elif change == "duplicate":
        packages.append(copy.deepcopy(package))
    elif change == "source":
        package["source"] = {"registry": "https://example.org/simple"}
    elif change == "dependency":
        package["dependencies"] = [{"name": "other"}]
    elif change == "version":
        package["version"] = "0.1.0 --trusted-host example.org"
    elif change == "hash":
        package["wheels"] = [{"hash": "sha256:bad"}]
    elif change == "wheels":
        package["wheels"] = []
    with pytest.raises(
        ValueError, match="expected exactly one|unexpected uv|invalid uv"
    ):
        requirement({"package": packages})


def test_invalid_lock_reports_failure(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    Path("uv.lock").write_text("[invalid")
    assert bootstrap["main"]() == 1
    assert capsys.readouterr().err == "Cannot bootstrap uv from uv.lock\n"
