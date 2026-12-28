# SPDX-License-Identifier: GPL-3.0-only
import json
import os
import signal
import subprocess
import sys
from datetime import UTC, datetime
from pathlib import Path

import pytest

from karakeep_publisher import cli, config, doctor, orchestration
from karakeep_publisher.models import (
    ApiError,
    Candidate,
    ConfigError,
    Rsync,
    Selection,
    TransportError,
)

pytestmark = pytest.mark.unit
ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture
def settings(tmp_path, monkeypatch):
    old = os.umask(0o077)
    handlers = {s: signal.getsignal(s) for s in (signal.SIGINT, signal.SIGTERM)}
    for d in ("out", "data"):
        (tmp_path / d).mkdir()
    (tmp_path / "api").write_text("CANARY")
    path = tmp_path / "settings.toml"
    path.write_text(f"""[karakeep]
base_url="https://internal.invalid"
api_key_file="{tmp_path}/api"
exclusion_list_id="idCANARY"
exclusion_tag_id="secret"
[feed]
title="Title"
description="Description"
base_url="https://bookmarks.nedrichards.com/"
[publication]
state_directory="{tmp_path}/data"
enabled=false
[transport]
type="local"
directory="{tmp_path}/out"
""")
    links = [
        Candidate(
            "idCANARY",
            datetime(2001, 1, 1, tzinfo=UTC),
            "https://example.org/",
            "Public",
        )
    ]
    monkeypatch.setattr(
        orchestration.karakeep, "scan", lambda c: Selection(links, {"total": 1})
    )
    yield path
    os.umask(old)
    for sig, h in handlers.items():
        signal.signal(sig, h)


@pytest.mark.parametrize(
    ("old", "new"),
    [
        ("enabled=false", "enabled=1"),
        ("enabled=false", "enabled=false\nunknown=true"),
        ("idCANARY", "../list"),
        ("secret", ""),
        ("internal.invalid", "bad:pass@internal.invalid"),
        ("https://internal.invalid", "http://internal.invalid"),
        ("https://internal.invalid", "http://2130706433"),
        ("https://bookmarks", "http://bookmarks"),
        ("/out", "/data"),
        ("/out", "/data/sub"),
        ("Title", "a\u202e"),
        ("[publication]", "max_items=true\n[publication]"),
        ("[feed]", "max_pages=0\n[feed]"),
        ("[feed]", "page_size=101\n[feed]"),
        ("local", "ssh"),
    ],
)
def test_config_rejected(settings, old, new):
    settings.write_text(settings.read_text().replace(old, new))
    with pytest.raises(ConfigError):
        config.load(settings)


def test_modes_symlinks(settings, tmp_path):
    api = tmp_path / "api"
    api.chmod(0o640)
    with pytest.raises(ConfigError):
        config.load(settings)
    api.chmod(0o600)
    config.load(settings)
    api.rename(tmp_path / "renamed")
    api.symlink_to(tmp_path / "renamed")
    with pytest.raises(ConfigError):
        config.load(settings)
    symlink = tmp_path / "other"
    symlink.symlink_to(settings)
    with pytest.raises(ConfigError):
        config.load(symlink)


def test_cli_boundaries(settings, tmp_path, capfd, monkeypatch):
    def invoke(*args):
        return cli.main(["--config", str(settings), *map(str, args)])

    assert invoke("publish") == invoke("run") == invoke("--CANARY") == 2
    assert invoke("health") == 6
    assert (
        invoke("doctor", "--offline")
        == invoke("doctor")
        == invoke("preview")
        == invoke("status")
        == 0
    )
    for bad in ("data", "out", "data/sub", "out/sub", "api"):
        assert invoke("generate", "--output", tmp_path / bad) == 2
    assert invoke("generate", "--output", tmp_path / "new") == 0
    assert (tmp_path / "new").stat().st_mode & 0o777 == 0o700
    assert not list((tmp_path / "data").iterdir())
    assert not list((tmp_path / "out").iterdir())
    settings.write_text(settings.read_text().replace("enabled=false", "enabled=true"))
    assert invoke("publish") == invoke("health") == 0
    db = tmp_path / "data/state.sqlite3"
    before = db.read_bytes()
    for arguments in [
        ("doctor",),
        ("status",),
        ("preview", "--all-eligible"),
        ("generate", "--output", tmp_path / "review"),
        ("backup-state", tmp_path / "backup"),
    ]:
        assert invoke(*arguments) == 0
        assert db.read_bytes() == before

    def broken(c):
        raise RuntimeError("CANARY https://example.org")

    monkeypatch.setattr(orchestration.karakeep, "scan", broken)
    assert invoke("publish") == 4

    def unauthorized(c):
        raise ApiError("authentication failed") from RuntimeError("CANARY")

    monkeypatch.setattr(orchestration.karakeep, "scan", unauthorized)
    assert invoke("publish") == 3
    assert invoke("status") == 0
    streams = "".join(capfd.readouterr())
    assert "CANARY" not in streams
    assert "example.org" not in streams
    assert any(
        json.loads(x).get("failure_code") == 3
        for x in streams.splitlines()
        if x.startswith("{")
    )


def test_signal_interrupt(settings, monkeypatch):
    settings.write_text(settings.read_text().replace("enabled=false", "enabled=true"))

    def interrupt(c):
        os.kill(os.getpid(), signal.SIGTERM)

    monkeypatch.setattr(orchestration.karakeep, "scan", interrupt)
    assert cli.main(["--config", str(settings), "run"]) == 130


