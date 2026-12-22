# SPDX-License-Identifier: GPL-3.0-only
"""Deterministic encoders. No private model or arbitrary metadata at this boundary."""

import json
import xml.etree.ElementTree as ET
from dataclasses import asdict
from datetime import UTC, datetime
from email.utils import format_datetime
from html import escape
from html.parser import HTMLParser
from itertools import groupby

from .models import FILES, MAX_FILE, Feed, PublicLink, StateError
from .state import digest, iso

ATOM = "http://www.w3.org/2005/Atom"
VERSION = "https://jsonfeed.org/version/1.1"
FORMAT_VERSION = 4
ET.register_namespace("atom", ATOM)


def _item(link: PublicLink) -> dict[str, str]:
    return {
        "id": "urn:uuid:" + link.public_id,
        "url": link.url,
        "title": link.title,
        "content_text": link.description or "",
        "date_published": iso(link.saved_at),
    }


def json_feed(feed: Feed, links: list[PublicLink]) -> dict[str, object]:
    return {
        "version": VERSION,
        "title": feed.title,
        "description": feed.description,
        "home_page_url": feed.base_url,
        "feed_url": feed.base_url + "feed.json",
        "items": [_item(x) for x in links],
    }


def semantic(feed: Feed, links: list[PublicLink]) -> str:
    return digest(
        json.dumps(
            [
                FORMAT_VERSION,
                asdict(feed),
                [_item(x) | {"description": x.description} for x in links],
            ],
            sort_keys=True,
        ).encode()
    )


def _rss_text(value: str) -> str:
    # Guard against readers that render HTML. Quotes are literal in element
    # text, and plain-text readers only decode the outer XML layer.
    return escape(value, quote=False)


def _rss(feed: Feed, links: list[PublicLink], built: datetime) -> bytes:
    root = ET.Element("rss", version="2.0")
    ch = ET.SubElement(root, "channel")
    ET.SubElement(ch, "title").text = _rss_text(feed.title)
    ET.SubElement(ch, "description").text = _rss_text(feed.description)
    ET.SubElement(ch, "link").text = feed.base_url
    ET.SubElement(ch, "language").text = "en-gb"
    ET.SubElement(ch, "lastBuildDate").text = format_datetime(built, usegmt=True)
    ET.SubElement(
        ch,
        f"{{{ATOM}}}link",
        rel="self",
        href=feed.base_url + "feed.xml",
        type="application/rss+xml",
    )
    for link in links:
        item = ET.SubElement(ch, "item")
        ET.SubElement(item, "title").text = _rss_text(link.title)
        ET.SubElement(item, "link").text = link.url
        ET.SubElement(item, "guid", isPermaLink="false").text = (
            "urn:uuid:" + link.public_id
        )
        ET.SubElement(item, "pubDate").text = format_datetime(
            link.saved_at, usegmt=True
        )
        if link.description:
            ET.SubElement(item, "description").text = _rss_text(link.description)
    encoded: bytes = ET.tostring(root, encoding="utf-8", xml_declaration=True)
    return encoded


