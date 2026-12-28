# SPDX-License-Identifier: GPL-3.0-only
import hashlib
import os
import shlex
import subprocess
import sys
from dataclasses import replace
from pathlib import Path

import pytest

from karakeep_publisher import transport
from karakeep_publisher.models import (
    FILES,
    MAX_FILE,
    ConfigError,
    Local,
    Rsync,
    TransportError,
)

pytestmark = pytest.mark.unit
REMOTE = Rsync(
    "100.64.1.99", "bookmark-publisher", Path("/keys/id"), Path("/keys/hosts")
)


@pytest.fixture
def stage(tmp_path):
    staging = tmp_path / "stage"
    staging.mkdir(mode=0o700)
    for name in FILES:
        (staging / name).write_text(name)
    target = tmp_path / "out"
    target.mkdir(mode=0o700)
    return (
        Local(target),
        staging,
        {name: hashlib.sha256(name.encode()).hexdigest() for name in FILES},
    )


@pytest.mark.parametrize(
    "change",
    [
        {"host": h}
        for h in (
            "-X",
            "host:22",
            "tester@host",
            "host x",
            "localhost",
            "100.64.1.1\n",
            "invalid.host",
            "127.0.0.1",
            "100.128.1.1",
            "fd7a:115c:a1e0::1%eth0",
            "2001:db8::1",
            1,
            "x" * 64 + ".ts.net",
        )
    ]
    + [{"user": u} for u in ("-X", "x:y", "bad user", "x\n", "", 3)]
    + [{"port": p} for p in (True, 22.0, 0, 65536, "-e")]
    + [
        {"ssh_key_file": Path(f)}
        for f in (
            "id",
            "-v",
            "/a/../b",
            "/user key",
            "/key'",
            "/key\n",
            "/%h",
            "/$HOME",
        )
    ],
)
def test_bad_arguments(change):
    with pytest.raises(ConfigError):
        transport._argv(replace(REMOTE, **change), False)


@pytest.mark.parametrize(
    ("host", "dest"),
    [
        ("100.64.1.99", "100.64.1.99"),
        ("fd7a:115c:a1e0::5", "[fd7a:115c:a1e0::5]"),
        ("box.example.ts.net", "box.example.ts.net"),
    ],
)
def test_argv(host, dest):
    args = transport._argv(replace(REMOTE, host=host), True)
    assert args[:7] == [
        "/usr/bin/rsync",
        "--checksum",
        "--perms",
        "--chmod=F644",
        "--timeout=60",
        "--dry-run",
        "-e",
    ]
    assert args[8:] == ["--", *FILES, "bookmark-publisher@" + dest + ":."]
    ssh = shlex.split(args[7])
    assert ssh[:7] == ["/usr/bin/ssh", "-F", "/dev/null", "-p", "22", "-i", "/keys/id"]
    for flag in (
        "BatchMode=yes",
        "IdentityAgent=none",
        "StrictHostKeyChecking=yes",
        "UserKnownHostsFile=/keys/hosts",
        "GlobalKnownHostsFile=/dev/null",
        "ClearAllForwardings=yes",
        "ControlMaster=no",
        "IdentitiesOnly=yes",
    ):
        assert "-o" + flag in ssh


@pytest.mark.parametrize(
    "change",
    [
        "extra",
        "fifo",
        "size",
        "missing",
        "unexpected",
        "symlink",
        "modified",
        "mode",
        "hardlink",
        "alias",
        "empty",
        "output",
        "same",
    ],
)
def test_exact_files(stage, change, tmp_path):
    t, d, sums = stage
    file = d / FILES[-1]
    if change == "extra":
        (d / "state.db").write_text("secret")
    elif change == "fifo":
        file.unlink()
        os.mkfifo(file)
    elif change == "size":
        os.truncate(file, MAX_FILE + 1)
    elif change == "missing":
        file.unlink()
    elif change == "unexpected":
        sums["../secret"] = "x"
    elif change == "symlink":
        file.unlink()
        file.symlink_to(d / FILES[0])
    elif change == "modified":
        file.write_bytes(b"canary")
    elif change == "mode":
        d.chmod(0o755)
    elif change == "hardlink":
        os.link(file, tmp_path / "hardlink")
    elif change == "alias":
        (tmp_path / "alias").symlink_to(d)
        d = tmp_path / "alias"
    elif change == "empty":
        file.write_bytes(b"")
    elif change == "output":
        (t.directory / FILES[0]).symlink_to(file)
    elif change == "same":
        t = Local(d)
    with pytest.raises(TransportError):
        transport.send(t, d, sums)
    assert not (tmp_path / "out" / FILES[-1]).exists()


def test_local_atomic(stage, monkeypatch):
    t, d, sums = stage
    transport.send(t, d, sums, dry_run=True)
    assert not list(t.directory.iterdir())
    for n in FILES:
        (t.directory / n).write_text("old")
    replace_fn = os.replace

    def fault(a, b):
        if b.name == FILES[1]:
            raise OSError("canary")
        replace_fn(a, b)

    monkeypatch.setattr(os, "replace", fault)
    with pytest.raises(TransportError) as exc:
        transport.send(t, d, sums)
    assert "canary" not in str(exc.value)
    assert [(t.directory / n).read_text() for n in FILES] == [FILES[0], "old", "old"]


def test_local_crash_recovery(stage):
    t, d, sums = stage
    script = """import os, signal, sys
from pathlib import Path
from karakeep_publisher.transport import _local
os.replace=lambda *args: os.kill(os.getpid(), signal.SIGKILL)
_local(Path(sys.argv[1]),{"feed.xml":b"partial"},False)
"""
    assert (
        subprocess.run(
            [sys.executable, "-c", script, t.directory], check=False, timeout=10
        ).returncode
        == -9
    )
    assert not list(t.directory.iterdir())
    transport.send(t, d, sums)
    assert {f.name for f in t.directory.iterdir()} == set(FILES)


def test_private_copy(stage, monkeypatch):
    _, d, sums = stage

    def execute(argv, cwd):
        assert argv == transport._argv(REMOTE, False)
        assert cwd != d
        assert cwd.stat().st_mode & 0o777 == 0o700
        (d / "feed.xml").write_text("canary")
        assert (cwd / "feed.xml").read_bytes() == b"feed.xml"

    monkeypatch.setattr(transport, "_execute", execute)
    transport.send(REMOTE, d, sums)


def test_process_isolation(stage, monkeypatch, capfd):
    _, d, _ = stage
    for key in ("RSYNC_RSH", "SSH_AUTH_SOCK", "LD_PRELOAD", "PATH"):
        monkeypatch.setenv(key, "canary")
    transport._execute(
        [
            sys.executable,
            "-c",
            "import os;assert 'canary' not in os.environ.values() and os.getpgrp()==os.getpid()",
        ],
        d,
    )
    with pytest.raises(TransportError) as exc:
        transport._execute(
            [
                sys.executable,
                "-c",
                "import sys;print('canary',file=sys.stderr);sys.exit(1)",
            ],
            d,
        )
    assert "canary" not in str(exc.value) + str(capfd.readouterr())
    with pytest.raises(TransportError, match="timeout"):
        transport._execute(
            [sys.executable, "-c", "import time;time.sleep(30)"], d, timeout=0.1
        )
