# Set up a Synology publisher

Use this guide for a new project or when rebuilding the NAS. For an installed publisher, use [Operations](../../docs/operations.md).

1. Create a private Compose project alongside your other projects. Copy [compose.yaml](compose.yaml) and save [config.example.toml](config.example.toml) as `config.toml`. Create `secrets` and `data` directories owned by `10001:10001` with mode `0700`. Keep the configuration and credentials readable by UID 10001 with mode `0600`.
2. Put the Karakeep read-only API key in `secrets/karakeep-api-key`. Use a dedicated `secrets/id_ed25519` and the [receiver's verified host pin](../server/README.md) in `secrets/known_hosts`. Set the exact exclusion list and tag IDs from the [Karakeep setup instructions](../../README.md#set-up-the-privacy-controls-once). Keep `enabled = false` for the initial review.
3. In the project's `.env`, set `PUBLISHER_DIGEST` to the 64 hex digits from [release readiness](../../RELEASE-READINESS.md) and `KARAKEEP_NETWORK` to the existing Karakeep Docker network name. Configure the reachable Karakeep service origin and the receiver's literal Tailscale IP with ordinary OpenSSH. For HTTP to Karakeep, use a trusted private service network. Follow [Synology's outbound Tailscale setup](https://tailscale.com/docs/integrations/synology#enable-outbound-connections) if the NAS does not already have outbound support. If Docker rejects `NanoCPUs`, remove `cpus: 0.5` from the local Compose file. Keep the memory limit.
4. Run `sudo docker compose pull publisher` and one `sudo docker compose run --rm -T publisher doctor --probe`. Review the full history before setting `enabled = true`. Publish once with `sudo docker compose run --rm -T publisher publish`. Then follow [Run unattended](../../docs/operations.md#run-unattended).

The Compose project uses the Karakeep network and a separate egress bridge. It exposes no ports. It mounts only publisher configuration, credentials and state.

## Private history preview

For a new installation or a change to the privacy controls, review the full projection on the NAS. Create a private `review` directory writable by UID 10001. This writes directly to a new local file without sending bookmarks to Docker logs:

```sh
sudo docker compose run --rm -T -v "$PWD/review:/review" --entrypoint /bin/sh publisher -c 'umask 077 && set -C && exec karakeep-publisher preview --all-eligible --format json > /review/history.json'
```

Use a new filename for each run and delete private review files when finished. Treat interrupted output as incomplete.