_STYLE = """
:root {
  color-scheme: light dark;
  --paper: #ffda29;
  --ink: #121310;
  --visited: #71462d;
  --hover: #00358b;
}
@media (prefers-color-scheme: dark) {
  :root {
    --paper: #141513;
    --ink: #ffdc39;
    --visited: #c3b186;
    --hover: white;
  }
}
body {
  margin: auto;
  max-width: 62rem;
  padding: 1.875rem 5%;
  background: var(--paper);
  color: var(--ink);
  font: 1.125rem/1.4 Arial, sans-serif;
  overflow-wrap: anywhere;
}
h1, h2, p, ol { margin: 0; padding: 0 }
h1 {
  font: 900 clamp(2rem, 9.2vw, 6.375rem)/1.12 Arial, sans-serif;
  letter-spacing: -.076em;
  margin-bottom: .625rem;
}
header {
  display: flex;
  flex-wrap: wrap;
  justify-content: space-between;
  gap: .5rem 1rem;
  margin-bottom: 1.375rem;
  padding: .75rem 1rem;
  color: var(--paper);
  background: var(--ink);
  font: bold 1.0625rem/1.25 Arial, sans-serif;
}
nav { display: flex; flex-wrap: wrap; gap: .5rem 1.25rem }
a { color: inherit; text-underline-offset: .19em }
a:focus-visible { outline: 3px solid; outline-offset: 2px }
nav a:hover { text-decoration-thickness: 3px }
section {
  display: grid;
  grid-template-columns: max(21%, 12rem) 1fr;
  border-top: 4px solid;
}
h2 { padding: .8125rem 0; font-size: 2rem; letter-spacing: -.05em; line-height: 1.2 }
small { display: block; font: normal 1.125rem Arial, sans-serif; letter-spacing: normal }
ol { list-style: none }
li + li { border-top: 1px solid }
li a {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  gap: 1rem;
  padding: .75rem 0;
  font: bold clamp(1.25rem, 2.55vw, 1.75rem)/1.16 Arial, sans-serif;
  letter-spacing: -.035em;
  text-decoration: none;
}
li a:visited { color: var(--visited) }
li a:hover, li a:focus-visible { color: var(--hover); text-decoration: underline }
li a::after {
  content: "";
  flex: none;
  width: .78em;
  height: .78em;
  background: currentColor;
  clip-path: polygon(0 39%,61% 39%,35% 13%,50% 0,100% 50%,50% 100%,35% 87%,61% 61%,0 61%);
  transform: rotate(-45deg);
}
li p { padding: 0 2rem 1rem 0 }
time { display: none }
@media (max-width: 46.25rem) {
  body { padding-top: 1rem }
  header { padding: .5rem .625rem; font-size: .9375rem; margin-bottom: 1rem }
  section { display: block }
  h2 { padding: .75rem 0 0; font-size: 1rem; letter-spacing: normal }
  small { display: inline; font-size: 1rem }
}
"""
_WEEKDAYS = (
    "Monday",
    "Tuesday",
    "Wednesday",
    "Thursday",
    "Friday",
    "Saturday",
    "Sunday",
)
_MONTHS = [
    "Jan",
    "Feb",
    "Mar",
    "Apr",
    "May",
    "Jun",
    "Jul",
    "Aug",
    "Sep",
    "Oct",
    "Nov",
    "Dec",
]


def _html(feed: Feed, links: list[PublicLink]) -> bytes:
    title = escape(feed.title)
    base = escape(feed.base_url)
    body = []
    for day, entries in groupby(links, key=lambda x: x.saved_at.astimezone(UTC).date()):
        date = f"{day.day:02} {_MONTHS[day.month - 1]} {day.year:04}"
        body.append(
            f"<section><h2>{_WEEKDAYS[day.weekday()]} <small>{date}</small></h2>"
            '<ol role="list">'
        )
        for x in entries:
            desc = f"<p>{escape(x.description)}</p>" if x.description else ""
            body.append(
                f'<li id="b-{x.public_id}"><a href="{escape(x.url)}" rel="noopener noreferrer">{escape(x.title)}</a>'
                f'<time datetime="{iso(x.saved_at)}">{date}</time>{desc}</li>'
            )
        body.append("</ol></section>")
    content = "\n".join(body) or "<p>No bookmarks yet.</p>"
    return f"""<!doctype html>
<html lang="en-GB"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="referrer" content="no-referrer">
<title>{title}</title>
<link rel="alternate" type="application/rss+xml" href="{base}feed.xml" title="RSS">
<link rel="alternate" type="application/feed+json" href="{base}feed.json" title="JSON Feed">
<style>{_STYLE}</style></head><body><main><h1>{title}</h1>
<header><p>{escape(feed.description)}</p>
<nav aria-label="Subscribe"><a href="{base}feed.xml">RSS</a><a href="{base}feed.json">JSON Feed</a></nav>
</header>
{content}</main></body></html>
""".encode()


