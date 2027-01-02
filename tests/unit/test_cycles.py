# SPDX-License-Identifier: GPL-3.0-only
import json
import os
import shutil
import sqlite3
import subprocess
import sys
import xml.etree.ElementTree as ET
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from html import unescape
from uuid import UUID

import pytest

from karakeep_publisher import orchestration as app
from karakeep_publisher import render, state
from karakeep_publisher.models import (
    FILES,
    ApiError,
    Busy,
    Candidate,
    Config,
    Feed,
    Karakeep,
    Local,
    Publication,
    PublicLink,
    Selection,
    StateError,
    TransportError,
)

pytestmark = pytest.mark.unit
NOW = datetime(2025, 1, 1, tzinfo=UTC)
LATER = NOW + timedelta(days=1)
OLD = NOW - timedelta(days=5000)
FIRST = Candidate(
    "id-CANARY",
    OLD,
    "https://example.org/a?a=x&b=y",
    'Sam\'s <script> & "😀"',
    "<img src=x onerror=steal()>",
)
SECOND = Candidate("b", OLD, "https://example.org/b", "second")


@pytest.fixture
def setup(tmp_path, monkeypatch):
    data = tmp_path / "data"
    out = tmp_path / "public"
    data.mkdir(mode=0o700)
    out.mkdir(mode=0o700)
    c = Config(
        Karakeep("https://api.invalid", tmp_path / "key", "list", "tag"),
        Feed(
            "A & B",
            "<links>",
            "https://bookmarks.nedrichards.com/",
            include_scraped_description=True,
        ),
        Publication(data, True),
        Local(out),
    )
    links = [FIRST]
    monkeypatch.setattr(
        app.karakeep, "scan", lambda _: Selection(links, {"total": len(links)})
    )
    return c, links, data, out


def read(out):
    return json.loads((out / "feed.json").read_bytes())["items"]


def files(out):
    return {p.name: p.read_bytes() for p in out.iterdir()}


def test_lifecycle_window_and_delay(setup):
    c, links, data, out = setup
    assert app.preview(c, clock=lambda: NOW).links
    assert not list(data.iterdir())
    assert app.publish(c, lambda: NOW)["transferred"]
    (original,) = read(out)
    assert original["date_published"] == state.iso(OLD)
    with state.database(c) as db:
        identity = state.identities(db)[FIRST.id]
        assert identity.active
        assert original["id"] == "urn:uuid:" + identity.public_id
        assert db.execute("SELECT published FROM identity").fetchone()[
            0
        ] == state.stamp(NOW)
    snapshot = files(out)
    assert not app.publish(c, lambda: LATER)["transferred"]
    assert state.status(c, LATER)["healthy"]
    assert state.status(c, LATER)["last_publish"] == state.iso(NOW)
    assert files(out) == snapshot
    links[:] = [replace(FIRST, title="edit"), replace(SECOND, created_at=LATER)]
    assert app.publish(c, lambda: LATER)["held"] == 1
    assert read(out) == [original | {"title": "edit"}]
    links.clear()
    app.publish(c, lambda: LATER)
    assert not read(out)
    assert len(files(out)) == 3
    assert not ET.parse(out / "feed.xml").findall(".//item")
    assert b"<li " not in (out / "index.html").read_bytes()
    links.extend([FIRST, SECOND])
    app.publish(c, lambda: LATER)
    assert read(out)[1] == original
    links.reverse()
    assert not app.publish(c, lambda: LATER)["transferred"]
    changed = replace(c, feed=replace(c.feed, max_items=1, title="Other"))
    assert app.publish(changed, lambda: LATER)["transferred"]
    assert len(read(out)) == 1
    with pytest.raises(StateError):
        app.publish(replace(c, karakeep=replace(c.karakeep, exclusion_tag_id="other")))


