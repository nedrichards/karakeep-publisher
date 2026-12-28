# Changelog

## 1.2.0

Require Python 3.15 and expand Ruff checks. Simplify privacy configuration and historical identity handling, and reduce repeated scan and feed selection work. Publication and exclusion checks remain in place.

## 1.1.1 — 22 December 2026

RSS readers now show apostrophes and double quotes in titles and descriptions as written. The next successful publish refreshes the feed even if the bookmarks are unchanged. Existing item IDs stay the same.

## 1.1.0 — 20 December 2026

The bookmarks page now groups links by weekday and date in a railway departures layout. It adapts to small screens and dark mode without scripts or external assets.

The page, RSS and JSON Feed use the Karakeep save time for public bookmarks, in UTC to the second. The next publish refreshes all three files with the existing item IDs. Keep the existing SQLite state. No schema migration is required. JSON Feed leaves the body empty when there is no distinct enabled description. RSS and HTML omit empty or repeated descriptions.

## 1.0.0 — 19 December 2026

Initial opt-out exporter, three static formats, reviewed historical preview, SQLite identity and retry state, local and restricted rsync delivery, scheduler, operator templates and release gates. New installations start with empty schema 2 state. The internal v1 migration requires a private backup. Publication defaults to disabled.

Native AMD64 and ARM64 builds use Python 3.13 on Debian 13 stable, with all available stable/security package updates checked during each release build. Complete inventories and the maintainer's dated acceptance of listed unresolved OS findings accompany image verification. The image runs as UID 10001 with no package installer. First use requires both exclusion controls, private configuration and historical privacy review; installing the image does not enable publication.
