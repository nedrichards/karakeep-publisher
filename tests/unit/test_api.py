# SPDX-License-Identifier: GPL-3.0-only
import json
from copy import deepcopy
from dataclasses import replace
from datetime import UTC, datetime
from pathlib import Path
from types import SimpleNamespace

import httpx
import pytest

from karakeep_publisher import karakeep as api
from karakeep_publisher.models import (
    UNSAFE_REASONS,
    ApiError,
    Config,
    Feed,
    Karakeep,
    Local,
    Publication,
)
from karakeep_publisher.orchestration import plan

pytestmark = pytest.mark.unit

LIST = "/api/v1/lists"
TAG = "/api/v1/tags/secret"
ALL = "/api/v1/bookmarks"
MEMBERS = LIST + "/hidden/bookmarks"


@pytest.fixture
def mock(tmp_path, monkeypatch):
    token = tmp_path / "token"
    token.touch(mode=0o600)
    token.write_text("CANARY_TOKEN")
    c = Config(
        Karakeep("https://fixture.invalid", token, "hidden", "secret"),
        Feed("Links", "Test", "https://example.org/"),
        Publication(tmp_path),
        Local(tmp_path),
    )
    replies = json.loads(
        (Path(__file__).parents[1] / "fixtures/account.json").read_bytes()
    )
    account = replies[ALL]["bookmarks"]
    env = SimpleNamespace(
        c=c,
        replies=replies,
        account=account,
        item=account[0],
        members=replies[MEMBERS]["bookmarks"],
        lists=replies[LIST]["lists"],
        tag=replies[TAG],
        calls=[],
        hook=lambda path: None,
        delays=[],
    )

    def respond(self, request):
        path = request.url.path
        assert request.method == "GET"
        assert request.url.host == "fixture.invalid"
        assert request.url.scheme == "https"
        assert request.headers["Authorization"] == "Bearer CANARY_TOKEN"
        assert "CANARY" not in str(request.url)
        params = dict(request.url.params)
        cursor = params.pop("cursor", None)
        if path in (ALL, MEMBERS):
            assert params == {
                "limit": str(env.c.karakeep.page_size),
                "sortOrder": "desc",
                "includeContent": "false",
            }
        else:
            assert not params
            assert not cursor
        env.calls.append(path)
        error = env.hook(path)
        if error is not None:
            return error
        obj = replies[(path, cursor)] if cursor else replies[path]
        return httpx.Response(
            200,
            headers={"Content-Type": "application/json; charset=UTF-8"},
            stream=httpx.ByteStream(json.dumps(obj).encode()),
        )

    monkeypatch.setattr(httpx.HTTPTransport, "handle_request", respond)
    monkeypatch.setattr(api.time, "sleep", env.delays.append)
    monkeypatch.setenv("HTTPS_PROXY", "https://proxy.invalid")
    return env


