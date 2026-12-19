# DS218+ installation for a later, authorised deployment

Assume Intel AMD64, DSM 7.3 and Container Manager. Check your [Project UI](https://kb.synology.com/en-global/DSM/help/ContainerManager/docker_project), Compose version, storage paths, network names and ACLs locally. Do not start a project with the sample values.

1. On a trusted workstation verify the release and both platform manifests as in [release](../../docs/release.md). Record the index SHA256. Use a public, anonymously pullable image. Never put a GitHub PAT on the NAS.
2. Choose a private directory such as `/volume1/docker/karakeep-publisher`. Place `compose.yaml` and a reviewed copy of `config.example.toml` named `config.toml` there. Create adjacent `secrets`, `data`, `review` and `backup` folders owned by 10001:10001, mode 0700. Keep the parent administrator-controlled. Review DSM inherited ACLs, file indexing, shared-folder users, snapshots and backup encryption. No blanket write permissions.
3. Create a dedicated Karakeep API key in Settings → API Keys. Store only in `secrets/karakeep-api-key`. Prepare `secrets/id_ed25519` and `secrets/known_hosts` using the [server instructions](../server/README.md). Files including config should be mode 0600, readable by UID 10001. Verify the UID is appropriate for the NAS. The project mounts config and secrets read-only and persists only /data during scheduled operation. Never mount Karakeep storage, media or the Docker socket.
4. Verify the [API contract](../../docs/compatibility.md) and follow the [historical review checklist](../../docs/operations.md). Keep `enabled=false` and restart policy `"no"`. Prefer HTTPS. Plain HTTP sends a bearer token and requires a private trusted service network with no untrusted containers.
5. In the project directory set Compose variables `PUBLISHER_DIGEST` (64 lowercase hex digits only) and `KARAKEEP_NETWORK` (exact external network from Container Manager) via a private .env file. No secrets here. If DSM cannot interpolate required variables, substitute reviewed literal values locally and inspect the rendered config. The service also joins a normal egress bridge. There are no ports to expose.
6. In Container Manager → Project → Create select that directory and import the YAML, no web portal. Avoid automatic startup until reviewed. If the UI forces startup, perform one-shot checks first using the CLI. Verify `docker compose version` and run the following **from that directory**, using Compose v2.

```sh
docker compose config --quiet
docker compose pull
docker compose run --rm publisher doctor --offline
docker compose run --rm publisher doctor
docker compose run --rm publisher doctor --probe
docker compose run --rm publisher preview
docker compose run --rm -v "$PWD/review:/review" publisher generate --output /review/recent
```

Inspect recent files privately. For full review, use a trusted local terminal with **no session recording or Docker logging**. Compose stdout may be collected in logs. Use a one-shot shell inside the image to redirect directly to a new protected file and avoid writing links to the daemon stream. The fixed script below contains no variable interpolation inside the container.

```sh
docker compose run --rm -T -v "$PWD/review:/review" --entrypoint /bin/sh publisher -c 'umask 077 && set -C && exec karakeep-publisher preview --all-eligible --format json > /review/history.json'
```

Treat interrupted output as incomplete. Verify exit status, inspect every projected link and remove the private review files when finished. Repeat after exclusions using fresh names. Check the host has room for history and tombstones. The 256 MiB and 0.5 CPU limits are starting values. Large histories can require a larger private review budget. Never shrink scan limits to silently truncate a scan.

## Networking

Test both Karakeep and the tailnet endpoint **from this container**. Prefer the exact server Tailscale IP. Check DNS, external network membership, that egress is not internal-only, bridge gateway selection, NAS outbound Tailscale/TUN support, route, grants, observed NAT source, host firewall and the **ordinary OpenSSH** listener. Tailscale SSH interception can bypass forced keys. The probe only exercises authentication and dry-run authorization. Check the server logs as administrator. Do not add a second daemon, privileged mode or public ports. A last-resort reviewed host-network configuration would remove both networks and share the host stack and local services, increasing access and losing container DNS. Do not change routes or privileges automatically.

## Start only after review

Deliberately set `enabled=true`, run `docker compose run --rm publisher publish` once and verify all three files. Then change restart to `unless-stopped`, recreate with `docker compose up -d`, and check `docker compose logs -f publisher` and `docker compose exec publisher karakeep-publisher status`. Stop with `docker compose stop publisher`. Health does not itself trigger a restart. Configure external stale alerts if desired.

Alternatively keep restart disabled and use **only** DSM Task Scheduler with an authorised account and absolute paths verified on the NAS. For example, after verifying the actual Docker executable, schedule every 15 minutes

```sh
cd /volume1/docker/karakeep-publisher || exit 1
/usr/local/bin/docker compose -f /volume1/docker/karakeep-publisher/compose.yaml run --rm -T publisher publish
```

Stop either scheduler before [maintenance and recovery](../../docs/operations.md).
