# SPDX-License-Identifier: GPL-3.0-only
"""Scan first on every attempt, including retries after ambiguous transfers."""

import heapq
import json
import os
import random
import sqlite3
import time
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import UUID, uuid4

from . import config, render, state, transport
from .models import (
    FILES,
    Candidate,
    Config,
    ConfigError,
    Failure,
    PublicLink,
    Selection,
    StateError,
)
lazy from . import karakeep

type Clock = Callable[[], datetime]


def now() -> datetime:
    return datetime.now(UTC).replace(microsecond=0)


@dataclass
class Plan:
    counts: dict[str, int]
    chosen: list[Candidate]
    links: list[PublicLink]
    built: datetime
    semantic: str
    changed: bool


def plan(
    c: Config,
    db: sqlite3.Connection | None,
    selection: Selection,
    at: datetime,
    *,
    all_eligible: bool = False,
    make_id: Callable[[], UUID] = uuid4,
) -> Plan:
    previous = state.identities(db)
    meta = state.metadata(db) if db is not None else None
    cutoff = at - timedelta(seconds=c.publication.new_bookmark_delay_seconds)
    mature = [
        x
        for x in selection.links
        if x.created_at <= cutoff or (x.id in previous and previous[x.id].active)
    ]
    counts = {
        **selection.counts,
        "held": len(selection.links) - len(mature),
        "window": min(len(mature), c.feed.max_items),
    }
    # Smallest age first, then ascending ID for identical save times.
    limit = len(mature) if all_eligible else c.feed.max_items
    chosen = heapq.nsmallest(limit, mature, key=lambda x: (at - x.created_at, x.id))
    links = []
    for item in chosen:
        uid = previous[item.id].public_id if item.id in previous else str(make_id())
        description = item.description if item.description != item.title else None
        saved_at = item.created_at.astimezone(UTC).replace(microsecond=0)
        links.append(PublicLink(uid, item.url, item.title, description, saved_at))
    semantic = render.semantic(c.feed, links)
    built = at
    changed = True
    if meta:
        if semantic == meta["confirmed"]:
            built = state.utc(meta["built"])
            changed = meta["pending"] is not None or bool(meta["reconcile"])
        elif semantic == meta["pending"]:
            built = state.utc(meta["pending_built"])
    return Plan(counts, chosen, links, built, semantic, changed)


def preview(c: Config, *, all_eligible: bool = False, clock: Clock = now) -> Plan:
    selection = karakeep.scan(c)
    with state.database(c) as db:
        return plan(c, db, selection, clock(), all_eligible=all_eligible)


def write_files(directory: Path, bundle: dict[str, bytes]) -> None:
    if any(directory.iterdir()) or set(bundle) != set(FILES):
        raise StateError("expected empty private output directory")
    for name in FILES:
        temp = directory / ("." + name)
        with os.fdopen(
            os.open(temp, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "wb"
        ) as stream:
            stream.write(bundle[name])
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temp, directory / name)
    state.sync_dir(directory)


@contextmanager
def stage(
    bundle: dict[str, bytes], parent: Path | None = None
) -> Iterator[tuple[Path, dict[str, str]]]:
    with TemporaryDirectory(dir=parent, prefix="generation-") as tmp:
        path = Path(tmp)
        write_files(path, bundle)
        yield path, {name: state.digest(data) for name, data in bundle.items()}


def enabled(c: Config) -> None:
    if not c.publication.enabled:
        raise ConfigError("publication disabled; review history before enabling")


def _recheck(c: Config, path: Path | None) -> None:
    if path is not None and config.load(path) != c:
        raise ConfigError("configuration changed, restart required")


def _cycle(
    c: Config, db: sqlite3.Connection, clock: Clock, config_path: Path | None
) -> dict[str, int]:
    selection = karakeep.scan(c)
    checked = clock()
    with db:
        db.execute("UPDATE publication SET last_check=?", (state.stamp(checked),))
    proposal = plan(c, db, selection, checked)
    with db:
        db.execute("UPDATE publication SET counts=?", (json.dumps(proposal.counts),))
    bundle = render.render(c.feed, proposal.links, proposal.built)
    if not proposal.changed:
        with db:
            db.execute(
                "UPDATE publication SET last_success=?,error=NULL",
                (state.stamp(clock()),),
            )
        return {**proposal.counts, "transferred": 0}
    rows = [
        (x.id, link.public_id, state.stamp(checked), state.iso(x.created_at))
        for x, link in zip(proposal.chosen, proposal.links, strict=True)
    ]
    with stage(bundle, c.publication.state_directory) as (path, checksums):
        _recheck(c, config_path)
        state.reserve(db, rows, proposal.semantic, proposal.built, checksums)
        transport.send(c.transport, path, checksums)
        state.confirm(db, [x.id for x in proposal.chosen], clock())
    return {**proposal.counts, "transferred": 1}


def publish(
    c: Config, clock: Clock = now, *, config_path: Path | None = None
) -> dict[str, int]:
    enabled(c)
    _recheck(c, config_path)
    with (
        state.lock(c.publication.state_directory),
        state.database(c, create=clock()) as db,
    ):
        if db is None:
            raise StateError("state unavailable")
        with db:
            db.execute("UPDATE publication SET last_attempt=?", (state.stamp(clock()),))
        try:
            return _cycle(c, db, clock, config_path)
        except Exception as exc:
            with db:
                db.execute(
                    "UPDATE publication SET error=?",
                    (exc.code if isinstance(exc, Failure) else 4,),
                )
            raise


def run(
    c: Config,
    *,
    config_path: Path | None = None,
    sleep: Callable[[float], None] = time.sleep,
    jitter: Callable[[], float] = random.random,
) -> None:
    enabled(c)
    with state.lock(c.publication.state_directory, scheduler=True):
        failures = 0
        interval = c.publication.interval_seconds
        while True:
            start = time.monotonic()
            delay = float(interval)
            try:
                result = publish(c, config_path=config_path)
                failures = 0
            except Exception as exc:  # noqa: BLE001 - isolate cycles and redact errors
                failures = min(10, failures + 1)
                delay = min(interval, 30 * 2 ** (failures - 1) * (1 + jitter()))
                result = {"failure_code": exc.code if isinstance(exc, Failure) else 4}
            print(
                json.dumps(
                    {
                        **result,
                        "duration_ms": int((time.monotonic() - start) * 1000),
                        "sleep_seconds": int(delay),
                    }
                ),
                flush=True,
            )
            sleep(delay)
