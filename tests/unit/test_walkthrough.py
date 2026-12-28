# SPDX-License-Identifier: GPL-3.0-only
"""No socket, container or deployment needed. Use the installed CLI in process."""

import json
import os
import signal
import sys
from io import TextIOWrapper
from pathlib import Path

import httpx
import pytest

from karakeep_publisher import cli

pytestmark = pytest.mark.unit


def test_private_walkthrough(tmp_path, monkeypatch, capfd):
    fixture = Path(__file__).resolve().parents[1] / "fixtures/account.json"
    replies = json.loads(fixture.read_bytes())
    calls = []

    def respond(self, request):
        assert request.url.host == "fixture.invalid"
        assert request.method == "GET"
        assert request.headers["Authorization"] == "Bearer token-CANARY"
        calls.append(request.url.path)
        payload = json.dumps(replies[request.url.path]).encode()
        return httpx.Response(
            200,
            headers={"Content-Type": "application/json"},
            stream=httpx.ByteStream(payload),
        )

    monkeypatch.setattr(httpx.HTTPTransport, "handle_request", respond)
    path = tmp_path / "settings.toml"
    for d in ("state", "public"):
        (tmp_path / d).mkdir(mode=0o700)
    (tmp_path / "token").touch(mode=0o600)
    (tmp_path / "token").write_text("token-CANARY")
    settings = f"""[karakeep]
base_url="https://fixture.invalid"
api_key_file="{tmp_path}/token"
exclusion_list_id="hidden"
exclusion_tag_id="secret"
[feed]
title="Mock bookmarks"
description="A synthetic history"
base_url="https://bookmarks.nedrichards.com/"
[publication]
enabled=false
state_directory="{tmp_path}/state"
[transport]
type="local"
directory="{tmp_path}/public"
"""
    path.write_text(settings)

    def check(*args, expected=0):
        assert cli.main(["--config", str(path), *map(str, args)]) == expected

    old = os.umask(0o077)
    handlers = {s: signal.getsignal(s) for s in (signal.SIGINT, signal.SIGTERM)}
    try:
        check("publish", expected=2)
        check("doctor", "--offline")
        check("doctor")
        check("preview")
        review = tmp_path / "all.json"
        with TextIOWrapper(review.open("xb")) as private, monkeypatch.context() as m:
            m.setattr(sys, "stdout", private)
            check("preview", "--all-eligible", "--format", "json")
        assert json.loads(review.read_bytes())["items"]
        check("generate", "--output", tmp_path / "proposed")
        assert not list((tmp_path / "state").iterdir())
        assert not list((tmp_path / "public").iterdir())
        path.write_text(settings.replace("enabled=false", "enabled=true"))
        check("publish")
        check("publish")
        check("status")
        check("health")
        check("backup-state", tmp_path / "backup")
        assert calls.count("/api/v1/bookmarks") == 12
        bundle = {x.name: x.read_bytes() for x in (tmp_path / "public").iterdir()}
        assert set(bundle) == {"feed.xml", "feed.json", "index.html"}
        assert json.loads(bundle["feed.json"])["items"]
        assert all(b"CANARY" not in x for x in bundle.values())
        assert b"example.com" not in (tmp_path / "state/state.sqlite3").read_bytes()
        replies["/api/v1/bookmarks"].pop("nextCursor")
        check("publish", expected=3)
        assert bundle == {
            x.name: x.read_bytes() for x in (tmp_path / "public").iterdir()
        }
        logs = "".join(capfd.readouterr())
        assert "CANARY" not in logs
        assert "example.com" not in logs
        assert '"transferred": 1' in logs
        assert '"transferred": 0' in logs
        print(logs)
    finally:
        os.umask(old)
        for sig, h in handlers.items():
            signal.signal(sig, h)
