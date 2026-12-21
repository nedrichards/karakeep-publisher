# Karakeep Publisher

Save a link in Karakeep and it can appear on your public bookmark page and in two feeds. To keep a link out, add the configured **private** tag or put it in the configured **Do not publish** list, as described below.

**Enabling this opens your entire history to publication.** The newest 50 eligible links appear by default. Older links can return when newer ones disappear. New saves ordinarily wait an hour. Imported history may already be old enough. Archives and favourites follow exactly the same rules.

Public bookmarks include their Karakeep save date on the page and in both feeds. Mark a bookmark private to withhold the link and its date together. Scraped descriptions are optional.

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
4. Review your entire history in a [private preview](deploy/synology/README.md#private-history-preview) before enabling publication.

If a link is already public, excluding it removes it from the page and feeds after the next successful publication. During a failure the old files can stay online. For urgent removal follow the [emergency steps](docs/operations.md#failure-and-incident-response); feed readers and archives may retain copies.

## Run your own

A scheduled container reads Karakeep and sends three static files to an independent web server. The NAS needs no incoming connection. The server needs no API key. If a check fails, previously published links may stay online.

For a new installation, prepare the [receiver](deploy/server/README.md) and [Synology project](deploy/synology/README.md) using the digest in [Release readiness](RELEASE-READINESS.md). For an installed publisher, see [Operations](docs/operations.md) for scheduling, alerts and upgrades.

See the [live bookmark page](https://bookmarks.nedrichards.com/) or subscribe via [RSS](https://bookmarks.nedrichards.com/feed.xml) or [JSON Feed](https://bookmarks.nedrichards.com/feed.json). The [discovery snippet](examples/blog-links.html) can add links to an existing weblog.

## Project specifications

See the [specifications](docs/specifications/README.md), [supported API](docs/compatibility.md), [configuration](docs/configuration.md) and [privacy limits](docs/security.md). Local and automated tests are described in [Contributing](CONTRIBUTING.md) and [Release maintenance](docs/release.md).

[Contributing](CONTRIBUTING.md) · [Report a security issue](SECURITY.md) · [GPL-3.0-only](LICENSE)
