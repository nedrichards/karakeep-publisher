# Karakeep Publisher

Save a link in Karakeep and it can appear on your public bookmark page and in two feeds. To keep a link out, add the configured **private** tag or put it in the configured **Do not publish** list, as described below.

**Enabling this opens your entire history to publication.** The newest 50 eligible links appear by default. Older links can return when newer ones disappear. New saves ordinarily wait an hour. Imported history may already be old enough. Archives and favourites follow exactly the same rules.

Public bookmarks include their Karakeep save date in the page and both feeds. Mark a bookmark private to withhold the link and its date together. Scraped descriptions are optional.

No filter can reliably recognise a private document, a sensitive title or a personalised URL. Review your history first. Leave publishing disabled if you cannot reliably maintain both controls. Readers and archives can keep copies after you withdraw a link.

## Keep a bookmark private

After the [one-time setup](#set-up-the-privacy-controls-once), use these steps in the Karakeep v0.36 web app. If the bookmark already has the **private** tag, leave it attached.

1. Find the bookmark on your dashboard and open its **⋯ More options** menu.
2. Choose **Edit tags**, click **+ Add tag**, type `private` and select the existing **private** tag from the suggestions.
3. Close the dialog, refresh the page and check that **private** is still attached to the bookmark. Typing the word without selecting a tag does not apply it.

Alternatively, open **⋯ More options → Manage lists** and select **Do not publish** so it has a checkmark. Close the dialog, refresh and reopen it to confirm the list remains checked. Add the bookmark directly to this list, rather than a list nested inside it.

**Either method keeps the link out of the public page, RSS and JSON Feed.** You can use both. If both are applied, removing just one keeps the link private; removing both may make it public again. Here, `private` is an ordinary tag that this publisher recognises, not a change to permissions on the linked website or other shared lists.

Archiving, favouriting or putting a bookmark in some other private Karakeep list does **not** exclude it. Do not rely on AI to identify sensitive links for you.

### Set up the privacy controls once

Keep the publisher disabled while doing this. **Both controls must exist**, even if you normally use only one:

1. In **All lists → New list**, name the list **Do not publish**, choose **Manual list** and leave **Parent list** as **No parent**. Keep it private, owned by you, with no collaborators or nested lists.
2. In **All tags → New tag**, create a tag named exactly **private**, in lower case. If your Karakeep installation removes unused tags, keep it attached to a text note so it stays available.
3. Open each list/tag page and copy its ID from the end of the address: `/dashboard/lists/ID` or `/dashboard/tags/ID`. Put these in the publisher's [configuration](docs/configuration.md) as `exclusion_list_id` and `exclusion_tag_id`; leave `exclusion_tag_name = "private"`. Names alone do not connect the publisher to these controls. Deleting and recreating one with the same name gives it a new ID.
4. Follow the [private preview instructions](deploy/synology/README.md) and [initial review checklist](docs/operations.md). Test each method separately with an older harmless bookmark that appeared in the full preview, and confirm it disappears after marking it. Review your entire history before enabling publication.

If a link is already public, excluding it removes it from the page and feeds after the next successful publication. During a failure the old files can stay online. For urgent removal follow the [emergency steps](docs/operations.md#failure-and-incident-response); feed readers and archives may retain copies.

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

The public 1.0.0 container supports AMD64 and ARM64. Use the verified digest in [release readiness](RELEASE-READINESS.md) and follow the [Synology setup guide](deploy/synology/README.md). Keep publication disabled until setup and the full privacy review are complete. No working site is assumed.

[Contributing](CONTRIBUTING.md) · [Report a security issue](SECURITY.md) · [GPL-3.0-only](LICENSE)
