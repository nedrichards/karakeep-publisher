# SPDX-License-Identifier: GPL-3.0-only
"""Run only inside the network-disabled smoke container."""

import errno
import json
import os
import resource
import subprocess
import sys
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from importlib.metadata import metadata
from importlib.util import find_spec
from pathlib import Path
from urllib.parse import urlsplit

CONFIG = Path("/config/config.toml")
SECRET = Path("/secrets/api")
DATA = Path("/data/state.sqlite3")
OUTPUT = Path("/tmp/out")


def prepare():
    os.umask(0o077)
    SECRET.write_text("fake-api-key")
    CONFIG.write_text("""[karakeep]
base_url="http://127.0.0.1:8181"
allow_insecure_local_http=true
api_key_file="/secrets/api"
exclusion_list_id="hidden"
exclusion_tag_id="secret"

[feed]
base_url="https://bookmarks.example.org/"
title="Fixture"
description="Smoke test"

[publication]
enabled=true
state_directory="/data"

[transport]
type="local"
directory="/tmp/out"
""")


def smoke():
    status = Path("/proc/self/status").read_text().splitlines()
    patch_status = json.loads(
        Path("/usr/share/karakeep-publisher/debian-patch-status.json").read_text()
    )
    assert patch_status["codename"] == "trixie"
    assert patch_status["pending_changes"] == 0
    assert not patch_status["held_packages"]
    assert sys.version_info[:2] == (3, 15)
    assert metadata("karakeep-publisher")["License-Expression"] == "GPL-3.0-only"
    assert find_spec("pip") is None
    assert find_spec("uv_build") is None
    assert not list(Path(sys.base_prefix).glob("lib/python*/ensurepip/_bundled/*.whl"))
    assert os.getuid() == os.getgid() == 10001
    assert any(line.split() == ["NoNewPrivs:", "1"] for line in status)
    assert all(
        int(line.split()[1], 16) == 0
        for line in status
        if line.startswith(("CapEff:", "CapBnd:"))
    )
    assert os.statvfs("/").f_flag & os.ST_RDONLY
    assert not Path("/var/run/docker.sock").exists()
    assert SECRET.read_text() == "fake-api-key"
    for path in [CONFIG, SECRET]:
        try:
            with path.open("ab"):
                raise AssertionError("writable input")
        except OSError as error:
            assert error.errno == errno.EROFS
    OUTPUT.mkdir(mode=0o700)
    replies = json.loads(Path("/account.json").read_bytes())
    calls = []

    class Api(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def do_GET(self):
            assert self.headers["Authorization"] == "Bearer fake-api-key"
            path = urlsplit(self.path).path
            calls.append(path)
            response = json.dumps(replies[path]).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(response)))
            self.end_headers()
            self.wfile.write(response)

    cli = ["karakeep-publisher", "--config", str(CONFIG)]
    with HTTPServer(("127.0.0.1", 8181), Api) as api:
        threading.Thread(target=api.serve_forever, daemon=True).start()
        assert not DATA.exists()
        for cmd in ["doctor", "preview", "publish", "health"]:
            subprocess.run([*cli, cmd], timeout=90, check=True)
        api.shutdown()
    assert DATA.is_file()
    assert calls.count("/api/v1/bookmarks") == 6
    assert {p.name for p in OUTPUT.iterdir()} == {"index.html", "feed.xml", "feed.json"}
    assert json.loads((OUTPUT / "feed.json").read_bytes())["items"]
    subprocess.run(["python", "/measure_scan.py"], timeout=180, check=True)
    rss = resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss
    print("Publisher child peak RSS (KiB)", rss)
    assert rss < 256 * 1024


if __name__ == "__main__":
    if sys.argv[1] == "prepare":
        prepare()
    elif sys.argv[1] == "recreate":
        assert DATA.is_file()
        OUTPUT.mkdir(mode=0o700)
        subprocess.run(
            ["karakeep-publisher", "--config", str(CONFIG), "health"],
            check=True,
            timeout=30,
        )
    else:
        smoke()