def test_full_history(setup):
    c, links, _, out = setup
    links[:] = [
        Candidate(str(i), OLD + timedelta(days=i), f"https://example.org/{i}", "title")
        for i in range(80)
    ]
    app.publish(c, lambda: NOW)
    assert [x["url"] for x in read(out)] == [x.url for x in links[:29:-1]]
    history = app.preview(c, all_eligible=True, clock=lambda: NOW)
    assert [x.url for x in history.links] == [x.url for x in reversed(links)]


def test_format_contract(setup):
    c, links, _, _out = setup
    saved = datetime.fromisoformat("2020-02-03T04:05:06.987654+02:00")
    links[:] = [replace(FIRST, created_at=saved)]
    proposal = app.plan(
        c, None, Selection(links, {}), NOW, make_id=lambda: UUID(int=1, version=4)
    )
    bundle = render.render(c.feed, proposal.links, NOW)
    assert bundle == render.render(c.feed, proposal.links, NOW)
    assert all(b"CANARY" not in x for x in bundle.values())
    root = ET.fromstring(bundle["feed.xml"])
    item = root.find("./channel/item")
    assert root.findtext("./channel/lastBuildDate") == "Wed, 01 Jan 2025 00:00:00 GMT"
    assert item.findtext("pubDate") == "Mon, 03 Feb 2020 02:05:06 GMT"
    j = json.loads(bundle["feed.json"])
    (record,) = j["items"]
    assert record["id"] == item.findtext("guid")
    assert item.find("guid").attrib == {"isPermaLink": "false"}
    assert item.findtext("title") == 'Sam\'s &lt;script&gt; &amp; "😀"'
    assert record["title"] == unescape(item.findtext("title")) == FIRST.title
    assert record["date_published"] == "2020-02-03T02:05:06Z"
    assert (
        record["content_text"]
        == unescape(item.findtext("description"))
        == FIRST.description
    )
    assert item.findtext("description").startswith("&lt;")
    html = bundle["index.html"].decode()
    assert '<time datetime="2020-02-03T02:05:06Z">03 Feb 2020</time>' in html
    assert "a=x&amp;b=y" in html
    assert "<script" not in html
    assert "<img" not in html
    assert 'rel="noopener noreferrer"' in html
    assert 'lang="en-GB"' in html
    for file, old, new in [
        ("index.html", b"<main>", b"<script>"),
        ("feed.json", b"example", b"changed"),
        ("feed.xml", b"example", b"changed"),
    ]:
        with pytest.raises(StateError):
            render.validate(
                bundle | {file: bundle[file].replace(old, new)},
                c.feed,
                proposal.links,
                NOW,
            )


def test_rss_quotes_survive_xml_parsing(setup):
    c, links, _, out = setup
    feed = replace(c.feed, title="Nick's Bookmarks", description='Nick\'s "links"')
    links[:] = [replace(FIRST, title='A "reader\'s" guide', description="What's new?")]
    app.publish(replace(c, feed=feed), lambda: NOW)

    channel = ET.parse(out / "feed.xml").find("channel")
    assert channel.findtext("title") == feed.title
    assert channel.findtext("description") == feed.description
    assert channel.findtext("item/title") == links[0].title
    assert channel.findtext("item/description") == links[0].description


def test_rss_fix_refreshes_unchanged_bookmarks_once(setup, monkeypatch):
    c, _, _, out = setup
    with monkeypatch.context() as previous:
        previous.setattr(render, "FORMAT_VERSION", 3)
        app.publish(c, lambda: NOW)
    original = read(out)
    assert app.publish(c, lambda: LATER)["transferred"]
    assert read(out) == original
    assert not app.publish(c, lambda: LATER)["transferred"]


@pytest.mark.parametrize("description", [None, FIRST.title])
def test_title_is_not_repeated_as_content(setup, description):
    c, links, _, out = setup
    links[:] = [replace(FIRST, description=description)]
    app.publish(c, lambda: NOW)
    (item,) = read(out)
    assert item["title"] == FIRST.title
    assert item["content_text"] == ""
    assert ET.parse(out / "feed.xml").find("./channel/item/description") is None


