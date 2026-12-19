# Dedicated bookmark host

These are examples for a later supervised deployment on Debian. Use a separate origin and a separate directory tree even if both websites share a machine. Never grant the NAS write access to the weblog. Keep the publisher disabled during preparation.

## Tailnet and SSH

1. Confirm the NAS can reach ordinary OpenSSH on the web server over the existing tailnet. Tailscale SSH interception on port 22 would bypass the OpenSSH authorized key restrictions. Have an administrator choose a separate OpenSSH port if necessary and adjust the firewall, grant, client port and host pin together. Avoid exposing any new public SSH service. Verify the destination listener and its fingerprint from a trusted console.
2. [The grant](tailnet-grant.example.json) is a fragment. Review tag ownership, existing administration access and every other ACL and [grant](https://tailscale.com/docs/features/access-control/grants). Grants add permissions. Check the policy editor's tests for NAS → web server TCP 22 allowed, NAS → other ports denied, unrelated nodes denied and no new reverse web server → NAS permissions. Restrict the server firewall to the observed tailnet source. Check the actual source from the running container with the administrator since bridge NAT can change it.
3. Install maintained security updates for openssh-server, rsync including rrsync, and Apache. Check `command -v rrsync`, `rrsync -help`, `rsync --version`, distribution advisories and patch revisions. Require support for [write-only, no-delete and munged links](https://download.samba.org/pub/rsync/generated-files/rrsync.1.html). Confirm there is no real `/rsyncd-munged` directory. Repeat the disposable tests below on matching packages.
4. Create a dedicated unprivileged `bookmark-publisher` account with its own primary group and no supplemental groups, sudo, cron, password authentication or other keys. Keep a working shell such as /bin/sh for the forced command. Use a root-owned home, startup files, .ssh directory and authorized_keys file readable by the account (e.g. 0755 directories, 0644 file). Keep StrictModes enabled. Check distribution account locking and PAM policy before relying on a public key. A locked account can also disable public key login. Keep an administrator session open while validating any Match User restrictions with `sshd -t` and inspecting the effective policy with `sshd -T -C`.
5. Under root-controlled /srv/www create an empty root-owned 0755 bookmarks-empty and a 0755 bookmarks owned by bookmark-publisher, readable but never writable by Apache. Exclude both from any other deploy root and site aliases. Limit writable space to this leaf and necessary system temp space. Prefer a dedicated filesystem and quota. Never place secrets here.
6. Generate a dedicated unattended Ed25519 key on a trusted workstation with `ssh-keygen -t ed25519 -f ./id_ed25519` in a new private directory. Mount the private key and known_hosts read-only, mode 0600 owned by UID 10001. Transfer only the public key to the administrator for [authorized_keys](authorized_keys.example). Replace every placeholder including source IP, path and key. [OpenSSH restrict](https://man.openbsd.org/sshd.8) disables forwarding, PTY and user rc. Also enforce AuthenticationMethods publickey, PasswordAuthentication no, PermitTTY no, PermitTunnel no, X11Forwarding no and AllowTcpForwarding no under Match User.
7. Use a dedicated known_hosts file with literal entries for this target only. No hashed names, wildcards or aliases. Pin the exact server host key. Compare the SHA256 fingerprint independently against the server administrator's `ssh-keygen -lf /etc/ssh/ssh_host_ed25519_key.pub`. A scan over the network alone gives no trust. Use a line of the form `100.64.0.20 ssh-ed25519 REPLACE_HOST_PUBLIC_KEY`, or `[100.64.0.20]:2222` for a custom port. Verify a new pin out of band before every rotation. Prefer literal tailnet IPs, IPv4 100.64.0.0/10 or bare IPv6 fd7a:115c:a1e0::/48. Lowercase ASCII MagicDNS names ending .ts.net also require trusted DNS and route checks from inside the container. The client accepts usernames matching `[a-z_][a-z0-9_-]{0,31}`, ports 1–65535 and simple absolute SSH file paths using ASCII letters, digits, slash, dot, underscore or hyphen.
8. Run `doctor --probe` from the disabled one-shot container. Verify the host pin, source address, allowed key, authorization and server logs. This dry run cannot prove write access. Never test with ssh echo or an interactive login.

The transfer uses [rsync](https://download.samba.org/pub/rsync/rsync.html) checksums, 0644 file permissions and three basenames. The destination `user@host:.` denotes the forced directory. Some patched rrsync packages reject the trailing slash spelling `./`. Transfer timeout is 120 seconds with a 60-second I/O timeout. Default temporary files and renames provide per-file replacement. Interrupted runs may leave different generations or hidden temporary files. After an uncertain result the publisher sends all names from a new scan. A compromised key can still fill the directory, overwrite public files and upload arbitrary names. rrsync provides neither a filename allowlist nor content validation.

## Web service

Plan DNS A/AAAA or CNAME and TLS issuance and renewal with the existing ACME process. Merge the following into the administrator's vhost layout, after an unrelated default-deny vhost. Replace certificate and include paths. For HTTP-01 validation arrange the challenge separately before enabling the redirect. Test renewals.

```apache
<VirtualHost *:80>
    ServerName bookmarks.nedrichards.com
    RewriteEngine On
    RewriteCond %{HTTP_HOST} ^bookmarks[.]nedrichards[.]com(:80)?$ [NC]
    RewriteRule ^ https://bookmarks.nedrichards.com%{REQUEST_URI} [R=301,L]
    RewriteRule ^ - [F]
</VirtualHost>
<VirtualHost *:443>
    SSLEngine On
    SSLCertificateFile /REPLACE/fullchain.pem
    SSLCertificateKeyFile /REPLACE/privkey.pem
    Include /etc/apache2/bookmarks/apache.conf
</VirtualHost>
```

Install [apache.conf](apache.conf) outside any webroot. Enable alias, headers, authz_core, rewrite and ssl. Audit [section merging](https://httpd.apache.org/docs/current/en/sections.html), global handlers, DirectoryIndex, ErrorDocument, Location, ProxyPass, CORS, redirects and rewrites. Test other vhosts and existing blog updates independently. Do not serve the writable directory via any other route. Apache symlink checks have race limitations. Keep munging and filesystem isolation. Treat HTML on this origin as potentially malicious even with CSP sandbox. Never grant credentialed CORS trust, use parent-domain cookies or put authenticated services on this origin. Audit existing blog cookies for host-only scope. Both hosts remain same-site.

Later, with administrator approval, run `apachectl configtest` and `apachectl -S` before reload. After the first reviewed publication, use `curl -i` and `curl -I` externally on HTTPS /, /index.html, /feed.xml and /feed.json. Check HTML, application/rss+xml and application/feed+json MIME types, nosniff, no-referrer, CSP, ETag and five-minute cache. Reissue a GET with If-None-Match and expect 304. Check denied POST, hidden paths, nested files, unknown names and direct weblog access. Verify the weblog's independent deployment cannot remove bookmarks. Add [the discovery and subscription snippet](../../examples/blog-links.html) alongside existing subscription links in a separate reviewed change.

## Local verification only

Run `python -m pytest tests/unit/test_transport.py tests/integration/test_pipes.py tests/integration/test_server.py` as a non-root user on a disposable Linux runner with apache2-bin, openssh-client, openssh-server, rsync, rrsync and loopback networking. Use a clean test account permitted to authenticate with keys. The pipe test exercises real rsync peers without SSH. The Apache syntax test omits Listen. The live local tests configure their own loopback listeners, keys, ports, temporary paths and config. The sshd fixture disables StrictModes solely because its protected temporary directory sits below /tmp, and replaces the tailnet host check only for 127.0.0.1. No NAS, real tailnet, PHP, ACME or production vhost merge is tested there.

For the local test transport use a dedicated output directory on the same filesystem as its writable parent. Each replacement uses an owner-only temporary sibling beginning .kp-write- in the parent. A hard crash may leave such files. Stop all writers, review ownership and remove only positively identified stale temporary files.
