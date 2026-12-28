# SPDX-License-Identifier: GPL-3.0-only
"""Measure one 50k-link synthetic publication from an installed wheel on Linux."""

import json
import resource
import time
from datetime import UTC, datetime
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import httpx

from karakeep_publisher.models import Config, Feed, Karakeep, Local, Publication
from karakeep_publisher.orchestration import publish


def main():
    replies = json.loads(
        Path(__file__).with_name("fixtures").joinpath("account.json").read_bytes()
    )
    url = "/api/v1/bookmarks"
    source = replies[url]["bookmarks"][0]
    pages = 0

    def respond(self, request):
        nonlocal pages
        assert request.url.host == "fixture.invalid"
        payload = replies[request.url.path]
        if request.url.path == url:
            pages += 1
            start = int(request.url.params.get("cursor", "0"))
            payload = {
                "bookmarks": [
                    source
                    | {
                        "id": f"id{i:05}",
                        "content": source["content"]
                        | {"url": f"https://example.com/story/{i}"},
                    }
                    for i in range(start, start + 100)
                ],
                "nextCursor": str(start + 100) if start + 100 < 50000 else None,
            }
        return httpx.Response(
            200,
            headers={"Content-Type": "application/json"},
            stream=httpx.ByteStream(json.dumps(payload).encode()),
        )

    with (
        TemporaryDirectory() as tmp,
        patch.object(httpx.HTTPTransport, "handle_request", respond),
    ):
        root = Path(tmp)
        token = root / "token"
        token.touch(mode=0o600)
        token.write_text("SYNTHETIC")
        for d in ("state", "out"):
            (root / d).mkdir(mode=0o700)
        config = Config(
            Karakeep("https://fixture.invalid", token, "hidden", "secret"),
            Feed("Fixture", "Synthetic history", "https://bookmarks.example.org/"),
            Publication(root / "state", True),
            Local(root / "out"),
        )
        before = time.monotonic()
        result = publish(config, lambda: datetime(2026, 1, 1, tzinfo=UTC))
        assert pages == 1000
        assert result["total"] == result["eligible"] == 50000
        assert len(json.loads((root / "out/feed.json").read_bytes())["items"]) == 50
        print(
            json.dumps(
                {
                    "seconds": round(time.monotonic() - before, 2),
                    "max_rss_kib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                    **result,
                }
            )
        )


if __name__ == "__main__":
    main()
