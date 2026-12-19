# SPDX-License-Identifier: GPL-3.0-only
"""Send only one verified generation. The remote commits files independently."""

import hashlib
import ipaddress
import os
import re
import shlex
import signal
import stat
import subprocess
import tempfile
from pathlib import Path
from typing import Protocol

from .models import FILES, MAX_FILE, ConfigError, Local, Rsync, TransportError


class Transport(Protocol):
    def __call__(
        self,
        target: Local | Rsync,
        stage: Path,
        checksums: dict[str, str],
        *,
        dry_run: bool = False,
    ) -> None: ...


def validate(target: Rsync) -> None:
    if type(target.host) is not str or type(target.user) is not str:
        raise ConfigError("invalid SSH host or user")
    try:
        ip = ipaddress.ip_address(target.host)
    except ValueError:
        valid = len(target.host) <= 253 and bool(
            re.fullmatch(
                r"(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+ts\.net", target.host
            )
        )
    else:
        valid = "%" not in target.host and ip in ipaddress.ip_network(
            "100.64.0.0/10" if ip.version == 4 else "fd7a:115c:a1e0::/48"
        )
    if (
        not valid
        or not re.fullmatch("[a-z_][a-z0-9_-]{0,31}", target.user)
        or type(target.port) is not int
        or not 1 <= target.port <= 65535
    ):
        raise ConfigError("invalid tailnet SSH destination")
    for path in (target.ssh_key_file, target.known_hosts_file):
        if ".." in path.parts or not re.fullmatch(r"/[A-Za-z0-9_./-]+", str(path)):
            raise ConfigError("invalid SSH path")


def _inspect(directory: Path, *, stage: bool) -> None:
    info = directory.lstat()
    if (
        not stat.S_ISDIR(info.st_mode)
        or info.st_uid != os.geteuid()
        or info.st_mode & (0o077 if stage else 0o022)
        or directory.resolve() != directory
    ):
        raise TransportError("unsafe transfer directory")
    for item in directory.iterdir():
        entry = item.lstat()
        if (
            item.name not in FILES
            or not stat.S_ISREG(entry.st_mode)
            or entry.st_nlink != 1
            or entry.st_uid != os.geteuid()
            or not 0 < entry.st_size <= MAX_FILE
        ):
            raise TransportError("unexpected transfer file")


def _verified(stage: Path, checksums: dict[str, str]) -> dict[str, bytes]:
    _inspect(stage, stage=True)
    if set(checksums) != set(FILES):
        raise TransportError("invalid file manifest")
    data = {}
    for name in FILES:
        with os.fdopen(
            os.open(stage / name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK), "rb"
        ) as f:
            if not stat.S_ISREG(os.fstat(f.fileno()).st_mode):
                raise TransportError("unexpected transfer file")
            raw = f.read(MAX_FILE + 1)
        if (
            not 0 < len(raw) <= MAX_FILE
            or hashlib.sha256(raw).hexdigest() != checksums[name]
        ):
            raise TransportError("invalid transfer checksum")
        data[name] = raw
    return data


def _local(directory: Path, data: dict[str, bytes], dry_run: bool) -> None:
    _inspect(directory, stage=False)
    if dry_run:
        return
    fd = os.open(directory, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        for name, raw in data.items():
            # Keep interrupted writes outside the exact output names, even after SIGKILL.
            temp, path = tempfile.mkstemp(dir=directory.parent, prefix=".kp-write-")
            try:
                with os.fdopen(temp, "wb") as out:
                    out.write(raw)
                    out.flush()
                    os.fsync(out.fileno())
                os.replace(path, directory / name)
                os.fsync(fd)
            finally:
                Path(path).unlink(missing_ok=True)
    finally:
        os.close(fd)


def _ssh(target: Rsync) -> list[str]:
    opts = [
        "BatchMode=yes",
        "StrictHostKeyChecking=yes",
        f"UserKnownHostsFile={target.known_hosts_file}",
        "GlobalKnownHostsFile=/dev/null",
        "UpdateHostKeys=no",
        "IdentitiesOnly=yes",
        "IdentityFile=none",
        "CertificateFile=none",
        "IdentityAgent=none",
        "PasswordAuthentication=no",
        "KbdInteractiveAuthentication=no",
        "PreferredAuthentications=publickey",
        "ClearAllForwardings=yes",
        "ControlMaster=no",
        "ConnectTimeout=10",
    ]
    return [
        "/usr/bin/ssh",
        "-F",
        "/dev/null",
        "-p",
        str(target.port),
        "-i",
        str(target.ssh_key_file),
        *["-o" + o for o in opts],
    ]


def _argv(target: Rsync, dry_run: bool) -> list[str]:
    validate(target)
    host = f"[{target.host}]" if ":" in target.host else target.host
    return [
        "/usr/bin/rsync",
        "--checksum",
        "--perms",
        "--chmod=F644",
        "--timeout=60",
        *(["--dry-run"] if dry_run else []),
        "-e",
        shlex.join(_ssh(target)),
        "--",
        *FILES,
        f"{target.user}@{host}:.",
    ]


def _execute(argv: list[str], cwd: Path, timeout: float = 120) -> None:
    with subprocess.Popen(
        argv,
        cwd=cwd,
        start_new_session=True,
        env={"PATH": "/usr/bin:/bin", "LC_ALL": "C"},
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    ) as proc:
        try:
            result = proc.wait(timeout=timeout)
        except BaseException as exc:
            try:
                os.killpg(proc.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            proc.wait()
            if isinstance(exc, subprocess.TimeoutExpired):
                raise TransportError("transfer timeout") from None
            raise
        if result:
            raise TransportError("rsync failed. Check host pin, key and rrsync access")


def send(
    target: Local | Rsync,
    stage: Path,
    checksums: dict[str, str],
    *,
    dry_run: bool = False,
) -> None:
    try:
        data = _verified(stage, checksums)
        if isinstance(target, Local):
            if target.directory == stage:
                raise TransportError("overlapping transfer directories")
            _local(target.directory, data, dry_run)
        else:
            # Never reopen mutable staging names in rsync.
            with tempfile.TemporaryDirectory(dir=stage.parent) as work:
                for name, raw in data.items():
                    (Path(work) / name).write_bytes(raw)
                _execute(_argv(target, dry_run), Path(work))
    except OSError:
        raise TransportError("transfer I/O failed") from None
