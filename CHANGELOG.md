# Changelog

## 1.0.0 — 19 December 2026

Initial opt-out exporter, three static formats, reviewed historical preview, SQLite identity and retry state, local and restricted rsync delivery, scheduler, operator templates and release gates. New installations start with empty schema 2 state. The internal v1 migration requires a private backup. Publication defaults to disabled.

Native AMD64 and ARM64 builds use Python 3.13 on Debian 13 stable, with all available stable/security package updates checked during each release build. Complete inventories and the maintainer's dated acceptance of listed unresolved OS findings accompany image verification. The image runs as UID 10001 with no package installer. First use requires both exclusion controls, private configuration and historical privacy review; installing the image does not enable publication.