@pytest.mark.parametrize(
    "failure", ["fsync", "rename", "reserve", "pending", "mid", "confirm", "size"]
)
def test_crash_boundaries(setup, monkeypatch, failure):
    c, links, _data, out = setup
    app.publish(c, lambda: NOW)
    original = files(out)
    links.append(SECOND)

    def abort(*args, **kwargs):
        raise OSError("full")

    def fail_transfer(target, path, sums):
        if failure == "mid":
            os.replace(path / "feed.xml", out / "feed.xml")
        raise TransportError("interrupted")

    with monkeypatch.context() as m:
        if failure in ("fsync", "rename"):
            m.setattr(os, "fsync" if failure == "fsync" else "replace", abort)
        elif failure in ("reserve", "confirm"):
            m.setattr(state, failure, abort)
        elif failure == "size":
            m.setattr(render, "MAX_FILE", 20)
        else:
            m.setattr(app.transport, "send", fail_transfer)
        with pytest.raises((OSError, TransportError, StateError)):
            app.publish(c, lambda: LATER)
    pending = failure in ("pending", "mid", "confirm")
    status = state.status(c, LATER)
    assert status["pending"] == pending
    assert status["last_publish"] == state.iso(NOW)
    if failure not in ("mid", "confirm"):
        assert files(out) == original
    if failure == "confirm":
        transferred = read(out)[0]
        assert app.publish(c, lambda: LATER + timedelta(hours=1))["transferred"]
        assert read(out)[0] == transferred
    else:
        links.pop()  # revoked while pending, previous confirmed hash now matches
        assert bool(app.publish(c, lambda: LATER)["transferred"]) == pending
        assert files(out) == original
    assert not state.status(c, LATER)["pending"]


def test_backup_and_guard(setup):
    c, _, data, out = setup
    with state.lock(data), pytest.raises(Busy):
        app.publish(c)
    child = subprocess.run(
        [
            sys.executable,
            "-c",
            "from karakeep_publisher.state import lock;import os,sys,pathlib\nwith lock(pathlib.Path(sys.argv[1])):os._exit(42)",
            str(data),
        ],
        check=False,
        timeout=10,
    )
    assert child.returncode == 42
    app.publish(c, lambda: NOW)
    backup = data.parent / "backup"
    with state.database(c) as db:
        state.backup(db, backup)
        with pytest.raises(FileExistsError):
            state.backup(db, backup)
    assert backup.stat().st_mode & 0o077 == 0
    path = data / "state.sqlite3"
    shutil.copyfile(backup, path)
    assert app.publish(c, lambda: NOW)["transferred"]
    with sqlite3.connect(path) as db:
        db.execute("PRAGMA user_version=99")
    db.close()
    with pytest.raises(StateError):
        app.publish(c)
    path.write_bytes(b"garbage")
    with pytest.raises(sqlite3.DatabaseError):
        app.publish(c)
    assert set(files(out)) == set(FILES)


def test_migration_rollback(setup, monkeypatch):
    c, _, data, _ = setup
    path = data / "state.sqlite3"
    path.touch(mode=0o600)
    with sqlite3.connect(path) as db:
        db.execute(state.BASE)
        db.execute(state.ITEMS)
        db.execute("PRAGMA user_version=1")
        db.execute(
            "INSERT INTO publication(singleton,binding,started) VALUES (1,?,?)",
            (state.binding(c), state.stamp(NOW)),
        )
    db.close()
    with pytest.raises(StateError, match="migration"):
        state.status(c, NOW)
    with monkeypatch.context() as m:
        m.setattr(state, "MIGRATE", "invalid")
        with pytest.raises(sqlite3.Error):
            app.publish(c)
    backup = data / "before-v2.sqlite3"
    assert backup.exists()
    for file in [backup, path]:
        db = sqlite3.connect(file)
        assert db.execute("PRAGMA user_version").fetchone()[0] == 1
        db.close()
    backup.rename(data / "saved")
    app.publish(c)
    with state.database(c) as current:
        assert current.execute("PRAGMA user_version").fetchone()[0] == 2


