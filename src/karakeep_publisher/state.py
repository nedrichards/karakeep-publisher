# SPDX-License-Identifier: GPL-3.0-only
"""One writer, short SQLite transactions. Never hold a transaction over I/O."""

import fcntl
import hashlib
import json
import os
import re
import sqlite3
from collections.abc import Iterator
from contextlib import closing, contextmanager
from dataclasses import dataclass
from datetime import UTC, datetime
from functools import cache
from pathlib import Path
from uuid import UUID

from .config import trusted
from .models import FILES, UNSAFE_REASONS, Busy, Config, Local, StateError

VERSION = 2
BASE = """CREATE TABLE publication (
singleton INTEGER PRIMARY KEY CHECK(singleton=1),
binding TEXT NOT NULL, started INTEGER NOT NULL,
last_attempt INTEGER, last_check INTEGER, last_publish INTEGER, last_success INTEGER,
error INTEGER CHECK(error BETWEEN 2 AND 6),
confirmed TEXT, built INTEGER,
pending TEXT, pending_built INTEGER, checksums TEXT,
counts TEXT NOT NULL DEFAULT '{}'
) STRICT"""
ITEMS = """CREATE TABLE identity (
bookmark TEXT PRIMARY KEY, uuid TEXT UNIQUE NOT NULL,
published INTEGER NOT NULL, saved TEXT NOT NULL,
active INTEGER NOT NULL CHECK(active IN (0,1))
) STRICT"""
MIGRATE = "ALTER TABLE publication ADD COLUMN reconcile INTEGER NOT NULL DEFAULT 1 CHECK(reconcile IN (0,1))"


def stamp(dt: datetime) -> int:
    return int(dt.timestamp())


def utc(value: int) -> datetime:
    return datetime.fromtimestamp(value, UTC)


def iso(dt: datetime) -> str:
    return dt.astimezone(UTC).isoformat().replace("+00:00", "Z")


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def binding(config: Config) -> str:
    k = config.karakeep
    t = config.transport
    destination = (
        [str(t.directory)] if isinstance(t, Local) else [t.host, t.user, t.port]
    )
    return digest(
        json.dumps(
            [
                k.base_url,
                k.exclusion_list_id,
                k.exclusion_tag_id,
                k.exclusion_tag_name,
                config.feed.base_url,
                destination,
            ]
        ).encode()
    )


def sync_dir(path: Path) -> None:
    fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


@contextmanager
def lock(directory: Path, *, scheduler: bool = False) -> Iterator[None]:
    path = directory / ("scheduler.lock" if scheduler else "publisher.lock")
    fd = os.open(path, os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW | os.O_NONBLOCK, 0o600)
    try:
        trusted(path, private=True)
        try:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise Busy("publisher busy") from None
        yield
    finally:
        os.close(fd)


def _integrity(db: sqlite3.Connection) -> None:
    if [r[0] for r in db.execute("PRAGMA integrity_check")] != ["ok"]:
        raise StateError("state integrity failure")


def backup(db: sqlite3.Connection, path: Path, *, restore: bool = True) -> None:
    """A restore must refresh the remote even if projection equals old hash."""
    os.close(os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600))
    try:
        with closing(sqlite3.connect(path)) as dest:
            db.backup(dest)
            if restore:
                with dest:
                    dest.execute("UPDATE publication SET reconcile=1")
            _integrity(dest)
        sync_dir(path.parent)
    except BaseException:
        path.unlink(missing_ok=True)
        raise


def _schema(db: sqlite3.Connection) -> tuple[tuple[str, ...], ...]:
    return tuple(
        tuple(row)
        for row in db.execute(
            "SELECT type,name,sql FROM sqlite_schema ORDER BY type,name"
        )
    )


@cache
def _expected(version: int) -> tuple[tuple[str, ...], ...]:
    # Derive SQLite's ALTER TABLE representation from our own DDL. Check
    # constraints, uniqueness, triggers and all columns before any transfer.
    with closing(sqlite3.connect(":memory:")) as db:
        db.execute(BASE)
        db.execute(ITEMS)
        if version == VERSION:
            db.execute(MIGRATE)
        return _schema(db)


def _migrate(db: sqlite3.Connection) -> None:
    with db:
        db.execute("BEGIN IMMEDIATE")
        db.execute(MIGRATE)
        db.execute("PRAGMA user_version=2")
        _integrity(db)


def metadata(db: sqlite3.Connection) -> sqlite3.Row:
    rows = db.execute("SELECT * FROM publication").fetchall()
    if len(rows) != 1:
        raise StateError("invalid state")
    row: sqlite3.Row = rows[0]
    return row


