# SPDX-License-Identifier: GPL-3.0-only
"""Read the operator's configuration without discovering credentials or defaults elsewhere."""

import os
import re
import stat
import tomllib
import unicodedata
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

from . import transport
from .models import (
    Config,
    ConfigError,
    Feed,
    Karakeep,
    Local,
    Privacy,
    Publication,
    Rsync,
)


def require(condition: bool) -> None:
    if not condition:
        raise ConfigError("invalid configuration or unsafe permissions")


def trusted(path: Path, *, directory: bool = False, private: bool = False) -> None:
    require(
        path.is_absolute()
        and path.anchor == "/"
        and ".." not in path.parts
        and path != Path("/")
    )
    for parent in path.parents:
        info = parent.lstat()
        # In rootless namespaces the immutable root and sticky /tmp may
        # have an unmapped owner. Do not extend this to operator files.
        root_tmp = (
            parent == Path("/tmp")
            and info.st_mode & stat.S_ISVTX
            and info.st_uid == Path("/").stat().st_uid
        )
        require(
            stat.S_ISDIR(info.st_mode)
            and (
                parent == Path("/")
                or bool(root_tmp)
                or info.st_uid in (0, os.geteuid())
            )
        )
        require(not info.st_mode & 0o022 or bool(info.st_mode & stat.S_ISVTX))
    info = path.lstat()
    require(
        info.st_uid in (0, os.geteuid())
        and not info.st_mode & (0o077 if private else 0o022)
    )
    if directory:
        require(
            stat.S_ISDIR(info.st_mode) and os.access(path, os.W_OK | os.X_OK | os.R_OK)
        )
    else:
        require(
            stat.S_ISREG(info.st_mode)
            and info.st_nlink == 1
            and os.access(path, os.R_OK)
        )


def secret(path: Path) -> None:
    trusted(path, private=True)
    require(0 < path.stat().st_size <= 65536)


def read_token(path: Path) -> str:
    """Revalidate every time, including subsequent scheduler cycles."""
    try:
        secret(path)
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
        with os.fdopen(fd, "rb") as stream:
            info = os.fstat(fd)
            require(
                stat.S_ISREG(info.st_mode)
                and info.st_uid in (0, os.geteuid())
                and not info.st_mode & 0o077
                and info.st_nlink == 1
            )
            value = stream.read(4098)
        require(bool(re.fullmatch(rb"[\x21-\x7e]{1,4096}\n?", value)))
        return value.rstrip(b"\n").decode("ascii")
    except OSError:
        raise ConfigError("check API key file and permissions") from None


def _pinned(target: Rsync) -> None:
    # A dedicated file must never broaden the host-key lookup to aliases
    # or patterns, even if another matching line is present.
    expected = target.host if target.port == 22 else f"[{target.host}]:{target.port}"
    pins = [
        line.split()
        for line in target.known_hosts_file.read_text(encoding="ascii").splitlines()
        if line.strip() and not line.lstrip().startswith("#")
    ]
    if not pins or any(len(pin) < 3 or pin[0] != expected for pin in pins):
        raise ConfigError("expected a dedicated exact SSH host pin")


def disjoint(a: Path, b: Path) -> bool:
    return not a.is_relative_to(b) and not b.is_relative_to(a)


def separate(c: Config, path: Path, config_file: Path) -> None:
    forbidden = [config_file, c.karakeep.api_key_file, c.publication.state_directory]
    if isinstance(c.transport, Local):
        forbidden.append(c.transport.directory)
    else:
        forbidden.extend([c.transport.ssh_key_file, c.transport.known_hosts_file])
    require(all(disjoint(path, p) for p in forbidden))


