# SPDX-License-Identifier: GPL-3.0-only
"""Exercise tool selection and checksum failures with disposable download fixtures."""

import hashlib
import io
import os
import re
import subprocess
import tarfile
from pathlib import Path

import pytest

pytestmark = pytest.mark.container


@pytest.mark.parametrize("arch", ["x86_64", "aarch64", "unsupported"])
@pytest.mark.parametrize("tool", ["actionlint", "trivy", "gitleaks"])
@pytest.mark.parametrize("fault", [None, "manifest", "archive"])
def test_ci_tool(tmp_path, arch, tool, fault):
    versions = {"actionlint": "1.7.12", "trivy": "0.77.0", "gitleaks": "8.30.1"}
    platforms = {
        "actionlint": ("linux_amd64", "linux_arm64"),
        "trivy": ("Linux-64bit", "Linux-ARM64"),
        "gitleaks": ("linux_x64", "linux_arm64"),
    }
    platform = platforms[tool][arch == "aarch64"]
    name = f"{tool}_{versions[tool]}_{platform}.tar.gz"
    downloads = tmp_path / "downloads"
    downloads.mkdir()
    binary = b"#!/bin/sh\nexit 0\n"
    archive = downloads / name
    with tarfile.open(archive, "w:gz") as tar:
        info = tarfile.TarInfo(tool)
        info.size = len(binary)
        info.mode = 0o755
        tar.addfile(info, io.BytesIO(binary))
    manifest = downloads / f"{tool}_{versions[tool]}_checksums.txt"
    manifest.write_text(f"{hashlib.sha256(archive.read_bytes()).hexdigest()}  {name}\n")
    checksum = hashlib.sha256(manifest.read_bytes()).hexdigest()
    if fault == "manifest":
        manifest.write_text("tampered checksum file\n")
    if fault == "archive":
        archive.write_bytes(b"tampered archive")
    installer = tmp_path / "get-tool.sh"
    installer.write_text(
        re.sub(
            r"checksum=[a-f0-9]{64}",
            "checksum=" + checksum,
            Path("scripts/get-ci-tool.sh").read_text(),
        )
    )
    commands = tmp_path / "bin"
    commands.mkdir()
    (commands / "uname").write_text(f"#!/bin/sh\nprintf '%s\\n' {arch}\n")
    (commands / "uname").chmod(0o755)
    (commands / "curl").write_text("""#!/usr/bin/python3
import os, shutil, sys
from pathlib import Path
from urllib.parse import urlsplit
url = next(a for a in sys.argv if a.startswith("https://"))
source = Path(os.environ["FIXTURE_DOWNLOADS"]) / Path(urlsplit(url).path).name
shutil.copyfile(source, sys.argv[sys.argv.index("-o") + 1])
""")
    (commands / "curl").chmod(0o755)
    installed = tmp_path / "installed"
    installed.mkdir()
    result = subprocess.run(
        ["bash", str(installer), tool],
        env={
            **os.environ,
            "PATH": f"{commands}:/usr/bin:/bin",
            "RUNNER_TEMP": str(installed),
            "FIXTURE_DOWNLOADS": str(downloads),
        },
        capture_output=True,
        timeout=10,
        check=False,
    )
    if fault or arch == "unsupported":
        assert result.returncode
        assert not list(installed.iterdir())
    else:
        assert result.returncode == 0, result.stderr
        assert (installed / tool).read_bytes() == binary
        assert os.access(installed / tool, os.X_OK)
