# SPDX-License-Identifier: GPL-3.0-only
import socket

import pytest

from karakeep_publisher.models import Privacy
from karakeep_publisher.policy import canonical, display, veto_only

pytestmark = pytest.mark.unit

BASE = "https://example.com"


@pytest.mark.parametrize(
    "url",
    [
        "javascript:alert(1)",
        "data:text/html,evil",
        "file:///etc/passwd",
        "ftp://example.com",
        "//example.com",
        "http:/example.com",
        "http://a:b@example.com",
        "https://example.com@evil.com",
        "https://%65xample.com",
        "https://example.com\\evil",
        "https://example.com:",
        "https://example.com:80",
        "https://example.com:0443",
        "http://example.com:99999",
        "https://1",
        "https://0177.0.0.1",
        "https://0x7f000001",
        "https://127.1",
        "http://[::ffff:127.0.0.1]",
        "http://[fe80::1%25en0]",
        "https://[evil",
        "http://100.64.0.2",
        "https://x.local",
        "https://x.ts.net",
        "https://x.test",
        "https://x.internal",
        "https://a.home.arpa",
        "https://x.localhost",
        "https://bad-.com",
        "https://example.com.",
        "https://exаmple.com",
        "https://xn--bcher-kva.de",
        "https://example.unknownsuffix",
        "https://co.uk",
        "https://" + "a" * 254 + ".org",
        "https://example.com" + "\n",
        *(
            BASE + "/" + part
            for part in (
                "a b",
                "%FF",
                "%",
                "%zx",
                "a%00",
                "a\x00b",
                "\r",
                "\n",
                "a%0d%0a",
                "a%25",
                "%252f",
                "a%2Fb",
                "a%23b",
                "%2e%2e",
                "./a",
                "a//b",
                "%5c",
                "a@example.org",
                "person%40example.org",
                "private/z",
                "invite",
                "share",
                "reset",
                "account",
                "oauth",
                "auth",
                "signin/session",
                "signature",
                "%54oKeN",
                "key",
                "email",
                "code",
                "password",
                "abc.abc.abc",
                "x" * 48,
                "x" * 2048,
                "#%74oken",
                "#/article",
                "#foo?x=42",
                "?unknown=a",
                "?utm_x=token",
                "?gclid=zzz&fbclid=zzz&gclid=xx",
                "?utm_x=foo%2Bbar",
                "?utm_medium=x@y.org",
                "?v=x&v=y",
                "?email=x",
            )
        ),
    ],
)
def test_veto(url):
    assert (
        canonical(url, Privacy(allowed_query_keys={"example.com": ("v", "email")}))
        is None
    )


def test_canonical(monkeypatch):
    monkeypatch.setattr(socket, "getaddrinfo", lambda *args: pytest.fail("lookup"))
    p = Privacy(
        allowed_hosts=("example.com",),
        allowed_query_keys={"example.com": ("v", "lang")},
    )
    assert canonical(
        "HTTPS://EXAMPLE.COM:443/%73tory?v=id1&lang=en&fbclid=123&utm_source=test#top",
        p,
    ) == (BASE + "/story?lang=en&v=id1", "example.com")
    assert canonical("http://example.com:80", p) == (
        "http://example.com/",
        "example.com",
    )
    assert not canonical("http://www.example.com", p)
    assert not canonical("http://www.example.com", Privacy(deny_hosts=("example.com",)))
    assert not canonical(BASE + "/%63ustom", Privacy(deny_paths=("/CUSTOM",)))
    assert not canonical(
        "https://example.org/?v=x", Privacy(allowed_query_keys=p.allowed_query_keys)
    )
    assert canonical(BASE + "/story#introduction", Privacy()) == (
        BASE + "/story",
        "example.com",
    )


@pytest.mark.parametrize(
    "suffix",
    [
        "utm_source=shared",
        "utm_campaign=2025%20archives",
        "fbclid=" + "x" * 48,
        "gclid=" + "z" * 48,
        "gclid=private#/x",
        "utm_source=" + "z" * 2049,
    ],
)
def test_unsafe_tracking_only_veto(suffix):
    p = Privacy(allowed_query_keys={"example.com": ("v",)})
    raw = BASE + "/watch?v=abc&" + suffix
    assert canonical(raw, p) is None
    assert veto_only(raw, p) == BASE + "/watch?v=abc"


def test_text():
    assert display(None, 10) == ""
    assert display("hi\tthere\n 🌍 ", 10) == "hi there 🌍"
    assert display("a" * 300, 256) == "a" * 256
    for c in "\u202e\u2066\u0000\ud800\uffff":
        assert display("A" + c + "B", 10) is None


def test_many_tracking_separators_are_veto_only():
    raw = BASE + "/story?" + ("utm_x=x&" * 3000)
    assert not canonical(raw, Privacy())
    assert veto_only(raw, Privacy()) == BASE + "/story"


def test_tracking_flood_preserves_functional_veto():
    p = Privacy(allowed_query_keys={"example.com": ("v",)})
    raw = BASE + "/watch?" + ("utm_x=x&" * 3000) + "v=abc"
    assert veto_only(raw, p) == BASE + "/watch?v=abc"
    assert veto_only(BASE + "/watch?unknown=" + "a" * 2500, p) == BASE + "/watch"


@pytest.mark.parametrize("path", ["signin", "sign-in", "sign_in", "pAssPhrase"])
def test_account_path_variants(path):
    assert canonical(BASE + "/" + path, Privacy()) is None


@pytest.mark.parametrize(
    ("url", "reason"),
    [
        ("not a url", "url_format"),
        ("https://localhost/", "host"),
        ("https://user@example.org/", "authority"),
        ("https://example.org/#/private", "fragment"),
        ("https://example.org/account", "path"),
        ("https://example.org/?token=abc", "query"),
        ("https://example.org/?id=123", "unknown_query"),
    ],
)
def test_sanitized_rejection_reason(url, reason):
    reasons = []
    assert canonical(url, Privacy(), reasons=reasons) is None
    assert reasons == [reason]
