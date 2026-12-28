# SPDX-License-Identifier: GPL-3.0-only
"""Adversarial integration across API, fresh pending reconciliation and transport."""

import json
from copy import deepcopy
from datetime import UTC, datetime
from pathlib import Path

import httpx
import pytest

from karakeep_publisher import orchestration, state, transport
from karakeep_publisher.models import (
    FILES,
    Config,
    Feed,
    Karakeep,
    Local,
    Publication,
    TransportError,
)

pytestmark = pytest.mark.unit


@pytest.mark.parametrize("control", ["list", "ai"])
def test_pending_retry_with_private_tracking_variant(tmp_path, monkeypatch, control):
    replies = json.loads(
        (Path(__file__).parent.parent / "fixtures/account.json").read_bytes()
    )
    account = replies["/api/v1/bookmarks"]["bookmarks"]
    link = account[0]
    hidden = deepcopy(link)
    hidden["id"] = "hiddenCopy"
    hidden["content"]["url"] += "?fbclid=" + "z" * 48
    account.append(hidden)
    other = deepcopy(link)
    other["id"] = "other"
    other["content"]["url"] = "https://example.org/keep"
    account.append(other)
    key = tmp_path / "key"
    key.touch(mode=0o600)
    key.write_text("TOKEN-CANARY")
    data = tmp_path / "data"
    out = tmp_path / "out"
    for directory in (out, data):
        directory.mkdir(mode=0o700)
    config = Config(
        Karakeep("https://fixture.invalid", key, "hidden", "secret"),
        Feed("Test", "Test", "https://bookmarks.nedrichards.com/"),
        Publication(data, True),
        Local(out),
    )

    def respond(self, request):
        assert request.method == "GET"
        assert request.url.host == "fixture.invalid"
        payload = json.dumps(replies[request.url.path]).encode()
        return httpx.Response(
            200,
            headers={"Content-Type": "application/json"},
            stream=httpx.ByteStream(payload),
        )

    monkeypatch.setattr(httpx.HTTPTransport, "handle_request", respond)

    def now():
        return datetime(2026, 1, 1, tzinfo=UTC)

    send = transport.send

    def lost_ack(target, stage, sums):
        assert all(b"CANARY" not in (stage / name).read_bytes() for name in FILES)
        send(target, stage, sums)
        raise TransportError("lost acknowledgement")

    with monkeypatch.context() as m:
        m.setattr(transport, "send", lost_ack)
        with pytest.raises(TransportError):
            orchestration.publish(config, now)
    assert state.status(config, now())["pending"]
    initial = json.loads((out / "feed.json").read_bytes())["items"]
    assert len(initial) == 2
    if control == "list":
        replies["/api/v1/lists/hidden/bookmarks"]["bookmarks"] = [hidden]
    else:
        hidden["tags"] = [{"id": "secret", "name": "private", "attachedBy": "ai"}]
        replies["/api/v1/tags/secret"].update(
            numBookmarks=1, numBookmarksByAttachedType={"ai": 1}
        )
    orchestration.publish(config, now)
    assert not state.status(config, now())["pending"]
    for name in FILES:
        raw = (out / name).read_bytes()
        assert b"example.com/story" not in raw
        assert b"CANARY" not in raw
        assert b"example.org/keep" in raw
    (retained,) = json.loads((out / "feed.json").read_bytes())["items"]
    assert retained in initial
