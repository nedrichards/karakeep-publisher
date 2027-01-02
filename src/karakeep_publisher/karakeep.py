# SPDX-License-Identifier: GPL-3.0-only
"""Read only the account and both exclusion controls, twice, without redirects."""

import hashlib
import json
import logging
import os
import random
import re
import signal
import time
from collections.abc import Iterator
from dataclasses import dataclass
from datetime import UTC, datetime
from email.utils import parsedate_to_datetime
from types import FrameType
from typing import Any, Never

import httpx

from .config import read_token
from .models import UNSAFE_REASONS, ApiError, Candidate, Config, Karakeep, Selection
from .policy import canonical, display, veto_only

type Object = dict[str, Any]
_MISSING = sentinel("_MISSING")

_ASSET_TYPES = frozenset(
    {
        "linkHtmlContent",
        "screenshot",
        "pdf",
        "assetScreenshot",
        "bannerImage",
        "fullPageArchive",
        "video",
        "bookmarkAsset",
        "precrawledArchive",
        "userUploaded",
        "avatar",
        "unknown",
    }
)


def _fail(*_: object) -> Never:
    raise ApiError("invalid API response")


def _unique(pairs: list[tuple[str, object]]) -> Object:
    result = dict(pairs)
    if len(result) != len(pairs):
        _fail()
    return result


def _object(value: object) -> Object:
    if not isinstance(value, dict):
        _fail()
    return value


def _array(value: object) -> list[Object]:
    if not isinstance(value, list):
        _fail()
    return [_object(it) for it in value]


def _id(value: object) -> str:
    if not isinstance(value, str) or not re.fullmatch("[A-Za-z0-9_-]{1,128}", value):
        _fail()
    return value


def _name(value: object) -> str:
    if not isinstance(value, str) or not value.strip() or len(value) > 512:
        _fail()
    return value


def _date(value: object) -> datetime:
    if not isinstance(value, str) or not re.fullmatch(
        r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-5][0-9]:[0-5][0-9](?:\.[0-9]{1,6})?(?:Z|[+-][0-9]{2}:[0-5][0-9])",
        value,
    ):
        _fail()
    return datetime.fromisoformat(value).astimezone(UTC)


def _digest(value: object) -> bytes:
    return hashlib.sha256(json.dumps(value, sort_keys=True).encode()).digest()


def _retry(value: str) -> float:
    if re.fullmatch(r"[0-9]+", value):
        return min(15, float(value))
    try:
        return max(0, min(15, parsedate_to_datetime(value).timestamp() - time.time()))
    except ValueError, TypeError, OverflowError, OSError:
        return 0


