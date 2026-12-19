# Operator checklist

## Before the first public transfer

- Confirm the supported API version and account boundary. Assume a broad key. Create a private, manual, owned, unshared **Do not publish** list and a **private** tag. Record their exact IDs, plus the exact tag name. Keep a non-link text marker with the tag if unused tags disappear. A tag is a convention and conveys no access control. Use direct list membership. Do not rely on sublists.
- Inspect **all history** in Karakeep including archived, imported and favourited items. Mark every sensitive link with either exclusion. Review duplicates, shortlinks, document paths, titles, amendments, optional descriptions and allowed query keys. Keep unsafe originals excluded even if saving a separate clean URL. Do not enable if this workflow cannot reliably protect your data.
- Complete [server isolation](../deploy/server/README.md), host fingerprint verification, Tailscale grant and route review and [DSM setup](../deploy/synology/README.md). Verify an ordinary restricted OpenSSH key, no reverse access, distinct weblog rsync root, exact Apache vhost and handler isolation, DNS A/AAAA or CNAME, certificate, renewal and HTTPS redirect. Check the existing blog's cookies and CORS trust.
- With publication disabled run offline and online doctor, dry-run probe, summary, recent generation and full private JSON review. Check totals, holds, tag/list visibility and a test exclusion. A small window can refill from anywhere in the collection. Ensure future saves can be marked before the delay expires. Deliberately enable only after reviewing all this.
- Verify the first actual transfer before scheduling. Fetch /, /index.html, /feed.xml and /feed.json over HTTPS, inspect MIME, security headers, conditional GET and HEAD, parse the files and compare links, order and UUIDs. Check denial of unrelated paths. Confirm status and monitoring. Only then manually add the [two discovery links and visible anchors](../examples/blog-links.html) alongside the main weblog's own feed. Keep both subscriptions independent.

## Failure and incident response

Check status, failure code, age, counts and pending flag. A failed read can leave old files public indefinitely. A failed transfer can leave mixed generations. Retry only with a new scan. For urgent withdrawal stop scheduling and have an administrator independently remove or safely replace **all three** files, then clear caches where possible. A subscriber or archive may retain content forever. Never restore the public bundle from an older backup.

For suspected compromise disable publishing, revoke the API key and remove the SSH authorised key, audit tailnet grants, access logs, web files, backups and host integrity. Rotate keys independently, verify new host fingerprints out of band and recheck exclusions. Use fresh trusted state or a backup marked for reconciliation. Restart only after another full review. Never post logs containing personal data or enable HTTP tracing.

## Upgrade, rollback and restore

1. Stop scheduling, wait for all processes to exit, save private reviewed config, image digest, application version and schema version. Check disk space. From the project directory with a **new** backup name run
   ```sh
   docker compose run --rm -v "$PWD/backup:/backup" publisher backup-state /backup/pre-upgrade.sqlite3
   ```
   Protect it like the database. It uses SQLite backup and forces a fresh transfer after restore. Never copy an open database, discard journals, snapshot secrets into public artifacts or use automatic updates.
2. Verify the new attested digest on the workstation, read migration notes, disable publication, change the digest, pull, doctor and preview. Schema 2 is current. A known v1 database requires a writer for the transactional migration. Retain an offline consistent copy before that step. An automatic private before-v2.sqlite3 backup precedes the migration. If it already exists inspect and preserve it elsewhere before trying again. Unknown schemas block operation.
3. Roll back only to a compatible pinned image or restore a consistent pre-upgrade backup into an empty private data directory as state.sqlite3, owned by 10001, mode 0600. Keep the old directory intact offline. After an emergency server edit also force reconciliation by restoring a freshly created backup. Do not mix journal files. Verify the binding and inspect pending status, then review a new scan before enabling and checking all public endpoints.
4. Changing the account, API origin, marker identities, public origin or destination requires deliberate new state and review, including retirement of the old destination. Lost state can duplicate items and change dates. Tombstones grow indefinitely. Monitor capacity and remove abandoned private generation directories only while stopped. Never upload them.
