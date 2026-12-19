# SPDX-License-Identifier: GPL-3.0-only
"""Deterministic encoders. No private model or arbitrary metadata at this boundary."""

import json
import xml.etree.ElementTree as ET
from dataclasses import asdict
from datetime import datetime
from email.utils import format_datetime
from html import escape
from html.parser import HTMLParser

from .models import FILES, MAX_FILE, Feed, PublicLink, StateError
from .state import digest, iso

ATOM = "http://www.w3.org/2005/Atom"
VERSION = "https://jsonfeed.org/version/1.1"
ET.register_namespace("atom", ATOM)


def _item(link: PublicLink) -> dict[str, str]:
    return {
        "id": "urn:uuid:" + link.public_id,
        "url": link.url,
        "title": link.title,
        "content_text": link.description or link.title,
        "date_published": iso(link.published_at),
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
                1,
                asdict(feed),
                [_item(x) | {"description": x.description} for x in links],
            ],
            sort_keys=True,
        ).encode()
    )


def _rss(feed: Feed, links: list[PublicLink], built: datetime) -> bytes:
    root = ET.Element("rss", version="2.0")
    ch = ET.SubElement(root, "channel")
    ET.SubElement(ch, "title").text = escape(feed.title)
    ET.SubElement(ch, "description").text = escape(feed.description)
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
        ET.SubElement(item, "title").text = escape(link.title)
        ET.SubElement(item, "link").text = link.url
        ET.SubElement(item, "guid", isPermaLink="false").text = (
            "urn:uuid:" + link.public_id
        )
        ET.SubElement(item, "pubDate").text = format_datetime(
            link.published_at, usegmt=True
        )
        if link.description:
            ET.SubElement(item, "description").text = escape(link.description)
    encoded: bytes = ET.tostring(root, encoding="utf-8", xml_declaration=True)
    return encoded


def _html(feed: Feed, links: list[PublicLink]) -> bytes:
    title = escape(feed.title)
    base = escape(feed.base_url)
    body = []
    for x in links:
        desc = f"<p>{escape(x.description)}</p>" if x.description else ""
        body.append(
            f'<li id="b-{x.public_id}"><a href="{escape(x.url)}" rel="noopener noreferrer">{escape(x.title)}</a> '
            f'<time datetime="{iso(x.published_at)}">{x.published_at:%d %b %Y}</time>{desc}</li>'
        )
    content = "\n".join(body)
    return f"""<!doctype html>
<html lang="en-GB"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="referrer" content="no-referrer">
<title>{title}</title>
<link rel="alternate" type="application/rss+xml" href="{base}feed.xml" title="RSS">
<link rel="alternate" type="application/feed+json" href="{base}feed.json" title="JSON Feed">
<style>
:root {{color-scheme:light dark;font:112%/1.55 system-ui,sans-serif}}
body {{max-width:40rem;margin:3rem auto;padding:0 1rem;overflow-wrap:anywhere}}
nav a {{margin-right:1em}} li {{margin:1.4rem 0}} ol {{padding-left:1.5em}}
time {{display:block;font-size:.85em}} li p {{margin:.25rem 0}}
a {{text-underline-offset:.18em}} a:focus-visible {{outline:solid 2px}}
</style></head><body><main><h1>{title}</h1><p>{escape(feed.description)}</p>
<nav aria-label="Subscribe"><a href="{base}feed.xml">RSS</a><a href="{base}feed.json">JSON Feed</a></nav>
<ol>{content}</ol></main></body></html>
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
        channel.findtext("title") == escape(feed.title)
        and channel.findtext("link") == feed.base_url
        and channel.findtext("description") == escape(feed.description)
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
            node.findtext("title") == escape(x.title)
            and node.findtext("link") == x.url
            and node.findtext("guid") == "urn:uuid:" + x.public_id
            and node.find("guid[@isPermaLink='false']") is not None
            and node.findtext("pubDate") == format_datetime(x.published_at, usegmt=True)
        )
        _check(
            node.findtext("description")
            == (escape(x.description) if x.description else None)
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
        == [iso(x.published_at) for x in links]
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
