# Operating the publisher

## Run unattended

Once the first manual publication has succeeded, leave `[publication] enabled = true` in `config.toml` and use the publisher's built-in scheduler. In the NAS project directory, set `restart: unless-stopped` in `compose.yaml` and start the service:

```sh
sudo docker compose up -d publisher
```

It runs a cycle on start, waits 15 minutes after a successful cycle by default and retries failures with backoff. Docker restarts the service when the engine starts, provided the service was running before shutdown. Use one publishing scheduler for this project. To stop it deliberately, run `sudo docker compose stop publisher`.

On DSM 7, persist outbound Tailscale if you enabled it manually. Create **Control Panel → Task Scheduler → Create → Triggered Task → User-defined script**, choose **Boot-up** and run as **root**. Enter:

```sh
/var/packages/Tailscale/target/bin/tailscale configure-host &&
synosystemctl restart pkgctl-Tailscale.service
```

After a Tailscale package upgrade, rerun the task or reboot. Restart Tailscale from a LAN session or console if you need to run it immediately. [Synology outbound Tailscale setup](https://tailscale.com/docs/integrations/synology#enable-outbound-connections)

After the first scheduled cycle, `sudo docker compose exec -T publisher karakeep-publisher status` shows `healthy` and `last_success`. A cycle with no changed bookmarks still updates `last_success`. Keep the `data` mount across container upgrades to preserve feed IDs. Keep the web server's certificate renewal enabled for the bookmark site.

## Get notified when publishing stops

The Compose health check detects stale publishing even when the web server still serves the last files. To receive email only on failure, create a **Scheduled Task → User-defined script** in DSM, run it hourly as a user with Docker access, and enable **Send run details by email** and **only when the script terminates abnormally**. Use the absolute project directory and the Docker path reported by `command -v docker` in your NAS session:

```sh
cd /path/to/karakeep-publisher || exit 1
/path/to/docker compose exec -T publisher karakeep-publisher health
```

This task only reads health. It doesn't start another publisher. The default stale threshold is one hour. [DSM Task Scheduler](https://kb.synology.com/en-af/DSM/help/DSM/AdminCenter/system_taskscheduler?version=7)

## Upgrade and back up

- Stop the publisher, then record the current digest and make a private backup of its state. Create a private `backup` directory writable by UID 10001 first. Choose a new filename each time:

  ```sh
  sudo docker compose run --rm -T -v "$PWD/backup:/backup" \
    publisher backup-state /backup/pre-upgrade.sqlite3
  ```

- Read the changelog and use the new verified index digest in `.env`. Keep the existing `data` mount, run `sudo docker compose pull publisher` and recreate the service with `sudo docker compose up -d publisher`. Review a private preview after a Karakeep contract, account or privacy policy change. Use `doctor --probe` when the SSH receiver, pin or route changes.
- For rollback, pin the last compatible image. Restore a private state backup if the schema requires it. Keep the old database offline and let the publisher rescan Karakeep before rebuilding public output. Schema 2 can migrate known v1 state with a private backup. An account, source origin, marker ID or destination change requires separate state and review. See the [state contract](specifications/03-STATE-AND-OUTPUT.md).
- Weekly CI rebuilds and audits source images. The NAS stays on its pinned digest until you choose to install a reviewed release. Keep DSM and the receiving server on maintained security updates.

## Failure and incident response

Use `sudo docker compose logs --tail=50 publisher` and `sudo docker compose exec -T publisher karakeep-publisher status`. A failed read can leave old files public. An interrupted transfer may leave a mix of generations. The next attempt scans again.

For urgent removal, stop the publisher and have the server administrator remove or safely replace **all three** public files. Clear caches where possible. Subscribers and archives can retain earlier copies. Generate replacement content from a fresh scan rather than restoring an old public feed.

For suspected compromise, disable publishing and revoke the Karakeep API key and the receiver's authorized key. Check the hosts and tailnet, rotate the affected keys, and pin any replacement SSH host key from a trusted source. Review the resulting projection before restarting.

### Understanding unsafe bookmark counts

The status command includes `unsafe` and a breakdown of that count after the next successful scan. Each unsafe bookmark contributes to exactly one reason, using the first rule that rejects it.

| Counter | Meaning |
|---|---|
| `unsafe_url_format` | URL is too long, malformed or contains disallowed characters. |
| `unsafe_host` | Host fails public hostname or configured host rules, or the scheme is unsupported. |
| `unsafe_authority` | URL authority contains credentials, a disallowed port or a sensitive indicator. |
| `unsafe_fragment` | Fragment fails the safe anchor rules. |
| `unsafe_path` | Path fails character, sensitive indicator, traversal or configured deny rules. |
| `unsafe_query` | Query fields are malformed, repeated or contain sensitive indicators. |
| `unsafe_unknown_query` | Query key has no explicit allowance for the host. |
| `unsafe_display` | Scraped title or enabled description contains disallowed control characters. |

These counters contain no URLs, titles, hostnames or parameter values. Private exclusions take precedence. Existing stored status has no breakdown until another successful scan. The counters do not change publication eligibility.
