# SPDX-License-Identifier: GPL-3.0-only
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

UNSAFE_REASONS = frozenset(
    {
        "url_format",
        "host",
        "authority",
        "fragment",
        "path",
        "query",
        "unknown_query",
        "display",
    }
)


FILES = ("feed.xml", "feed.json", "index.html")
MAX_FILE = 8 * 1024**2


class Failure(Exception):
    """Only constant, public-safe categories may cross this boundary."""

    code = 4


class ConfigError(Failure):
    code = 2


class ApiError(Failure):
    code = 3


class StateError(Failure):
    code = 4


class TransportError(Failure):
    code = 5


class Busy(Failure):
    code = 6


@dataclass(frozen=True)
class Karakeep:
    base_url: str
    api_key_file: Path
    exclusion_list_id: str
    exclusion_tag_id: str
    exclusion_tag_name: str = "private"
    allow_insecure_local_http: bool = False
    page_size: int = 100
    max_items: int = 50000
    max_pages: int = 600
    max_page_bytes: int = 2097152
    max_bytes: int = 134217728
    deadline_seconds: int = 300


@dataclass(frozen=True)
class Privacy:
    allowed_hosts: tuple[str, ...] = ()
    deny_hosts: tuple[str, ...] = ()
    deny_paths: tuple[str, ...] = ()
    allowed_query_keys: frozendict[str, tuple[str, ...]] = field(
        default_factory=frozendict
    )


@dataclass(frozen=True)
class Feed:
    title: str
    description: str
    base_url: str
    max_items: int = 50
    include_scraped_description: bool = False


@dataclass(frozen=True)
class Publication:
    state_directory: Path
    enabled: bool = False
    new_bookmark_delay_seconds: int = 3600
    interval_seconds: int = 900
    stale_after_seconds: int = 3600


@dataclass(frozen=True)
class Local:
    directory: Path


@dataclass(frozen=True)
class Rsync:
    host: str
    user: str
    ssh_key_file: Path
    known_hosts_file: Path
    port: int = 22


@dataclass(frozen=True)
class Config:
    karakeep: Karakeep
    feed: Feed
    publication: Publication
    transport: Local | Rsync
    privacy: Privacy = field(default_factory=Privacy)


@dataclass(frozen=True, slots=True)
class Candidate:
    id: str
    created_at: datetime
    url: str
    title: str
    description: str | None = None


@dataclass(frozen=True)
class Selection:
    links: list[Candidate]
    counts: dict[str, int]


@dataclass(frozen=True)
class PublicLink:
    public_id: str
    url: str
    title: str
    description: str | None
    saved_at: datetime