def test_union_and_window(mock, caplog):
    e = mock
    e.item["tags"] = []
    for i in range(1, 61):
        row = deepcopy(e.item)
        row["id"] = f"i{i:02}"
        row["content"]["url"] += f"/{i}"
        row["createdAt"] = f"2020-01-01T00:{i - 1:02}:00Z"
        e.account.append(row)
    for i in [1, 2, 3]:
        e.account[i]["tags"] = [
            {
                "id": "secret",
                "name": "private",
                "attachedBy": "ai" if i == 1 else "human",
            }
        ]
    e.tag.update(numBookmarks=3, numBookmarksByAttachedType={"ai": 1, "human": 2})
    e.members.extend([e.account[3], e.account[60]])
    e.account[60]["content"]["url"] = e.item["content"]["url"] + "?utm_source=foo"
    e.account[59]["content"]["url"] = e.account[58]["content"]["url"]
    e.replies[ALL]["bookmarks"] = e.account[:40]
    e.replies[ALL]["nextCursor"] = "opaque==/+&"
    e.replies[ALL, "opaque==/+&"] = {"bookmarks": e.account[40:], "nextCursor": None}
    e.replies[MEMBERS]["bookmarks"] = e.members[:1]
    e.replies[MEMBERS]["nextCursor"] = "opaque==/+&"
    e.replies[MEMBERS, "opaque==/+&"] = {"bookmarks": e.members[1:], "nextCursor": None}
    selection = api.scan(e.c)
    assert e.calls == [LIST, TAG, ALL, ALL, MEMBERS, MEMBERS, LIST, TAG] * 2
    assert selection.counts == {
        **{f"unsafe_{r}": 0 for r in UNSAFE_REASONS},
        "total": 61,
        "private": 5,
        "duplicate": 1,
        "unsafe": 0,
        "non_link": 0,
        "eligible": 55,
    }
    assert {r.id for r in selection.links} == {
        f"i{i:02}" for i in range(4, 60) if i != 58
    }
    at = datetime(2026, 1, 1, tzinfo=UTC)
    window = plan(e.c, None, selection, at).links
    assert len(window) == 50
    assert window[0].url.endswith("/58")
    assert len(plan(e.c, None, selection, at, all_eligible=True).links) == 55
    assert "CANARY" not in repr(window) + caplog.text


def test_individual_unsafe(mock):
    mock.item["content"]["title"] = None
    for n, content in enumerate(
        [
            {"type": "text", "text": "CANARY"},
            {"type": "asset", "assetType": "pdf", "assetId": "CANARY"},
            {"type": "link", "url": "https://example.com/a", "title": "a\u202eb"},
            {"type": "link", "url": "https://example.com/story?access_token=CANARY"},
        ]
    ):
        mock.account.append(dict(mock.item, id=str(n), content=content))
    result = api.scan(mock.c)
    assert result.counts == {
        **{f"unsafe_{r}": 0 for r in UNSAFE_REASONS},
        "unsafe_display": 1,
        "unsafe_query": 1,
        "total": 5,
        "eligible": 1,
        "private": 0,
        "duplicate": 0,
        "unsafe": 2,
        "non_link": 2,
    }
    assert result.links[0].title == "example.com"
    assert result.links[0].description is None
    c = replace(mock.c, feed=replace(mock.c.feed, include_scraped_description=True))
    assert api.scan(c).links[0].description == "CANARY_DESCRIPTION"
    mock.members.append(mock.account[-1])
    assert api.scan(c).links == []


@pytest.mark.parametrize(
    "mutate",
    [
        lambda e: e.lists.clear(),
        lambda e: e.lists[0].pop("icon"),
        lambda e: e.lists[0].update(icon=False),
        lambda e: e.lists[0].update(parentId=[]),
        lambda e: e.item["assets"][0].update(assetType="unexpected"),
        lambda e: e.lists.append(e.lists[0]),
        lambda e: e.lists[0].update(id="wrong"),
        lambda e: e.lists[0].update(type="smart"),
        lambda e: e.lists[0].pop("type"),
        lambda e: e.lists[0].update(public=0),
        lambda e: e.lists[0].update(public=True),
        lambda e: e.lists[0].update(userRole="viewer"),
        lambda e: e.lists[0].update(hasCollaborators=True),
        lambda e: e.lists[0].update(parentId="p"),
        lambda e: e.lists.append(dict(e.lists[0], id="nested", parentId="hidden")),
        lambda e: e.tag.update(id="invalid"),
        lambda e: e.tag.update(name="renamed"),
        lambda e: e.tag.update(numBookmarks=True),
        lambda e: e.tag.clear(),
        lambda e: e.item.pop("tags"),
        lambda e: e.item.update(tags={}),
        lambda e: e.item["tags"][0].update(attachedBy="other"),
        lambda e: e.item["tags"][0].update(name="private"),
        lambda e: e.item["tags"][0].update(id="secret"),
        lambda e: e.item.update(createdAt="yesterday"),
        lambda e: e.item.update(archived=1),
        lambda e: e.item.update(id=True),
        lambda e: e.item["content"].update(type="unknown"),
        lambda e: e.item["content"].update(url=2),
        lambda e: e.item["content"].update(description=False),
        lambda e: e.item["content"].update(type="text"),
        lambda e: e.item["content"].update(type="asset", assetType="other"),
        lambda e: e.members.append(dict(e.item, id="ghost")),
        lambda e: e.members.append(dict(e.item, tags=[])),
        lambda e: e.account.append(e.item),
        lambda e: e.account.append(dict(e.item, id="other", userId="other")),
        lambda e: e.replies[MEMBERS].pop("nextCursor"),
        lambda e: e.replies[ALL].pop("nextCursor"),
        lambda e: e.replies[ALL].update(nextCursor=1),
        lambda e: e.replies[MEMBERS].update(nextCursor="empty"),
        lambda e: e.replies[ALL].update(bookmarks=["x"]),
    ],
)
def test_invalid(mock, mutate):
    mutate(mock)
    with pytest.raises(ApiError):
        api.scan(mock.c)


