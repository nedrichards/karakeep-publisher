# Configuration and commands

Start with [config.example.toml](../deploy/synology/config.example.toml). Paths refer to the filesystem inside the process. Supply an absolute path before the command, for example `karakeep-publisher --config /config/config.toml doctor --offline`. That path is also the default. Unknown keys, coercion, userinfo, symlinks, writable-by-others inputs and reused secret paths are errors. No environment token or CLI token. Use an operator-owned private parent with no untrusted writable ancestors, 0600 files and separate 0700 directories. Pre-create the writable state and local destination directories. Keep backup and generated previews outside both. Use distinct mounts and never bind the same directory under two names.

| Table | Key | Meaning and limits |
|---|---|---|
| karakeep | base_url | HTTPS origin only, lower-case ASCII DNS name and optional port, no trailing slash or API path |
| | allow_insecure_local_http | false by default. Only explicitly trusted single-label service on isolated network or loopback 127.0.0.1 for tests. Never enable on an untrusted network |
| | api_key_file | dedicated file with one printable non-space ASCII token up to 4096 bytes and optional LF |
| | exclusion_list_id, exclusion_tag_id | required exact IDs, 1–128 letters, digits, underscore or hyphen |
| | exclusion_tag_name | exact match, defaults to private |
| | page_size, max_items, max_pages | positive integers capped at their defaults of 100, 50000 and 600 respectively |
| | max_page_bytes, max_bytes | 1024–2097152 per response and at least that per pass up to 134217728, default maxima |
| | deadline_seconds | 1–600, default 300 |
| feed | title, description | required public plain text, up to 256 and 512 characters |
| | base_url | HTTPS origin with trailing slash, dedicated host, no port or subpath |
| | max_items | 1–500, default 50 |
| | include_scraped_description | false, opt in only after checking scraped descriptions |
| publication | enabled | defaults to false. Requires deliberate true for both transports |
| | state_directory | private persistent directory, local Linux filesystem with flock and fsync |
| | new_bookmark_delay_seconds | 0–604800, default 3600. Zero removes the review interval |
| | interval_seconds | 60–86400 after completion, default 900 |
| | stale_after_seconds | greater than interval up to 604800, default 3600. Allow for scan and transfer time |
| privacy | allowed_hosts, deny_hosts, deny_paths | optional arrays of lower-case ASCII DNS names or paths starting with slash. Default empty. Prefer an exact allowlist |
| privacy.allowed_query_keys | quoted host keys | optional exact host to key arrays, e.g. `"www.youtube.com" = ["v"]`. Review values and site semantics. Safety filters always apply |
| transport | type | rsync requires host, user, ssh_key_file and known_hosts_file, port defaults to 22. See [server](../deploy/server/README.md) |
| | type = "local" | replace the entire transport table with just type and directory, a dedicated existing output directory, for testing |

Never add secret material to this file. A changed origin, list, tag or transport destination requires new state. Treat an account switch under the same endpoint as a new installation too.

## Commands

- `preview` gives counts only. `--format rss|html|json` deliberately emits provisional data to a private terminal or owner-only regular file. Do not use a pipe or shared session. Use `--all-eligible --format json` for complete historical review beyond the window. The RSS and HTML paths retain an 8 MiB per-file cap. Check held items separately in Karakeep.
- `generate --output /private/new` writes the proposed window to a new 0700 directory. These commands neither allocate persistent IDs nor deliver.
- `doctor --offline` checks local configuration, permissions, state and client versions. `doctor` adds API, controls and TCP checks. `doctor --probe` also attempts a pinned rsync dry run. No arbitrary SSH commands.
- `publish` tries once. `run` starts immediately, retries failed cycles after 30–60 seconds with exponential backoff capped at the interval and waits a full interval after success. Restart after changing configuration.
- `status` emits safe JSON. Counts refer to the most recent completed selection and can differ from confirmed output. `health` uses the last full healthy cycle or first attempt as startup grace. Empty state fails health. Pending means the remote may be mixed. A successful scan alone does not renew health.
- `backup-state /backup/new.sqlite3` requires a separate existing private writable parent and a new file. A restored copy always forces reconciliation.
- Exit 0 means success including unchanged content, 2 usage/configuration/disabled, 3 API or policy, 4 state/output/internal, 5 transport, 6 busy or unhealthy, 130 interrupted. Logs omit original exceptions deliberately. Check credentials, schema and reachability locally before retrying. Do not turn on HTTP/SSH debug logging.