def test_schedule_health(setup, monkeypatch):
    c, _, _, _ = setup

    def failed(_):
        raise ApiError("unavailable")

    with monkeypatch.context() as m:
        m.setattr(app.karakeep, "scan", failed)
        with pytest.raises(ApiError):
            app.publish(c, lambda: NOW)
        assert state.status(c, NOW)["healthy"]
        assert not state.status(c, LATER)["healthy"]
        waits = []

        def stop(delay):
            waits.append(delay)
            if len(waits) == 8:
                raise KeyboardInterrupt

        with pytest.raises(KeyboardInterrupt):
            app.run(c, sleep=stop, jitter=lambda: 0)
        assert waits == [30, 60, 120, 240, 480, 900, 900, 900]
    app.publish(c, lambda: LATER)
    assert state.status(c, LATER)["healthy"]
    assert not state.status(c, LATER)["failure_code"]


def test_scheduler_single_instance(setup):
    c, _, data, _ = setup
    with state.lock(data, scheduler=True), pytest.raises(Busy):
        app.run(c, sleep=lambda _: pytest.fail("scheduler overlapped"))


def test_damaged_pending_metadata(setup):
    c, _, data, out = setup
    app.publish(c, lambda: NOW)
    before = files(out)
    db = sqlite3.connect(data / "state.sqlite3")
    with db:
        db.execute(
            "UPDATE publication SET pending=confirmed,pending_built=built,checksums='{}'"
        )
    db.close()
    with pytest.raises(StateError):
        app.publish(c, lambda: LATER)
    assert files(out) == before


def test_missing_schema_column_prevents_transport(setup):
    c, links, data, out = setup
    app.publish(c, lambda: NOW)
    baseline = files(out)
    db = sqlite3.connect(data / "state.sqlite3")
    with db:
        db.execute("ALTER TABLE publication DROP COLUMN reconcile")
    db.close()
    links.clear()
    with pytest.raises(StateError):
        app.publish(c, lambda: LATER)
    assert files(out) == baseline


@pytest.mark.parametrize(
    ("name", "old", "new"),
    [
        ("feed.xml", b"</item>", b"<enclosure url='https://example.org' /></item>"),
        ("index.html", b"noopener noreferrer", b"opener"),
        ("index.html", b"<style>", b"<style>@import url('https://example.org');"),
        ("index.html", b"<title>", b"<title>unexpected"),
        ("feed.json", b'"title":', b'"title":"CANARY","title":'),
    ],
)
def test_modified_bundle_rejected(setup, name, old, new):
    c, links, _, _ = setup
    p = app.plan(c, None, Selection(links, {}), NOW)
    b = render.render(c.feed, p.links, NOW)
    assert old in b[name]
    b[name] = b[name].replace(old, new)
    with pytest.raises(StateError):
        render.validate(b, c.feed, p.links, NOW)


@pytest.mark.parametrize(
    "mutation",
    [
        "DELETE FROM publication",
        "UPDATE publication SET confirmed='broken'",
        "UPDATE publication SET built=NULL",
        "UPDATE publication SET pending_built=12",
        "UPDATE publication SET pending=confirmed",
        "UPDATE publication SET last_publish=NULL",
        "UPDATE identity SET uuid='00000000-0000-0000-0000-000000000000'",
        "CREATE TRIGGER unexpected BEFORE UPDATE ON publication BEGIN SELECT 1; END",
    ],
)
def test_corrupt_state_never_transfers(setup, mutation):
    c, links, data, out = setup
    app.publish(c, lambda: NOW)
    before = files(out)
    db = sqlite3.connect(data / "state.sqlite3")
    with db:
        db.execute(mutation)
    db.close()
    links.clear()
    with pytest.raises(StateError):
        app.publish(c, lambda: LATER)
    assert files(out) == before


