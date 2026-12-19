# SPDX-License-Identifier: GPL-3.0-only
"""Validate the protected release and guard exact index promotion."""

import json
import os
import re
import subprocess
import sys
import tomllib
from pathlib import Path

IMAGE = "ghcr.io/nedrichards/karakeep-publisher"
VERSION = r"(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*)"
DIGEST = r"sha256:[0-9a-f]{64}"


def run(*command):
    return subprocess.check_output(command, text=True, timeout=180)


def require(ok):
    if not ok:
        raise SystemExit("Release gate failed")


def version(tag, declared):
    require(re.fullmatch("v" + VERSION, tag) and tag[1:] == declared)
    return tag[1:]


def validate_tag():
    v = version(
        os.environ["GITHUB_REF_NAME"],
        tomllib.loads(Path("pyproject.toml").read_text())["project"]["version"],
    )
    sha = os.environ["GITHUB_SHA"]
    require(re.fullmatch("[0-9a-f]{40}", sha))
    require(run("git", "rev-parse", "HEAD").strip() == sha)
    run("git", "merge-base", "--is-ancestor", sha, "origin/main")
    with open(os.environ["GITHUB_OUTPUT"], "a") as out:
        print(f"version={v}", file=out)


def platforms(index):
    actual = {}
    attestations = []
    require(index["schemaVersion"] == 2)
    for item in index["manifests"]:
        arch = item["platform"]["architecture"]
        require(re.fullmatch(DIGEST, item["digest"]))
        if (
            item.get("annotations", {}).get("vnd.docker.reference.type")
            == "attestation-manifest"
        ):
            attestations.append(item["annotations"].get("vnd.docker.reference.digest"))
            continue
        require(item["platform"]["os"] == "linux" and arch not in actual)
        actual[arch] = item["digest"]
    require(set(actual) == {"amd64", "arm64"} and len(set(actual.values())) == 2)
    require(len(attestations) == 2 and set(attestations) == set(actual.values()))
    return actual


def inspect(reference):
    return platforms(
        json.loads(run("docker", "buildx", "imagetools", "inspect", "--raw", reference))
    )


def newer(v, tags):
    return any(
        tuple(map(int, t.split("."))) >= tuple(map(int, v.split(".")))
        for t in tags
        if re.fullmatch(VERSION, t)
    )


def main(action):
    if action == "validate":
        validate_tag()
        return
    digest = os.environ["DIGEST"]
    require(re.fullmatch(DIGEST, digest))
    reference = f"{IMAGE}@{digest}"
    actual = inspect(reference)
    if action == "inspect":
        with open(os.environ["GITHUB_OUTPUT"], "a") as out:
            for name, value in actual.items():
                print(f"{name}={value}", file=out)
        return
    require(action == "promote")
    v = version(os.environ["GITHUB_REF_NAME"], os.environ["VERSION"])
    sha = os.environ["GITHUB_SHA"]
    require(re.fullmatch("[0-9a-f]{40}", sha))
    tags = run(
        "gh",
        "api",
        "--paginate",
        "/users/nedrichards/packages/container/karakeep-publisher/versions?per_page=100",
        "--jq",
        ".[].metadata.container.tags[]",
    ).splitlines()
    require(os.environ["CANDIDATE"] in tags and not newer(v, tags))
    require(f"sha-{sha}" not in tags)
    require(inspect(f"{IMAGE}:" + os.environ["CANDIDATE"]) == actual)
    for tag in [v, f"sha-{sha}", v.rsplit(".", 1)[0], "latest"]:
        target = f"{IMAGE}:{tag}"
        run("docker", "buildx", "imagetools", "create", "--tag", target, reference)
        info = run("docker", "buildx", "imagetools", "inspect", target)
        require(
            re.search(r"^Digest:\s+" + digest + r"$", info, re.MULTILINE)
            and inspect(target) == actual
        )
    with open(os.environ["GITHUB_STEP_SUMMARY"], "a") as summary:
        print(f"Promoted {v} at `{reference}`\n", file=summary)
        for name, value in actual.items():
            print(f"* {name} `{value}`", file=summary)


if __name__ == "__main__":
    main(sys.argv[1])