@pytest.mark.parametrize("phase", [LIST, TAG, ALL, MEMBERS])
def test_changed(mock, phase):
    def hook(path):
        if path == phase and mock.calls.count(path) == 2:
            if phase == LIST:
                mock.lists[0]["name"] = "changed"
            if phase == TAG:
                mock.tag.update(numBookmarks=10)
            if phase == ALL:
                mock.item["content"]["title"] = "changed"
            if phase == MEMBERS:
                mock.members.append(mock.item)

    mock.hook = hook
    with pytest.raises(ApiError):
        api.scan(mock.c)


@pytest.mark.parametrize(
    "raw", [b"{", b"[]", b'{"x":1,"x":2}', b'{"x":NaN}', b'{"x":"\xff"}']
)
def test_malformed(mock, raw):
    mock.hook = lambda path: httpx.Response(
        200, headers={"Content-Type": "application/json"}, stream=httpx.ByteStream(raw)
    )
    with pytest.raises(ApiError):
        api.scan(mock.c)


@pytest.mark.parametrize(
    "failure", [301, 302, 307, 401, 403, 404, 429, 500, 503, "timeout"]
)
def test_failures(mock, failure):
    def hook(path):
        if path == TAG:
            if failure == "timeout":
                raise httpx.ReadTimeout("CANARY")
            return httpx.Response(
                failure,
                headers={
                    "Retry-After": "99999",
                    "Location": "https://elsewhere.invalid/",
                },
                text="CANARY",
            )
        return None

    mock.hook = hook
    with pytest.raises(ApiError) as error:
        api.scan(mock.c)
    assert "CANARY" not in str(error.value)
    retry = failure in (429, 500, 503, "timeout")
    assert mock.calls == [LIST] + [TAG] * (3 if retry else 1)
    assert all(0 < d <= 15 for d in mock.delays)
    assert len(mock.delays) == (2 if retry else 0)


def test_recovery(mock):
    mock.hook = lambda path: httpx.Response(503) if len(mock.calls) == 1 else None
    assert api.scan(mock.c).links
    assert len(mock.delays) == 1


@pytest.mark.parametrize(
    "limit",
    [
        {"max_pages": 1},
        {"max_items": 1},
        {"max_bytes": 400},
        {"max_page_bytes": 100},
        {},
    ],
)
def test_bounds_and_cursor(mock, limit):
    mock.replies[ALL].update(nextCursor="same")
    mock.replies[ALL, "same"] = {
        "bookmarks": [dict(mock.item, id="next")],
        "nextCursor": "same",
    }
    with pytest.raises(ApiError):
        api.scan(replace(mock.c, karakeep=replace(mock.c.karakeep, **limit)))


def test_deadline(mock, monkeypatch):
    clock = iter((0, 301))
    monkeypatch.setattr(api.time, "monotonic", lambda: next(clock))
    with pytest.raises(ApiError, match="deadline"):
        api.scan(mock.c)
    assert not mock.calls


