# SPDX-License-Identifier: GPL-3.0-only
import argparse
import json
import logging
import os
import signal
import stat
import sys
from pathlib import Path
from types import FrameType
from typing import Never

from . import __version__, config, doctor, orchestration, render, state
from .models import Busy, ConfigError, Failure, StateError


class Parser(argparse.ArgumentParser):
    def error(self, message: str) -> Never:
        # argparse normally echoes unknown flags and values.
        raise ConfigError("invalid arguments; see --help")


def parser() -> Parser:
    root = Parser(prog="karakeep-publisher", allow_abbrev=False)
    root.add_argument("--config", type=Path, default=Path("/config/config.toml"))
    root.add_argument("--version", action="version", version=__version__)
    commands = root.add_subparsers(dest="command", required=True)
    for name, help_text in {
        "preview": "review a private projection without saving state",
        "generate": "write a private preview to a new directory",
        "publish": "perform one enabled publication cycle",
        "run": "run enabled cycles until stopped",
        "doctor": "check deployment without publishing",
        "status": "show private-state counters and timestamps",
        "health": "check freshness of successful cycles",
        "backup-state": "write a new consistent private SQLite backup",
    }.items():
        sub = commands.add_parser(name, help=help_text, allow_abbrev=False)
        sub.add_argument("--version", action="version", version=__version__)
        if name == "preview":
            sub.add_argument(
                "--format",
                choices=("summary", "rss", "json", "html"),
                default="summary",
            )
            sub.add_argument(
                "--all-eligible",
                action="store_true",
                help="include historical links beyond the feed window in private review",
            )
        elif name == "generate":
            sub.add_argument("--output", type=Path, required=True)
        elif name == "doctor":
            group = sub.add_mutually_exclusive_group()
            group.add_argument("--offline", action="store_true")
            group.add_argument(
                "--probe", action="store_true", help="also execute rsync --dry-run"
            )
        elif name == "backup-state":
            sub.add_argument("path", type=Path)
    return root


def private_stdout() -> None:
    if sys.stdout.isatty():
        return
    info = os.fstat(sys.stdout.fileno())
    if not (
        stat.S_ISREG(info.st_mode)
        and info.st_uid == os.geteuid()
        and info.st_nlink == 1
        and not info.st_mode & 0o077
    ):
        raise ConfigError("use a private terminal or redirect into a new 0600 file")


def execute(args: argparse.Namespace) -> None:
    c = config.load(args.config)
    match args.command:
        case "run":
            orchestration.run(c, config_path=args.config)
        case "publish":
            print(json.dumps(orchestration.publish(c, config_path=args.config)))
        case "status" | "health":
            report = state.status(c, orchestration.now())
            if args.command == "status":
                print(json.dumps(report))
            elif not report["healthy"]:
                raise Busy("no recent healthy cycle")
        case "doctor":
            doctor.doctor(c, offline=args.offline, probe=args.probe)
        case "backup-state":
            target = args.path
            config.separate(c, target, args.config)
            config.trusted(target.parent, directory=True, private=True)
            with state.lock(c.publication.state_directory), state.database(c) as db:
                if db is None:
                    raise StateError("no database to back up")
                state.backup(db, target)
        case "preview" | "generate":
            generating = args.command == "generate"
            full = not generating and args.all_eligible
            if generating:
                config.separate(c, args.output, args.config)
                config.trusted(args.output.parent, directory=True)
                config.require(not os.path.lexists(args.output))
            elif args.format != "summary":
                private_stdout()
            print(
                "Private preview. New UUIDs and publication dates are provisional.",
                file=sys.stderr,
                flush=True,
            )
            proposal = orchestration.preview(c, all_eligible=full)
            if full and args.format == "json":
                # The history can exceed the public file size limit.
                json.dump(
                    render.json_feed(c.feed, proposal.links),
                    sys.stdout,
                    ensure_ascii=True,
                    indent=2,
                )
                print()
                return
            bundle = render.render(
                c.feed,
                proposal.links[: c.feed.max_items]
                if full and args.format == "summary"
                else proposal.links,
                proposal.built,
            )
            if generating:
                args.output.mkdir(mode=0o700)
                orchestration.write_files(args.output, bundle)
            elif args.format != "summary":
                sys.stdout.buffer.write(
                    bundle[
                        {"html": "index.html", "rss": "feed.xml", "json": "feed.json"}[
                            args.format
                        ]
                    ]
                )
                return
            print(json.dumps(proposal.counts))


def stop(signum: int, frame: FrameType | None) -> None:
    raise KeyboardInterrupt


def main(argv: list[str] | None = None) -> int:
    os.umask(0o077)
    logging.disable(logging.CRITICAL)
    signal.signal(signal.SIGTERM, stop)
    signal.signal(signal.SIGINT, stop)
    try:
        execute(parser().parse_args(argv))
        return 0
    except KeyboardInterrupt:
        return 130
    except Failure as exc:
        print(str(exc), file=sys.stderr)
        return exc.code
    except Exception:  # noqa: BLE001 - no untrusted details on stderr
        print("state, output or internal failure", file=sys.stderr)
        return 4


if __name__ == "__main__":
    sys.exit(main())