def test_orphan_journal_and_unsafe_preview_output(setup):
    c, _, data, out = setup
    journal = data / "state.sqlite3-journal"
    journal.touch(mode=0o600)
    with pytest.raises(StateError):
        app.publish(c)
    assert not list(out.iterdir())
    with pytest.raises(StateError):
        app.write_files(data, {})
    with pytest.raises(StateError):
        app.write_files(out, {"feed.xml": b"x"})


def test_backup_failure_removes_incomplete_copy(setup, monkeypatch):
    c, _, data, _ = setup
    app.publish(c)
    target = data.parent / "backup"

    def failed(_):
        raise OSError("full")

    with state.database(c) as db:
        monkeypatch.setattr(state, "sync_dir", failed)
        with pytest.raises(OSError, match="^full$"):
            state.backup(db, target)
    assert not target.exists()


def test_invalid_counts_cannot_leak_to_status(setup):
    c, _, data, _ = setup
    app.publish(c, lambda: NOW)
    db = sqlite3.connect(data / "state.sqlite3")
    with db:
        db.execute("UPDATE publication SET counts=?", (json.dumps({"CANARY": 1}),))
    db.close()
    with pytest.raises(StateError) as exc:
        state.status(c, NOW)
    assert "CANARY" not in str(exc.value)


def test_orphan_symlink_never_opened(setup):
    c, _, data, _ = setup
    app.publish(c, lambda: NOW)
    (data / "state.sqlite3-journal").symlink_to(data / "state.sqlite3")
    from karakeep_publisher.models import ConfigError

    with pytest.raises(ConfigError):
        app.publish(c, lambda: LATER)


def test_departures_group_by_utc_save_day():
    feed = Feed("Reading", "Links", "https://example.org/")
    assert b"No bookmarks yet." in render.render(feed, [], NOW)["index.html"]
    links = [
        PublicLink(
            str(UUID(int=i + 1)),
            f"https://example.org/{i}",
            f"Link {i}",
            None if i else "<note>",
            saved,
        )
        for i, saved in enumerate([LATER, NOW + timedelta(hours=23), NOW])
    ]
    page = render.render(feed, links, LATER)["index.html"].decode()
    assert page.count("<section>") == 2
    assert "<h2>Thursday <small>02 Jan 2025</small></h2>" in page
    assert page.count("<h2>Wednesday <small>01 Jan 2025</small></h2>") == 1
    assert (
        page.index("Link 0")
        < page.index("Wednesday")
        < page.index("Link 1")
        < page.index("Link 2")
    )
    assert page.count("<time ") == 3
    assert page.count("<p>") == 2
    assert "<p>&lt;note&gt;</p>" in page


def test_window_matches_full_history_across_ties(setup):
    c, *_ = setup
    c = replace(c, feed=replace(c.feed, max_items=2))
    links = [
        replace(FIRST, id=key, created_at=OLD + timedelta(microseconds=delta))
        for key, delta in [("c", 1), ("a", 0), ("b", 1), ("z", 2), ("d", 1)]
    ]
    selection = Selection(links, {})
    full = app.plan(c, None, selection, NOW, all_eligible=True)
    window = app.plan(c, None, selection, NOW)
    assert [x.id for x in full.chosen] == ["z", "b", "c", "d", "a"]
    assert window.chosen == full.chosen[:2]
    assert window.counts == full.counts == {"held": 0, "window": 2}


def test_status_preserves_sanitized_rejection_counts(setup):
    c, *_ = setup
    app.publish(c, lambda: NOW)
    with state.database(c, create=NOW) as db:
        assert db is not None
        db.execute(
            "UPDATE publication SET counts=?",
            (json.dumps({"unsafe": 2, "unsafe_unknown_query": 2}),),
        )
        db.commit()
    assert state.status(c, NOW)["counts"] == {"unsafe": 2, "unsafe_unknown_query": 2}
    with state.database(c, create=NOW) as db:
        assert db is not None
        db.execute(
            "UPDATE publication SET counts=?", (json.dumps({"unsafe_CANARY": 1}),)
        )
        db.commit()
    with pytest.raises(StateError):
        state.status(c, NOW)
