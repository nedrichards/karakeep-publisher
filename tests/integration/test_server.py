# SPDX-License-Identifier: GPL-3.0-only
"""Disposable, non-root loopback tests. Missing tools or isolation are failures."""

import getpass
import hashlib
import os
import shlex
import shutil
import socket
import subprocess
import time
from contextlib import contextmanager
from dataclasses import replace
from http.client import HTTPConnection
from pathlib import Path

import pytest

from karakeep_publisher import transport
from karakeep_publisher.models import FILES, Rsync, TransportError

pytestmark = pytest.mark.integration
SERVER = Path(__file__).resolve().parents[2] / "deploy/server"
HOST = "bookmarks.nedrichards.com"


def run(*argv, check=True):
    return subprocess.run(
        argv,
        check=check,
        timeout=15,
        capture_output=True,
        env={"PATH": "/usr/bin:/bin", "LC_ALL": "C"},
    )


def port_number():
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


@contextmanager
def daemon(argv, port):
    assert os.geteuid() != 0
    with subprocess.Popen(argv) as process:
        try:
            for _ in range(100):
                assert process.poll() is None
                try:
                    with socket.create_connection(("127.0.0.1", port), timeout=1):
                        break
                except OSError:
                    time.sleep(0.05)
            else:
                pytest.fail("local service startup timeout")
            yield process
        finally:
            process.terminate()
            try:
                process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait()


def apache(tmp_path, port, *, listen=True):
    binary = shutil.which("httpd") or "/usr/sbin/apache2"
    lib = (
        Path("/usr/lib64/httpd/modules")
        if "httpd" in binary
        else Path("/usr/lib/apache2/modules")
    )
    modules = [
        "mpm_prefork",
        "unixd",
        "authz_core",
        "headers",
        "alias",
        "mime",
        "cgi",
        "rewrite",
    ]
    loaded = run(binary, "-l").stdout.decode()
    directives = "\n".join(
        f"LoadModule {m}_module {lib}/mod_{m}.so"
        for m in modules
        if f"mod_{m}.c" not in loaded
    )
    for name in ("bookmarks-empty", "bookmarks", "blog"):
        (tmp_path / name).mkdir()
    config = tmp_path / "httpd.conf"
    template = (SERVER / "apache.conf").read_text().replace("/srv/www", str(tmp_path))
    config.write_text(f"""ServerRoot "{tmp_path}"
{directives}
DefaultRuntimeDir "{tmp_path}"
PidFile "{tmp_path}/httpd.pid"
ErrorLog "{tmp_path}/error_log"
TypesConfig /dev/null
ServerName localhost
{f"Listen 127.0.0.1:{port}" if listen else ""}
DocumentRoot "{tmp_path}/blog"
<Directory />
    Options None
    AllowOverride None
    Require all denied
</Directory>
<VirtualHost 127.0.0.1:{port}>
    ServerName blog.test
    <Directory "{tmp_path}/blog">
        Require all granted
    </Directory>
</VirtualHost>
<VirtualHost 127.0.0.1:{port}>
    RewriteEngine On
    AddHandler cgi-script .cgi .html
{template}
</VirtualHost>
""")
    args = [binary, "-f", config]
    run(*args, "-t")
    return args + ["-X"]


def test_apache_configtest(tmp_path):
    apache(tmp_path, 18881, listen=False)


