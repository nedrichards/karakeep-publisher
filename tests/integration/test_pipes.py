# SPDX-License-Identifier: GPL-3.0-only
"""Real rsync peers connected by pipes. Deliberately does not exercise SSH."""

import os
import shlex
import shutil
import signal
import subprocess
import time
from pathlib import Path

import pytest

from karakeep_publisher.models import FILES, Rsync
from karakeep_publisher.transport import _argv

pytestmark = pytest.mark.integration


def test_restricted_pipe(tmp_path):
    tool = Path(shutil.which("rrsync") or "/usr/share/doc/rsync/support/rrsync")
    assert tool.is_file(), "install the distribution's Python rrsync"
    destination = tmp_path / "destination"
    destination.mkdir()
    stage = tmp_path / "stage"
    stage.mkdir()
    fake = tmp_path / "pipes.py"
    fake.write_text("""import os,sys
tool,target=sys.argv[1:3]
i=sys.argv.index("rsync",3)
os.environ["SSH_ORIGINAL_COMMAND"]=" ".join(sys.argv[i:])
os.execv(sys.executable,[sys.executable,tool,"-wo","-no-del","-munge",target])
""")
    cfg = Rsync("100.64.0.1", "synthetic", tmp_path / "key", tmp_path / "pin")

    def transfer(dry, extra=(), reverse=False, path=".", interrupt=False):
        argv = _argv(cfg, dry)
        argv[argv.index("-e") + 1] = shlex.join(
            ["/usr/bin/python3", str(fake), str(tool), str(destination)]
        )
        argv[argv.index("--") : argv.index("--")] = extra
        argv[-1] = argv[-1].removesuffix(".") + path
        if reverse:
            argv = argv[: argv.index("--") + 1] + [argv[-1] + "/feed.xml", "readback"]
        if interrupt:
            with subprocess.Popen(
                argv,
                cwd=stage,
                env={"PATH": "/usr/bin:/bin", "LC_ALL": "C"},
                start_new_session=True,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            ) as proc:
                try:
                    for _ in range(150):
                        if any(destination.glob(".feed.xml.*")):
                            break
                        assert proc.poll() is None
                        time.sleep(0.02)
                    else:
                        pytest.fail("receiver never started a temporary replacement")
                finally:
                    if proc.poll() is None:
                        os.killpg(proc.pid, signal.SIGKILL)
                    proc.wait(timeout=5)
            return None
        return subprocess.run(
            argv,
            cwd=stage,
            timeout=15,
            check=False,
            capture_output=True,
            env={"PATH": "/usr/bin:/bin", "LC_ALL": "C"},
        )

    for name in FILES:
        (stage / name).write_bytes(b"111")
        (stage / name).chmod(0o600)
    dry = transfer(True)
    assert not dry.returncode, dry.stderr.decode()
    assert not list(destination.iterdir())
    result = transfer(False)
    assert result.returncode == 0, result.stderr
    for name in FILES:
        assert (destination / name).read_bytes() == b"111"
        assert (destination / name).stat().st_mode & 0o777 == 0o644
        (stage / name).write_bytes(b"222")
        os.utime(stage / name, (destination.joinpath(name).stat().st_mtime,) * 2)
    transfer(False).check_returncode()
    assert all((destination / name).read_bytes() == b"222" for name in FILES)
    assert transfer(False, reverse=True).returncode
    assert not (stage / "readback").exists()
    assert transfer(False, path="../").returncode
    assert not (tmp_path / "feed.xml").exists()
    (destination / "keep").write_text("ok")
    assert transfer(False, extra=("--delete", "-r")).returncode
    assert (destination / "keep").read_text() == "ok"
    (stage / "feed.xml").write_bytes(os.urandom(1024 * 1024))
    transfer(False, extra=("--bwlimit=64",), interrupt=True)
    assert (destination / "feed.xml").read_bytes() == b"222"
    transfer(False).check_returncode()
    assert (destination / "feed.xml").read_bytes() == (stage / "feed.xml").read_bytes()