def test_tls_keylog_forbidden(mock, monkeypatch, tmp_path):
    log = tmp_path / "keylog"
    monkeypatch.setenv("SSLKEYLOGFILE", str(log))
    with pytest.raises(ApiError, match="TLS"):
        api.scan(mock.c)
    assert not log.exists()


@pytest.mark.parametrize(
    "bad",
    [
        {"content": {"type": "text", "text": False}},
        {"content": {"type": "asset", "assetType": "unknown", "assetId": "valid"}},
        {"modifiedAt": "tomorrow"},
        {"tags": [{"id": "secret", "name": " ", "attachedBy": "human"}]},
    ],
)
def test_invalid_required_fields(mock, bad):
    mock.item.update(bad)
    with pytest.raises(ApiError):
        api.scan(mock.c)


def test_reordered_duplicate_stability(mock):
    mock.account.append(dict(mock.item, id="z", modifiedAt="2025-01-01T00:00:00Z"))

    def reorder(path):
        if path == ALL:
            mock.account.reverse()

    mock.hook = reorder
    selection = api.scan(mock.c)
    assert [x.id for x in selection.links] == [mock.item["id"]]
    assert selection.counts["duplicate"] == 1


@pytest.mark.parametrize(
    "headers",
    [
        {"Content-Type": "text/html"},
        {"Content-Type": "application/json", "Content-Encoding": "gzip"},
    ],
)
def test_wrong_media_type_or_encoding(mock, headers):
    mock.hook = lambda path: httpx.Response(
        200, headers=headers, stream=httpx.ByteStream(b"CANARY")
    )
    with pytest.raises(ApiError):
        api.scan(mock.c)
    assert mock.calls == [LIST]


def test_empty_verified_account(mock):
    mock.account.clear()
    selection = api.scan(mock.c)
    assert not selection.links
    assert selection.counts["total"] == 0
    assert mock.calls == [LIST, TAG, ALL, MEMBERS, LIST, TAG] * 2


def test_full_withdrawal_and_readd(mock, tmp_path):
    from karakeep_publisher.orchestration import publish

    data = tmp_path / "state"
    out = tmp_path / "out"
    data.mkdir(mode=0o700)
    out.mkdir(mode=0o700)
    c = replace(
        mock.c, publication=Publication(data, enabled=True), transport=Local(out)
    )

    def tick():
        publish(c, lambda: datetime(2026, 1, 1, tzinfo=UTC))
        return json.loads((out / "feed.json").read_bytes())["items"]

    first = tick()
    assert len(first) == 1
    mock.members.append(mock.item)
    assert tick() == []
    mock.item["tags"] = [{"id": "secret", "name": "private", "attachedBy": "human"}]
    mock.tag.update(numBookmarks=1, numBookmarksByAttachedType={"human": 1})
    mock.members.clear()
    assert tick() == []
    mock.item["tags"] = []
    mock.tag.update(numBookmarks=0, numBookmarksByAttachedType={})
    assert tick() == first
    mock.item["content"]["url"] = "https://example.com/story?token=CANARY"
    assert tick() == []
    mock.item["content"]["url"] = "https://example.com/story"
    assert tick() == first
    mock.account.clear()
    assert tick() == []
    assert all(b"example.com/story" not in path.read_bytes() for path in out.iterdir())


def test_unrelated_list_type_can_be_absent_but_not_null(mock):
    other = mock.lists[0] | {"id": "other"}
    del other["type"]
    mock.lists.append(other)
    api.scan(mock.c)
    other["type"] = None
    with pytest.raises(ApiError):
        api.scan(mock.c)


def test_select_only_after_both_scans(mock, monkeypatch):
    from unittest.mock import Mock

    select = Mock(wraps=api._select)
    monkeypatch.setattr(api, "_select", select)
    api.scan(mock.c)
    assert mock.calls.count(ALL) == mock.calls.count(MEMBERS) == 2
    select.assert_called_once()