def test_apache(tmp_path):
    port = port_number()
    args = apache(tmp_path, port)
    leaf = tmp_path / "bookmarks"
    (tmp_path / "blog" / "post").write_bytes(b"blog")
    for name in (*FILES, ".htaccess", "x.cgi", "index.html.php", ".temp"):
        (leaf / name).write_text(name)
    (leaf / "nested").mkdir()
    (leaf / "nested" / "feed.xml").write_text("hidden")
    (tmp_path / "empty").mkdir()
    run("rsync", "-r", "--delete", str(tmp_path / "empty") + "/", tmp_path / "blog")
    assert not (tmp_path / "blog" / "post").exists()
    (tmp_path / "blog" / "post").write_bytes(b"blog")

    def request(path, method="GET", host=HOST, **headers):
        conn = HTTPConnection("127.0.0.1", port, timeout=3)
        try:
            conn.request(method, path, headers={"Host": host, **headers})
            r = conn.getresponse()
            data = r.read()
            if host == HOST and r.status != 400:
                assert "sandbox" in r.headers["Content-Security-Policy"]
                assert "default-src 'none'" in r.headers["Content-Security-Policy"]
                assert r.headers["Referrer-Policy"] == "no-referrer"
                assert r.headers["X-Content-Type-Options"] == "nosniff"
                assert "max-age=300" in r.headers["Cache-Control"]
            return r.status, data, r.headers
        finally:
            conn.close()

    with daemon(args, port):
        for path, ctype in {
            "/": "text/html",
            "/index.html": "text/html",
            "/feed.xml": "application/rss+xml",
            "/feed.json": "application/feed+json",
        }.items():
            status, data, headers = request(path)
            assert status == 200
            assert data == (path[1:] or "index.html").encode()
            assert headers.get_content_type() == ctype
            assert headers["Last-Modified"]
            assert request(path, "HEAD")[:2] == (200, b"")
            assert headers["ETag"]
            assert request(path, **{"If-None-Match": headers["ETag"]})[0] == 304
        for path in (
            "/.htaccess",
            "/x.cgi",
            "/index.html.php",
            "/.temp",
            "/nested/feed.xml",
            "/feed.xml/extra",
            "/nested/../index.html",
            "/%66eed.xml",
            "//index.html",
            "/post",
        ):
            assert request(path)[0] in (400, 403, 404)
        for method in ("POST", "DELETE", "PUT", "OPTIONS", "TRACE"):
            assert request("/feed.json", method)[0] in (403, 405)
        assert request("/post", host="blog.test")[:2] == (200, b"blog")
        assert request("/feed.xml", host="blog.test")[0] in (403, 404)
        (leaf / "feed.xml").unlink()
        (leaf / "feed.xml").symlink_to(tmp_path / "blog" / "post")
        assert request("/feed.xml")[0] in (403, 404)