@dataclass
class _Reader:
    k: Karakeep
    token: str
    transport: httpx.BaseTransport
    deadline: float
    received: int = 0

    def remaining(self) -> float:
        left = self.deadline - time.monotonic()
        if left <= 0:
            raise ApiError("scan deadline exceeded")
        return left

    def get(self, path: str, params: dict[str, str] | None = None) -> Object:
        for attempt in range(3):
            retry_after = 0.0
            request = httpx.Request(
                "GET",
                self.k.base_url + "/api/v1/" + path,
                params=params,
                headers={
                    "Authorization": "Bearer " + self.token,
                    "Accept": "application/json",
                    "Accept-Encoding": "identity",
                },
                extensions={
                    "timeout": httpx.Timeout(min(10, self.remaining())).as_dict()
                },
            )
            try:
                response = self.transport.handle_request(request)
                try:
                    code = response.status_code
                    if code == 200:
                        return self.read(response)
                    if code in (401, 403):
                        raise ApiError(
                            "authentication failed, check API key and access"
                        )
                    if code != 429 and not 500 <= code <= 599:
                        raise ApiError(
                            "unexpected HTTP status, verify endpoint and controls"
                        )
                    retry_after = _retry(response.headers.get("retry-after", ""))
                finally:
                    response.close()
            except (
                httpx.TimeoutException,
                httpx.NetworkError,
                httpx.RemoteProtocolError,
            ):
                pass
            wait = max(retry_after, 2**attempt + random.random())
            if attempt == 2 or wait >= self.remaining():
                break
            time.sleep(wait)
        raise ApiError("API unavailable after bounded attempts")

    def read(self, response: httpx.Response) -> Object:
        if (
            response.headers.get("content-encoding", "identity").lower() != "identity"
            or response.headers.get("content-type", "").split(";")[0].strip().lower()
            != "application/json"
        ):
            _fail()
        data = bytearray()
        for chunk in response.iter_raw():
            self.remaining()
            self.received += len(chunk)
            if (
                len(data) + len(chunk) > self.k.max_page_bytes
                or self.received > self.k.max_bytes
            ):
                raise ApiError("API byte limit exceeded")
            data.extend(chunk)
        return _object(
            json.loads(
                data.decode("utf8"), object_pairs_hook=_unique, parse_constant=_fail
            )
        )

    def controls(self) -> bytes:
        lists = self.get("lists")
        items = _array(lists["lists"])
        if lists.get("nextCursor") is not None or len(
            {_id(i["id"]) for i in items}
        ) != len(items):
            _fail()
        for entry in items:
            if (
                not isinstance(entry["name"], str)
                or not isinstance(entry["icon"], str)
                or type(entry["public"]) is not bool
                or type(entry["hasCollaborators"]) is not bool
                or entry["userRole"] not in ("owner", "editor", "viewer", "public")
                or entry.get("type", _MISSING) not in (_MISSING, "manual", "smart")
            ):
                _fail()
            if entry["parentId"] is not None:
                _id(entry["parentId"])
        selected = [i for i in items if i["id"] == self.k.exclusion_list_id]
        if len(selected) != 1:
            raise ApiError("missing exclusion list")
        item = selected[0]
        _name(item["name"])
        if (
            item["type"] != "manual"
            or item["public"] is not False
            or item["hasCollaborators"] is not False
            or item["userRole"] != "owner"
            or item.get("query") is not None
            or item["parentId"] is not None
            or any(i["parentId"] == item["id"] for i in items)
        ):
            raise ApiError("require standalone owned private manual list")
        tag = self.get("tags/" + _id(self.k.exclusion_tag_id))
        by_type = _object(tag["numBookmarksByAttachedType"])
        if (
            tag["id"] != self.k.exclusion_tag_id
            or tag["name"] != self.k.exclusion_tag_name
            or any(
                type(v) is not int or v < 0
                for v in (
                    tag["numBookmarks"],
                    by_type.get("ai", 0),
                    by_type.get("human", 0),
                )
            )
        ):
            raise ApiError("invalid exclusion tag")
        return _digest((item, tag))

    def pages(self, path: str) -> Iterator[Object]:
        params = {
            "includeContent": "false",
            "sortOrder": "desc",
            "limit": str(self.k.page_size),
        }
        cursors = set()
        count = 0
        for _ in range(self.k.max_pages):
            result = self.get(path, params)
            rows = _array(result["bookmarks"])
            count += len(rows)
            if count > self.k.max_items or len(rows) > self.k.page_size:
                raise ApiError("API item limit exceeded")
            yield from rows
            cursor = result["nextCursor"]
            if cursor is None:
                return
            if (
                not rows
                or not isinstance(cursor, str)
                or not re.fullmatch(r"[!-~]{1,2048}", cursor)
                or cursor in cursors
            ):
                _fail()
            cursors.add(cursor)
            params["cursor"] = cursor
            del result, rows
        raise ApiError("API page limit exceeded")


@dataclass(slots=True)
class _Record:
    digest: bytes
    category: str
    url: str | None = None
    link: Candidate | None = None
    reason: str | None = None


class _Pass:
    def __init__(self, c: Config):
        self.c = c
        self.owner: str | None = None
        self.names = {c.karakeep.exclusion_tag_id: c.karakeep.exclusion_tag_name}
        self.ids = {v: k for k, v in self.names.items()}

    def parse(self, row: Object) -> _Record:
        identifier = _id(row["id"])
        owner = _id(row["userId"])
        if self.owner is not None and self.owner != owner:
            raise ApiError("inconsistent bookmark ownership")
        self.owner = owner
        created = _date(row["createdAt"])
        if row["modifiedAt"] is not None:
            _date(row["modifiedAt"])
        if any(type(row[k]) is not bool for k in ("archived", "favourited")) or any(
            row[k] not in ("success", "failure", "pending", None)
            for k in ("taggingStatus", "summarizationStatus", "embeddingStatus")
        ):
            _fail()
        for asset in _array(row["assets"]):
            _id(asset["id"])
            if _name(asset["assetType"]) not in _ASSET_TYPES:
                _fail()
        tags = {}
        for tag in _array(row["tags"]):
            key = _id(tag["id"])
            name = _name(tag["name"])
            source = tag["attachedBy"]
            if (
                key in tags
                or source not in ("ai", "human")
                or self.names.setdefault(key, name) != name
                or self.ids.setdefault(name, key) != key
            ):
                _fail()
            tags[key] = (name, source)
        content = _object(row["content"])
        kind = content["type"]
        private = self.c.karakeep.exclusion_tag_id in tags
        inputs = (owner, row["createdAt"], tags, kind)
        if kind == "text":
            if not isinstance(content["text"], str):
                _fail()
        elif kind == "asset":
            _id(content["assetId"])
            if content["assetType"] not in ("image", "pdf"):
                _fail()
        elif kind == "link":
            raw = content["url"]
            if not isinstance(raw, str) or any(
                content.get(k) is not None and not isinstance(content[k], str)
                for k in ("title", "description")
            ):
                _fail()
            digest = _digest(
                (inputs, raw, content.get("title"), content.get("description"))
            )
            reasons: list[str] = []
            clean = canonical(raw, self.c.privacy, reasons=reasons)
            if not clean:
                return _Record(
                    digest,
                    "private" if private else "unsafe",
                    veto_only(raw, self.c.privacy),
                    reason=reasons[0] if not private else None,
                )
            url, host = clean
            if private:
                return _Record(digest, "private", url)
            title = display(content.get("title"), 256)
            desc = (
                display(content.get("description"), 512)
                if self.c.feed.include_scraped_description
                else ""
            )
            if title is None or desc is None:
                return _Record(digest, "unsafe", url, reason="display")
            return _Record(
                digest,
                "eligible",
                url,
                Candidate(identifier, created, url, title or host, desc or None),
            )
        else:
            _fail()
        return _Record(_digest(inputs), "private" if private else "non_link")


