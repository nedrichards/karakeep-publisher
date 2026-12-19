# SPDX-License-Identifier: GPL-3.0-only
"""Smoke a locally present Docker image without granting it any network access."""

import json
import os
import subprocess
import sys
from pathlib import Path
from uuid import uuid4

ROOT = Path(__file__).resolve().parents[2]


def check(image):
    def run(*args):
        return subprocess.check_output(["docker", *args], text=True, timeout=300)

    config = json.loads(run("image", "inspect", image))[0]["Config"]
    assert config["User"] == "10001:10001"
    assert not config.get("ExposedPorts")
    assert config["Labels"]["org.opencontainers.image.licenses"] == "GPL-3.0-only"
    assert config["Entrypoint"] == ["karakeep-publisher"]
    assert "fake-api-key" not in run("history", "--no-trunc", image)
    project = "test-" + uuid4().hex
    os.environ.update(
        SMOKE_IMAGE=image, PUBLISHER_DIGEST="0" * 64, KARAKEEP_NETWORK=project
    )
    run(
        "compose", "-f", str(ROOT / "deploy/synology/compose.yaml"), "config", "--quiet"
    )
    command = [
        "compose",
        "-f",
        str(ROOT / "tests/container/compose.yaml"),
        "-p",
        project,
    ]
    try:
        run(*command, "run", "--rm", "-T", "prepare")
        for step in ["smoke", "recreate"]:
            print(
                run(
                    *command,
                    "run",
                    "--rm",
                    "-T",
                    "--entrypoint",
                    "python",
                    "publisher",
                    "/inside.py",
                    step,
                )
            )
    finally:
        run(*command, "down", "-v")


if __name__ == "__main__":
    check(sys.argv[1])