def test_sshd_rrsync(tmp_path, monkeypatch):
    port = port_number()
    binary = shutil.which("sshd") or "/usr/sbin/sshd"
    restricted = shutil.which("rrsync")
    assert restricted
    assert os.geteuid() != 0
    user = getpass.getuser()
    leaf = tmp_path / "bookmarks"
    outside = tmp_path / "outside"
    stage = tmp_path / "stage"
    for d in (leaf, stage, outside):
        d.mkdir(mode=0o700)
    for key in ("client", "server", "other"):
        run("ssh-keygen", "-q", "-t", "ed25519", "-N", "", "-f", tmp_path / key)
    pin = tmp_path / "known_hosts"
    pub = (tmp_path / "client.pub").read_text().strip()
    keys = tmp_path / "authorized_keys"
    entry = (
        (SERVER / "authorized_keys.example")
        .read_text()
        .splitlines()[-1]
        .replace("100.64.0.10", "127.0.0.1")
        .replace("/srv/www/bookmarks", str(leaf))
        .replace("/usr/bin/rrsync", restricted)
        .replace("ssh-ed25519 REPLACE_PUBLIC_KEY", pub)
    )
    keys.write_text(entry + "\n")
    keys.chmod(0o600)
    # StrictModes checks /tmp ancestors. Only the disposable listener uses
    # a private fixture directory instead of a root-managed home.
    assert tmp_path.stat().st_uid == os.geteuid()
    assert not tmp_path.stat().st_mode & 0o077
    config = tmp_path / "sshd_config"
    config.write_text(f"""HostKey {tmp_path}/server
Port {port}
ListenAddress 127.0.0.1
PidFile {tmp_path}/sshd.pid
AuthorizedKeysFile {keys}
AuthenticationMethods publickey
AllowUsers {user}
UsePAM no
PasswordAuthentication no
KbdInteractiveAuthentication no
PermitUserRC no
PermitRootLogin no
StrictModes no
""")
    # Test with disposable loopback as the exact destination, retaining client flags.
    target = Rsync("127.0.0.1", user, tmp_path / "client", pin, port)
    validate = transport.validate

    def fixture_destination(t):
        assert t.host == "127.0.0.1"
        validate(replace(t, host="100.64.0.20"))

    monkeypatch.setattr(transport, "validate", fixture_destination)
    for name in FILES:
        (stage / name).write_text(name)

    def hashes():
        return {n: hashlib.sha256((stage / n).read_bytes()).hexdigest() for n in FILES}

    def trust(key):
        pin.write_text(f"[127.0.0.1]:{port} " + (tmp_path / f"{key}.pub").read_text())

    run(binary, "-f", config, "-t")
    with daemon([binary, "-D", "-e", "-f", config], port) as listener:
        trust("other")
        with pytest.raises(TransportError):
            transport.send(target, stage, hashes())
        trust("server")
        with pytest.raises(TransportError):
            transport.send(
                replace(target, ssh_key_file=tmp_path / "other"), stage, hashes()
            )
        keys.write_text(entry.replace("127.0.0.1", "192.0.2.1") + "\n")
        with pytest.raises(TransportError):
            transport.send(target, stage, hashes())
        keys.write_text(entry + "\n")
        transport.send(target, stage, hashes(), dry_run=True)
        assert not list(leaf.iterdir())
        transport.send(target, stage, hashes())
        for n in FILES:
            assert (leaf / n).read_text() == n
            assert (leaf / n).stat().st_mode & 0o777 == 0o644
        dest = f"{user}@127.0.0.1"
        ssh = transport._ssh(target)
        assert run(*ssh, dest, "id", check=False).returncode
        ssh.remove("-oClearAllForwardings=yes")
        assert run(
            *ssh,
            "-oExitOnForwardFailure=yes",
            "-R",
            "0:localhost:1",
            "-N",
            dest,
            check=False,
        ).returncode

        def sync(*args):
            return run("rsync", "-e", shlex.join(ssh), *args, check=False)

        assert sync(dest + ":feed.xml", outside).returncode
        assert sync(stage / "feed.xml", dest + ":../outside/").returncode
        assert not list(outside.iterdir())
        assert sync("-r", "--delete", str(outside) + "/", dest + ":.").returncode
        assert (leaf / "feed.xml").exists()
        link = tmp_path / "escape"
        link.symlink_to(outside)
        assert sync("-l", link, dest + ":.").returncode == 0
        assert (leaf / "escape").is_symlink()
        assert not (leaf / "escape").exists()
        sync(stage / "feed.xml", dest + ":escape/")
        assert not list(outside.iterdir())
        # Interrupt rate-limited rsync after sshd starts receiving a replacement.
        (stage / "feed.xml").write_bytes(os.urandom(1024 * 1024))
        argv = transport._argv(target, False)
        argv.insert(1, "--bwlimit=64")
        with pytest.raises(TransportError, match="timeout"):
            transport._execute(argv, stage, timeout=2)
        assert (leaf / "feed.xml").read_text() == "feed.xml"
        # Killing the client is asynchronous at the remote end. Wait for this
        # disposable listener's sessions and temporary replacement to drain.
        children = Path(f"/proc/{listener.pid}/task/{listener.pid}/children")
        for _ in range(100):
            if not children.read_text().strip() and not list(leaf.glob(".feed.xml.*")):
                break
            time.sleep(0.1)
        else:
            pytest.fail("interrupted fixture receiver did not finish cleanup")
        # Capture the first failing process, without issuing a second transfer.
        # Only this synthetic fixture may expose subprocess diagnostics.
        process = subprocess.Popen
        with (tmp_path / "retry-stderr").open("w+b") as diagnostic:

            class FixtureProcess(process):
                def __init__(self, *args, **kwargs):
                    kwargs["stderr"] = diagnostic
                    super().__init__(*args, **kwargs)

            with monkeypatch.context() as patch:
                patch.setattr(subprocess, "Popen", FixtureProcess)
                try:
                    transport.send(target, stage, hashes())
                except TransportError:
                    diagnostic.seek(0)
                    pytest.fail(diagnostic.read().decode(errors="replace"))
        assert (leaf / "feed.xml").read_bytes() == (stage / "feed.xml").read_bytes()