def test_synology_example(settings, tmp_path):
    text = (ROOT / "deploy/synology/config.example.toml").read_text()
    (tmp_path / "karakeep-api-key").write_text("SYNTHETIC")
    for name in ("id_ed25519", "host"):
        subprocess.run(
            [
                "/usr/bin/ssh-keygen",
                "-q",
                "-t",
                "ed25519",
                "-N",
                "",
                "-C",
                "synthetic",
                "-f",
                tmp_path / name,
            ],
            check=True,
            timeout=10,
        )
    pin = tmp_path / "known_hosts"
    pub = (tmp_path / "host.pub").read_text()
    pin.write_text("100.64.0.20 " + pub)
    settings.write_text(
        text.replace("/secrets/", f"{tmp_path}/")
        .replace('"/data"', f'"{tmp_path}/data"')
        .replace("REPLACE_WITH_", "fixture")
    )
    c = config.load(settings)
    assert not c.publication.enabled
    assert isinstance(c.transport, Rsync)
    doctor.doctor(c, offline=True, probe=False)
    with pytest.raises(ConfigError):
        config.separate(c, pin, settings)
    for host in ("*", "100.64.0.21", "100.64.0.20,*", "@cert-authority"):
        pin.write_text(host + " " + pub)
        with pytest.raises(ConfigError, match="exact SSH host pin"):
            config.load(settings)
    pin.write_text("100.64.0.20 ssh-ed25519 INVALID")
    with pytest.raises(ConfigError, match="host key pin"):
        doctor.doctor(config.load(settings), offline=True, probe=False)
    (tmp_path / "id_ed25519").write_text("INVALID")
    with pytest.raises(ConfigError, match="private SSH key"):
        doctor.doctor(config.load(settings), offline=True, probe=False)


def test_private_output(tmp_path, settings):
    # A pipe (for example, a container log collector) must never see raw links.
    proc = subprocess.run(
        [
            sys.executable,
            "-m",
            "karakeep_publisher.cli",
            "--config",
            str(settings),
            "preview",
            "--format",
            "json",
        ],
        capture_output=True,
        timeout=10,
        check=False,
    )
    assert proc.returncode == 2
    assert not proc.stdout
    assert b"private terminal" in proc.stderr


@pytest.mark.parametrize(
    ("args", "exit_code"), [("--help", 0), ("--version", 0), ("health", 6)]
)
def test_help_version_and_health_skip_scan_imports(settings, args, exit_code):
    script = """\
import sys
from karakeep_publisher.cli import main

try:
    result = main(sys.argv[1:])
except SystemExit as error:
    result = error.code

assert 'karakeep_publisher.karakeep' not in sys.modules
assert 'httpx' not in sys.modules
assert 'tldextract' not in sys.modules
sys.exit(result)
"""
    proc = subprocess.run(
        [sys.executable, "-c", script, "--config", str(settings), args],
        capture_output=True,
        timeout=10,
        check=False,
    )
    assert proc.returncode == exit_code, proc.stderr.decode()


def test_tcp_failure(monkeypatch, tmp_path):
    t = Rsync("100.64.0.1", "user", tmp_path / "a", tmp_path / "b")

    def fail(*args, **kwargs):
        raise OSError("CANARY")

    monkeypatch.setattr(doctor.socket, "getaddrinfo", fail)
    with pytest.raises(TransportError, match="DNS"):
        doctor.connectivity(t)
    monkeypatch.setattr(
        doctor.socket, "getaddrinfo", lambda *a, **kw: [(0, 0, 0, "", (t.host, 22))]
    )
    monkeypatch.setattr(doctor.socket, "create_connection", fail)
    with pytest.raises(TransportError, match="TCP"):
        doctor.connectivity(t)


def test_key_rotation_with_symlink_rejected(settings, tmp_path):
    c = config.load(settings)
    token = c.karakeep.api_key_file
    token.rename(tmp_path / "other")
    token.symlink_to(tmp_path / "other")
    with pytest.raises(ConfigError):
        config.read_token(token)


def test_disabled_during_scan(settings, tmp_path, monkeypatch):
    text = settings.read_text()
    settings.write_text(text.replace("enabled=false", "enabled=true"))

    def disable(c):
        settings.write_text(text)
        return Selection([], {"total": 0})

    monkeypatch.setattr(orchestration.karakeep, "scan", disable)
    assert cli.main(["--config", str(settings), "publish"]) == 2
    assert not list((tmp_path / "out").iterdir())


def test_scheduler_rechecks_between_ticks(settings, tmp_path, monkeypatch):
    text = settings.read_text()
    settings.write_text(text.replace("enabled=false", "enabled=true"))
    c = config.load(settings)
    waits = []

    def stop(duration):
        waits.append(duration)
        settings.write_text(text)
        if len(waits) == 2:
            raise KeyboardInterrupt

    with pytest.raises(KeyboardInterrupt):
        orchestration.run(c, config_path=settings, sleep=stop, jitter=lambda: 0)
    assert waits == [900, 30]


@pytest.mark.parametrize("bad", ["*.example.org", "UPPER.org", "abc", "bad.org/"])
def test_exact_query_configuration(settings, bad):
    initial = settings.read_text()
    privacy = """
[privacy]
allowed_hosts=["example.org"]
deny_hosts=["intranet.example.org"]
deny_paths=["/billing"]
[privacy.allowed_query_keys]
"example.org"=["v"]
"""
    settings.write_text(initial + privacy)
    p = config.load(settings).privacy
    with pytest.raises(TypeError):
        p.allowed_query_keys["example.org"] = ("extra",)
    assert p.allowed_hosts == ("example.org",)
    assert p.allowed_query_keys == {"example.org": ("v",)}
    settings.write_text(initial + privacy.replace("example.org", bad))
    with pytest.raises(ConfigError):
        config.load(settings)