def _domain(value: str) -> bool:
    return len(value) <= 253 and all(
        re.fullmatch(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?", s)
        for s in value.split(".")
    )


def _origin(url: str, *, feed: bool = False, http: bool = False) -> None:
    parsed = urlsplit(url)
    host = parsed.hostname or ""
    require(_domain(host))
    if feed:
        require("." in host and url == f"https://{host}/")
        return
    require(
        parsed.scheme == "https"
        or (
            http
            and parsed.scheme == "http"
            and (
                ("." not in host and host[0].isalpha() and not host.startswith("0x"))
                or host == "127.0.0.1"
            )
        )
    )
    port = parsed.port
    require(
        port != 0 and url == f"{parsed.scheme}://{host}" + (f":{port}" if port else "")
    )


def _text(value: str, maximum: int) -> None:
    require(
        type(value) is str
        and 0 < len(value) <= maximum
        and value == value.strip()
        and all(not unicodedata.category(c).startswith("C") for c in value)
    )


def _range(value: int, low: int, high: int) -> None:
    require(type(value) is int and low <= value <= high)


def _strings(items: list[str]) -> tuple[str, ...]:
    require(type(items) is list)
    for item in items:
        _text(item, 256)
    return tuple(items)


def _parse(path: Path, doc: dict[str, Any]) -> Config:
    api = doc.pop("karakeep")
    k = Karakeep(api_key_file=Path(api.pop("api_key_file")), **api)
    f = Feed(**doc.pop("feed"))
    pub = doc.pop("publication")
    p = Publication(state_directory=Path(pub.pop("state_directory")), **pub)
    t = doc.pop("transport")
    private = doc.pop("privacy", {})
    privacy = Privacy(
        allowed_hosts=_strings(private.pop("allowed_hosts", [])),
        deny_hosts=_strings(private.pop("deny_hosts", [])),
        deny_paths=_strings(private.pop("deny_paths", [])),
        allowed_query_keys=frozendict(
            (host, _strings(keys))
            for host, keys in private.pop("allowed_query_keys", {}).items()
        ),
    )
    require(not doc and not private)
    for host in (
        *privacy.allowed_hosts,
        *privacy.deny_hosts,
        *privacy.allowed_query_keys,
    ):
        require(_domain(host) and "." in host)
    for keys in privacy.allowed_query_keys.values():
        require(all(re.fullmatch("[A-Za-z0-9_-]{1,40}", s) for s in keys))
    require(all(s.startswith("/") for s in privacy.deny_paths))
    for flag in (k.allow_insecure_local_http, f.include_scraped_description, p.enabled):
        require(type(flag) is bool)
    _origin(k.base_url, http=k.allow_insecure_local_http)
    _origin(f.base_url, feed=True)
    for identifier in (k.exclusion_list_id, k.exclusion_tag_id):
        require(
            bool(re.fullmatch("[a-zA-Z0-9_-]{1,128}", identifier))
            and not identifier.startswith("REPLACE")
        )
    _text(k.exclusion_tag_name, 128)
    _text(f.title, 256)
    _text(f.description, 512)
    _range(f.max_items, 1, 500)
    _range(p.interval_seconds, 60, 86400)
    _range(p.stale_after_seconds, p.interval_seconds + 1, 604800)
    _range(p.new_bookmark_delay_seconds, 0, 604800)
    _range(k.page_size, 1, 100)
    _range(k.max_items, 1, 50000)
    _range(k.max_pages, 1, 600)
    _range(k.max_page_bytes, 1024, 2097152)
    _range(k.max_bytes, k.max_page_bytes, 134217728)
    _range(k.deadline_seconds, 1, 600)
    trusted(p.state_directory, directory=True, private=True)
    read_token(k.api_key_file)
    sources = [path, k.api_key_file]
    dirs = [p.state_directory]
    target: Local | Rsync
    kind = t.pop("type")
    if kind == "local":
        target = Local(directory=Path(t.pop("directory")), **t)
        trusted(target.directory, directory=True)
        dirs.append(target.directory)
    else:
        require(kind == "rsync")
        target = Rsync(
            ssh_key_file=Path(t.pop("ssh_key_file")),
            known_hosts_file=Path(t.pop("known_hosts_file")),
            **t,
        )
        _range(target.port, 1, 65535)
        transport.validate(target)
        secret(target.ssh_key_file)
        secret(target.known_hosts_file)
        _pinned(target)
        sources.extend([target.ssh_key_file, target.known_hosts_file])
    require(len(set(sources)) == len(sources))
    for i, directory in enumerate(dirs):
        require(all(disjoint(directory, x) for x in sources + dirs[i + 1 :]))
    return Config(k, f, p, target, privacy)


def load(path: Path) -> Config:
    try:
        trusted(path)
        require(path.stat().st_size <= 65536)
        return _parse(path, tomllib.loads(path.read_text(encoding="utf8")))
    except (
        OSError,
        ValueError,
        TypeError,
        KeyError,
        AttributeError,
        RecursionError,
        OverflowError,
    ) as exc:
        raise ConfigError("check TOML, absolute paths and permissions") from exc
