# SPDX-License-Identifier: GPL-3.0-only
"""Pure projection. No network, resolver or persistent PSL cache."""

import re
import unicodedata
from urllib.parse import unquote, urlsplit

import tldextract

from .models import Privacy

_SUFFIX = tldextract.TLDExtract(cache_dir=None, suffix_list_urls=())
_LABEL = re.compile(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?")
_LOCAL = (
    "local",
    "internal",
    "test",
    "invalid",
    "localhost",
    "onion",
    "home.arpa",
    "ts.net",
    "localdomain",
    "lan",
)
_SECRET = re.compile(
    r"auth|password|passwd|token|email|session|signature|credential|accesskey|apikey|"
    r"private|share|invite|invitation|reset|account|login|logout|sign[-_]?in|callback|secret|passphrase|"
    r"(?<![a-z0-9])(?:code|key|sig|pwd|sid|signed|mail|oauth|jwt|sso|admin|settings)(?![a-z0-9])|"
    r"[A-Za-z0-9_-]{32,}|[A-Za-z0-9]{24,}|[A-Za-z0-9_-]{3,}\.[A-Za-z0-9_-]{3,}\.[A-Za-z0-9_-]{3,}",
    re.IGNORECASE | re.ASCII,
)


def display(value: str | None, limit: int) -> str | None:
    if value is None:
        return ""
    if any(
        unicodedata.category(c).startswith("C") and c not in "\t\r\n" for c in value
    ):
        return None
    return " ".join(value.split())[:limit]


def _public(host: str, policy: Privacy) -> bool:
    if len(host) > 253 or (policy.allowed_hosts and host not in policy.allowed_hosts):
        return False
    if any(host == h or host.endswith("." + h) for h in (*_LOCAL, *policy.deny_hosts)):
        return False
    if any(
        not _LABEL.fullmatch(label) or label.startswith("xn--")
        for label in host.split(".")
    ):
        return False
    suffix = _SUFFIX(host)
    return bool(suffix.domain and suffix.suffix)


def _component(value: str, pattern: str) -> str | None:
    try:
        decoded = unquote(value, errors="strict")
    except UnicodeError:
        return None
    if not re.fullmatch(pattern, decoded) or _SECRET.search(decoded):
        return None
    return decoded


def canonical(
    raw: str, policy: Privacy, *, reasons: list[str] | None = None
) -> tuple[str, str] | None:
    """Return the publishable URL and fallback hostname, or veto this item."""

    def reject(reason: str) -> tuple[str, str] | None:
        if reasons is not None:
            reasons.append(reason)
        return None

    if len(raw) > 2048 or not re.fullmatch(r"[\x21-\x7e]+", raw) or "\\" in raw:
        return reject("url_format")
    try:
        u = urlsplit(raw)
    except ValueError:
        return reject("url_format")
    host = u.hostname or ""
    if u.scheme not in ("http", "https") or not _public(host, policy):
        return reject("host")
    port = "443" if u.scheme == "https" else "80"
    if u.netloc.lower() not in (host, f"{host}:{port}") or _SECRET.search(
        host.replace(".", "/")
    ):
        return reject("authority")
    if u.fragment and not _component(u.fragment, r"[A-Za-z][A-Za-z0-9_-]{0,30}"):
        return reject("fragment")
    segments = []
    for part in (u.path or "/").split("/"):
        segment = _component(part, r"[a-zA-Z0-9._~-]*")
        if segment is None or segment in (".", ".."):
            return reject("path")
        segments.append(segment)
    path = "/".join(segments)
    if "//" in path or any(p.lower() in path.lower() for p in policy.deny_paths):
        return reject("path")
    keep = {}
    seen = set()
    for pair in u.query.split("&") if u.query else ():
        key, _, value = pair.partition("=")
        k = _component(key, r"[A-Za-z0-9_-]{1,40}")
        v = _component(value, r"[A-Za-z0-9._~-]{1,64}")
        if not k or not v or k.lower() in seen:
            return reject("query")
        seen.add(k.lower())
        if re.fullmatch(r"utm_[a-z0-9_-]+|fbclid|gclid|msclkid", k.lower()):
            continue
        if k not in policy.allowed_query_keys.get(host, ()):
            return reject("unknown_query")
        keep[k] = v
    query = "?" + "&".join(f"{k}={v}" for k, v in sorted(keep.items())) if keep else ""
    return f"{u.scheme}://{host}{path}{query}", host


def veto_only(raw: str, policy: Privacy) -> str | None:
    """Unsafe variants still suppress matching clean URLs. Never return for display."""
    base, _, query = raw.partition("#")[0].partition("?")
    # Stream fields so a long string of separators cannot allocate a
    # second page of tiny objects. Preserve reviewed functional keys.
    kept = []
    size = len(base)
    for match in re.finditer(r"[^&]+", query):
        part = match[0]
        name = unquote(part.partition("=")[0]).lower()
        if not re.fullmatch(r"utm_[a-z0-9_-]+|fbclid|gclid|msclkid", name):
            size += 1 + len(part)
            if size > 2048:
                result = canonical(base, policy)
                return result[0] if result else None
            kept.append(part)
    result = canonical(base + "?" + "&".join(kept), policy) or canonical(base, policy)
    return result[0] if result else None
