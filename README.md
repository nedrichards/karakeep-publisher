# Karakeep Publisher

Save a link in Karakeep and it can appear on your public bookmark page and in two feeds. Put it in your private **Do not publish** list or add the **private** tag to keep it out. Either works, including a tag attached by AI.

**Enabling this opens your entire history to publication.** The newest 50 eligible links appear by default. Older links can return when newer ones disappear. New saves ordinarily wait an hour. Imported history may already be old enough. Archives and favourites follow exactly the same rules.

No filter can reliably recognise a private document, a sensitive title or a personalised URL. Review your history first. Leave publishing disabled if you cannot reliably maintain both controls. Readers and archives can keep copies after you withdraw a link.

## Try it offline

On Linux with Python 3.13 and uv, run the following from the source directory. Installing needs public package access or a populated cache. The walkthrough itself uses synthetic responses, a private temporary directory and local delivery only.

```sh
uv sync --frozen --no-install-project
. .venv/bin/activate
uv pip install --require-hashes -r build.txt -r lint.txt
uv build --no-build-isolation
uv pip install --no-deps dist/*.whl
karakeep-publisher --help
python -m pytest -q tests/unit/test_walkthrough.py -s
```

## Run your own

A scheduled container reads Karakeep and sends three static files to an independent web server. The NAS needs no incoming connection. The server needs no API key. If a check fails, previously published links may stay online.

1. Read the [privacy limits](docs/security.md) and [supported API](docs/compatibility.md).
2. Prepare the [restricted server and separate HTTPS site](deploy/server/README.md) and [Synology project](deploy/synology/README.md).
3. Follow the [operator checklist](docs/operations.md) with publishing disabled. Review the [configuration](docs/configuration.md) before enabling.
4. Readers can subscribe to [RSS](https://bookmarks.nedrichards.com/feed.xml) or [JSON Feed](https://bookmarks.nedrichards.com/feed.json) once deployed. Add the [discovery and subscription links](examples/blog-links.html) to the main weblog separately.

## Project specifications

The [specifications](docs/specifications/README.md) retain the original requirements, threat model, state contract, deployment constraints, build guidance and acceptance checklist. The adjacent [architecture](docs/architecture.md), [security](docs/security.md), [operations](docs/operations.md) and [release](docs/release.md) guides explain how the implemented project meets those requirements and record remaining checks.

See [release readiness](RELEASE-READINESS.md) before installing. This directory contains source and deployment templates. No hosted image or working site is assumed.

[Contributing](CONTRIBUTING.md) · [Report a security issue](SECURITY.md) · [GPL-3.0-only](LICENSE)