def _collect(reader: _Reader, c: Config) -> tuple[bytes, dict[str, _Record]]:
    parser = _Pass(c)
    reader.received = 0
    metadata = reader.controls()
    records = {}
    for row in reader.pages("bookmarks"):
        key = _id(row["id"])
        if key in records:
            _fail()
        records[key] = parser.parse(row)
    members = set()
    for row in reader.pages(f"lists/{reader.k.exclusion_list_id}/bookmarks"):
        key = _id(row["id"])
        if (
            key in members
            or key not in records
            or parser.parse(row).digest != records[key].digest
        ):
            _fail()
        members.add(key)
        records[key].category = "private"
    if metadata != reader.controls():
        raise ApiError("unstable exclusion controls")
    snapshot = hashlib.sha256(metadata)
    for key in sorted(records):
        snapshot.update(_digest((key, key in members)))
        snapshot.update(records[key].digest)
    reader.remaining()
    return snapshot.digest(), records


def _select(records: dict[str, _Record]) -> Selection:
    blocked = {r.url for r in records.values() if r.category == "private"}
    counts = {
        "total": len(records),
        "private": 0,
        "non_link": 0,
        "unsafe": 0,
        "duplicate": 0,
        "eligible": 0,
    }
    links: dict[str, Candidate] = {}
    counts.update({f"unsafe_{reason}": 0 for reason in sorted(UNSAFE_REASONS)})
    for r in records.values():
        link = r.link
        if r.category == "private" or not link:
            counts[r.category] += 1
            if r.category == "unsafe":
                if r.reason not in UNSAFE_REASONS:
                    _fail()
                counts[f"unsafe_{r.reason}"] += 1
        elif link.url in blocked:
            counts["private"] += 1
        else:
            other = links.get(link.url)
            if other is not None:
                counts["duplicate"] += 1
                if other.created_at > link.created_at or (
                    other.created_at == link.created_at and other.id < link.id
                ):
                    continue
            links[link.url] = link
    counts["eligible"] = len(links)
    return Selection(list(links.values()), counts)


def _expire(signum: int, frame: FrameType | None) -> Never:
    raise ApiError("scan deadline exceeded")


def scan(config: Config) -> Selection:
    """Main-thread, Linux batch process. Also interrupt stuck DNS/slow reads."""
    k = config.karakeep
    deadline = time.monotonic() + k.deadline_seconds
    previous = signal.signal(signal.SIGALRM, _expire)
    signal.setitimer(signal.ITIMER_REAL, k.deadline_seconds)
    level = logging.root.manager.disable
    try:
        logging.disable(logging.CRITICAL)
        if os.environ.get("SSLKEYLOGFILE"):
            raise ApiError("disable TLS key logging")
        token = read_token(k.api_key_file)
        with httpx.HTTPTransport(verify=True, trust_env=False) as transport:
            reader = _Reader(k, token, transport, deadline)
            fingerprint = _collect(reader, config)[0]
            current, records = _collect(reader, config)
            if current != fingerprint:
                raise ApiError("unstable account or exclusions")
            selection = _select(records)
            reader.remaining()
            return selection
    except ApiError:
        raise
    except (
        ValueError,
        KeyError,
        TypeError,
        OverflowError,
        RecursionError,
        OSError,
        httpx.HTTPError,
    ) as exc:
        raise ApiError("invalid API response or connection failure") from exc
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)
        signal.signal(signal.SIGALRM, previous)
        logging.disable(level)