def _check(valid: bool) -> None:
    if not valid:
        raise StateError("output validation failed")


class _Page(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.attrs: dict[str, list[dict[str, str | None]]] = {}

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        _check(
            tag
            in [
                "html",
                "head",
                "meta",
                "title",
                "link",
                "style",
                "body",
                "main",
                "h1",
                "header",
                "section",
                "h2",
                "small",
                "p",
                "nav",
                "a",
                "ol",
                "li",
                "time",
            ]
        )
        _check(
            all(
                k
                in [
                    "charset",
                    "lang",
                    "name",
                    "content",
                    "rel",
                    "type",
                    "href",
                    "title",
                    "aria-label",
                    "role",
                    "id",
                    "datetime",
                ]
                for k, v in attrs
            )
        )
        self.attrs.setdefault(tag, []).append(dict(attrs))


def validate(
    bundle: dict[str, bytes], feed: Feed, links: list[PublicLink], built: datetime
) -> None:
    _check(
        set(bundle) == set(FILES)
        and all(0 < len(x) <= MAX_FILE for x in bundle.values())
    )
    _check(
        bundle["feed.json"] == _json(feed, links)
        and json.loads(bundle["feed.json"].decode()) == json_feed(feed, links)
    )
    xml = bundle["feed.xml"]
    _check(b"<!" not in xml and xml == _rss(feed, links, built))
    root = ET.fromstring(xml)
    _check(root.tag == "rss" and root.get("version") == "2.0")
    channel = root.find("channel")
    if channel is None:
        raise StateError("missing channel")
    _check(
        channel.findtext("title") == _rss_text(feed.title)
        and channel.findtext("link") == feed.base_url
        and channel.findtext("description") == _rss_text(feed.description)
    )
    _check(channel.findtext("lastBuildDate") == format_datetime(built, usegmt=True))
    atom = channel.find(f"{{{ATOM}}}link")
    _check(
        atom is not None
        and atom.get("href") == feed.base_url + "feed.xml"
        and atom.get("rel") == "self"
    )
    items = channel.findall("item")
    _check(len(items) == len(links))
    for node, x in zip(items, links, strict=True):
        _check(
            node.findtext("title") == _rss_text(x.title)
            and node.findtext("link") == x.url
            and node.findtext("guid") == "urn:uuid:" + x.public_id
            and node.find("guid[@isPermaLink='false']") is not None
            and node.findtext("pubDate") == format_datetime(x.saved_at, usegmt=True)
        )
        _check(
            node.findtext("description")
            == (_rss_text(x.description) if x.description else None)
        )
    _check(bundle["index.html"] == _html(feed, links))
    page = _Page()
    page.feed(bundle["index.html"].decode())
    page.close()
    attrs = page.attrs
    feeds = [feed.base_url + x for x in FILES[:2]]
    _check([a["href"] for a in attrs.get("link", [])] == feeds)
    _check([a["href"] for a in attrs.get("a", [])] == feeds + [x.url for x in links])
    _check(
        [a["id"] for a in attrs.get("li", [])] == ["b-" + x.public_id for x in links]
    )
    _check(
        [a["datetime"] for a in attrs.get("time", [])]
        == [iso(x.saved_at) for x in links]
    )


def _json(feed: Feed, links: list[PublicLink]) -> bytes:
    return (
        json.dumps(json_feed(feed, links), ensure_ascii=False, indent=2) + "\n"
    ).encode()


def render(feed: Feed, links: list[PublicLink], built: datetime) -> dict[str, bytes]:
    bundle = {
        "feed.xml": _rss(feed, links, built),
        "feed.json": _json(feed, links),
        "index.html": _html(feed, links),
    }
    validate(bundle, feed, links, built)
    return bundle
