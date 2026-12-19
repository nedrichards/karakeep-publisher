# Decisions and invariants

## Read a whole account twice

The feed window applies **after** validation and exclusion. An old entry can veto a more recent copy. Account and direct-list cursors do not provide snapshot isolation. Rechecking both controls and comparing complete passes reduces the race but cannot prevent a change immediately after collection. Reject disagreement or a partial response and try again later. Count known unsafe entries individually so withdrawing another item remains possible. The network boundary is Karakeep and the configured delivery endpoint only.

## Keep private identity out of formats

The policy boundary retains only safe candidates, their private ID, saved time and aggregate counters. Order by saved time descending with ascending ID ties, then take the window. The holding period affects additions. Formatters receive only public fields and the public feed configuration. All formats derive from the same objects. RSS GUIDs and JSON IDs use the same UUID URN. HTML uses the UUID in list anchors. Dates indicate first staged publication attempts in UTC. Imported links can share the same date. RSS reader markup is escaped before XML encoding. JSON uses plain content_text. See [RSS 2.0](https://www.rssboard.org/rss-specification) and [JSON Feed 1.1](https://www.jsonfeed.org/version/1.1/).

## Serialize writers and make uncertain work recoverable

A persistent Linux flock covers each attempt through confirmation. SQLite uses short transactions and synchronous EXTRA. Status uses a read transaction. The v1 to v2 migration adds an explicit reconciliation flag. A backup for restoration sets this flag in the copy. Newer or damaged state blocks operation.

| Boundary | Persistent effect | Restart |
|---|---|---|
| Start | Last attempt | Full scan |
| Valid scan | Last check, counts | Full scan |
| Unchanged and confirmed | Healthy timestamp only beyond diagnostics | No transfer |
| Validated files staged, before send | Pending semantic hash, checksums, build time and identity reservations | Full scan and resend all current files |
| Interrupted send or crash before commit | Pending, previous confirmed membership intact | Same, even on return to old hash |
| Successful send and commit | Confirmed hash, time, membership, tombstones and healthy time | Normal check |

The semantic hash includes ordered public data, public configuration and a format version. Bump it for incompatible output changes. Identical confirmed content reuses the build date. No XML, HTML, URLs or API payloads need to be persisted in SQLite. Abandoned staging directories are never read back. Old mappings preserve UUIDs on re-addition. The local directory and rsync destination each provide per-file replacement. There is **no atomic three-file switch**. Success means the client completed. Verify what the web server serves independently.

## Separate the web origin

An independent static HTTPS vhost limits a stolen publisher key's reach. It keeps the existing blog deployment independent and permits an explicit browser policy. Same-site cookie risks and arbitrary files within the restricted directory still need administrator controls. See [security](security.md).