@contextmanager
def database(
    c: Config, *, create: datetime | None = None
) -> Iterator[sqlite3.Connection | None]:
    directory = c.publication.state_directory
    path = directory / "state.sqlite3"
    new = not os.path.lexists(path)
    if new:
        if any(directory.glob("state.sqlite3-*")):
            raise StateError("orphan database journal")
        if create is None:
            yield None
            return
        os.close(os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600))
    trusted(path, private=True)
    for extra in directory.glob("state.sqlite3-*"):
        trusted(extra, private=True)
    mode = "ro" if create is None else "rw"
    with closing(
        sqlite3.connect(f"{path.as_uri()}?mode={mode}", uri=True, timeout=3)
    ) as db:
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA trusted_schema=OFF")
        db.execute("PRAGMA synchronous=EXTRA")
        if create is None:
            db.execute("BEGIN")
        if new and create is not None:
            with db:
                db.execute("BEGIN IMMEDIATE")
                db.execute(BASE)
                db.execute(ITEMS)
                db.execute(
                    "INSERT INTO publication(singleton,binding,started) VALUES(1,?,?)",
                    (binding(c), stamp(create)),
                )
                db.execute("PRAGMA user_version=1")
        _integrity(db)
        version = db.execute("PRAGMA user_version").fetchone()[0]
        if (
            version not in (1, VERSION)
            or _schema(db) != _expected(version)
            or metadata(db)["binding"] != binding(c)
        ):
            raise StateError("incompatible state or changed source or destination")
        if version == 1:
            if create is None:
                raise StateError("schema migration required")
            if not new:
                backup(db, directory / "before-v2.sqlite3", restore=False)
            _migrate(db)
        row = metadata(db)
        if (
            (row["confirmed"] is None) != (row["built"] is None)
            or (row["pending"] is None) != (row["checksums"] is None)
            or (row["pending"] is None) != (row["pending_built"] is None)
        ):
            raise StateError("inconsistent generation")
        for field in ("confirmed", "pending"):
            if row[field] is not None and not re.fullmatch("[a-f0-9]{64}", row[field]):
                raise StateError("invalid semantic hash")
        if row["checksums"] is not None:
            sums = json.loads(row["checksums"])
            if (
                type(sums) is not dict
                or set(sums) != set(FILES)
                or not all(
                    type(v) is str and re.fullmatch("[a-f0-9]{64}", v)
                    for v in sums.values()
                )
            ):
                raise StateError("invalid pending checksums")
        if (row["confirmed"] is None) != (row["last_publish"] is None):
            raise StateError("missing confirmed publication metadata")
        yield db


@dataclass(frozen=True, slots=True)
class Identity:
    public_id: str
    active: bool


def identities(db: sqlite3.Connection | None) -> dict[str, Identity]:
    if db is None:
        return {}
    result = {}
    for key, uid, when, active in db.execute(
        "SELECT bookmark,uuid,published,active FROM identity"
    ):
        parsed = UUID(uid)
        if str(parsed) != uid or parsed.version != 4:
            raise StateError("invalid identity")
        utc(when)  # Validate the stored timestamp even for inactive entries.
        result[key] = Identity(uid, bool(active))
    return result


def reserve(
    db: sqlite3.Connection,
    rows: list[tuple[str, str, int, str]],
    semantic: str,
    built: datetime,
    checksums: dict[str, str],
) -> None:
    with db:
        db.executemany(
            """INSERT INTO identity VALUES(?,?,?,?,0)
        ON CONFLICT(bookmark) DO UPDATE SET saved=excluded.saved""",
            rows,
        )
        db.execute(
            "UPDATE publication SET pending=?,pending_built=?,checksums=?",
            (semantic, stamp(built), json.dumps(checksums)),
        )


def confirm(db: sqlite3.Connection, keys: list[str], when: datetime) -> None:
    with db:
        db.execute("UPDATE identity SET active=0 WHERE active=1")
        db.executemany(
            "UPDATE identity SET active=1 WHERE bookmark=?", ((k,) for k in keys)
        )
        db.execute(
            """UPDATE publication SET confirmed=pending,built=pending_built,
         pending=NULL,pending_built=NULL,checksums=NULL,last_success=?,last_publish=?,error=NULL,reconcile=0""",
            (stamp(when), stamp(when)),
        )


def status(c: Config, now: datetime) -> dict[str, object]:
    fields = ("started", "last_attempt", "last_check", "last_publish", "last_success")
    with database(c) as db:
        row = metadata(db) if db is not None else None
        threshold = c.publication.stale_after_seconds
        since = None if row is None else row["last_success"] or row["started"]
        age = stamp(now) - since if since is not None else None
        counts = json.loads(row["counts"]) if row else {}
        allowed = {
            "total",
            "eligible",
            "unsafe",
            "non_link",
            "private",
            "duplicate",
            "held",
            "window",
        } | {f"unsafe_{reason}" for reason in UNSAFE_REASONS}
        if type(counts) is not dict or any(
            k not in allowed or type(v) is not int for k, v in counts.items()
        ):
            raise StateError("invalid counters")
        return {
            **{
                k: iso(utc(row[k])) if row and row[k] is not None else None
                for k in fields
            },
            "pending": bool(row and row["pending"] is not None),
            "reconcile": bool(row and row["reconcile"]),
            "counts": counts,
            "failure_code": row["error"] if row else None,
            "stale_after_seconds": threshold,
            "age_seconds": age,
            "healthy": age is not None and 0 <= age < threshold,
        }
