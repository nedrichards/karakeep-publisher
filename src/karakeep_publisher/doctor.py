# SPDX-License-Identifier: GPL-3.0-only
import ipaddress
import re
import socket
import subprocess

from . import orchestration, render, state, transport
from .models import Config, ConfigError, Rsync, TransportError


def version(args: list[str]) -> str:
    try:
        result = subprocess.run(
            args,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            timeout=5,
            check=True,
            env={"LC_ALL": "C", "PATH": "/usr/bin:/bin"},
        )
        match = re.search(rb"\d+\.\d+(?:\.\d+)?", result.stdout)
        if match:
            return match[0].decode()
    except (OSError, subprocess.SubprocessError):
        pass
    raise TransportError("required client version unavailable")


def _check_key_files(t: Rsync) -> None:
    for args, label in [
        (["-y", "-P", "", "-f", str(t.ssh_key_file)], "private SSH key"),
        (["-l", "-f", str(t.known_hosts_file)], "host key pin"),
    ]:
        try:
            subprocess.run(
                ["/usr/bin/ssh-keygen", *args],
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                env={"PATH": "/usr/bin:/bin", "LC_ALL": "C"},
                timeout=5,
                check=True,
            )
        except (OSError, subprocess.SubprocessError):
            raise ConfigError(f"cannot validate {label}") from None


def connectivity(t: Rsync) -> None:
    try:
        addresses = socket.getaddrinfo(t.host, t.port, type=socket.SOCK_STREAM)
    except OSError:
        raise TransportError("DNS failed") from None
    for *_, address in addresses:
        ip = ipaddress.ip_address(address[0])
        if not (
            ip in ipaddress.ip_network("100.64.0.0/10")
            or ip in ipaddress.ip_network("fd7a:115c:a1e0::/48")
        ):
            raise TransportError("unexpected DNS answer outside tailnet")
    print("Tailnet address checked. Route unverified.", flush=True)
    try:
        with socket.create_connection((str(addresses[0][4][0]), t.port), timeout=5):
            print(
                "TCP connected. Verify routing and OpenSSH endpoint separately.",
                flush=True,
            )
    except OSError:
        raise TransportError("TCP failed; check route, grants and listener") from None


def doctor(c: Config, *, offline: bool, probe: bool) -> None:
    if probe and (offline or not isinstance(c.transport, Rsync)):
        raise ConfigError("probe requires online rsync configuration")
    with state.database(c) as db:
        state.identities(db)
        print(
            "Config and permissions checked.",
            "State checked." if db is not None else "No state yet.",
        )
    if isinstance(c.transport, Rsync):
        print(
            "rsync",
            version(["/usr/bin/rsync", "--version"]),
            "OpenSSH",
            version(["/usr/bin/ssh", "-V"]),
        )
        _check_key_files(c.transport)
        print(
            "Local SSH files parsed. Remote identity and authorization unverified without probe."
        )
    if offline:
        print("Offline. API and network untested.")
        return
    proposal = orchestration.preview(c)
    print("Both controls and account checked.", proposal.counts, flush=True)
    if isinstance(c.transport, Rsync):
        connectivity(c.transport)
        if probe:
            with orchestration.stage(
                render.render(c.feed, proposal.links, proposal.built)
            ) as (directory, sums):
                transport.send(c.transport, directory, sums, dry_run=True)
            print("Pinned SSH and rsync dry run succeeded. Write permission unknown.")
