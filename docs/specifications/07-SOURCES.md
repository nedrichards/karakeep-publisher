# Upstream evidence and verification checklist

Consulted 18 December 2026. These references inform the design, not a guarantee about installed versions. The implementation lead must recheck exact supported release schemas, dependencies, security fixes and action hashes before coding. Do not use try.karakeep.app/com as a test server.

- Karakeep API overview: https://docs.karakeep.com/api/karakeep-api/ — bearer credentials, cursor pagination and record types.
- Karakeep full account bookmarks: https://docs.karakeep.com/api/list-bookmarks/ — read account-wide pagination with includeContent=false, nested link content and tag attachments, createdAt. No archived/favourite filter.
- Karakeep tag verification: https://docs.karakeep.com/api/get-tag/ and https://docs.karakeep.com/api/list-tags/ — exact tag ID and usage metadata; verify expected name and supported schema, never infer empty from missing tag. Tag is not access control.
- Karakeep list bookmarks: https://docs.karakeep.com/api/get-list-bookmarks/ — v0.36.0 docs, list-specific GET, includeContent, sortOrder, limit and cursor. Confirm exact link discriminator/content shape and nullability from pinned OpenAPI/source: https://github.com/karakeep-app/karakeep ; select released version and record commit/schema. 
- Karakeep list metadata: https://docs.karakeep.com/api/list-lists/ — v0.34.0 docs metadata includes type, public, hasCollaborators, userRole. Check same contract in supported version. List-scoped API key privileges unverified; assume broad.
- rrsync: https://download.samba.org/pub/rsync/generated-files/rrsync.1.html — -wo, -no-del, -munge, restrictions and incompatibility with -s. Check installed version and patched security status. https://download.samba.org/pub/rsync/rsync.html — file update options.
- Tailscale grants: https://tailscale.com/docs/features/access-control/grants ; https://tailscale.com/docs/reference/grants-vs-acls — review additive policy, ordinary OpenSSH routing vs Tailscale SSH. Verify grants in own tailnet later.
- Apache sections: https://httpd.apache.org/docs/current/en/sections.html ; https://httpd.apache.org/docs/current/en/misc/security_tips.html ; https://httpd.apache.org/docs/2.4/mod/mod_alias.html — test merging and exact routes within real vhost later.
- Synology Project UI: https://kb.synology.com/en-global/DSM/help/ContainerManager/docker_project — confirms Compose-based projects. Exact NAS Compose and Tailscale networking unknown.
- GHCR: https://docs.github.com/en/packages/working-with-a-github-packages-registry/working-with-the-container-registry — GITHUB_TOKEN workflow publish and anonymous pulls of public packages.
- Docker Actions: https://docs.docker.com/build/ci/github-actions/multi-platform/ ; https://docs.docker.com/build/ci/github-actions/attestations/ ; https://docs.docker.com/build/ci/github-actions/test-before-push/ — multiarch, provenance, SBOM and testing; ensure tested digest is promoted.
- GitHub verification: https://docs.github.com/en/actions/how-tos/secure-your-work/use-artifact-attestations/use-artifact-attestations — attest OCI by digest. Verify current official action and permissions.
- Additional normative references for implementation to verify: RSS 2.0 https://www.rssboard.org/rss-specification ; JSON Feed 1.1 https://www.jsonfeed.org/version/1.1/ ; OpenSSH sshd authorized_keys https://man.openbsd.org/sshd.8 ; Docker Compose https://docs.docker.com/reference/compose-file/ ; Dependabot https://docs.github.com/en/code-security/dependabot ; GPLv3 https://www.gnu.org/licenses/gpl-3.0.html

- Codex goals: https://developers.openai.com/cookbook/examples/codex/using_goals_in_codex — persistent objective with measurable completion gates.

No production credentials, API calls, registry pushes, real server tests or exact Synology path/network checks were performed in preparing this pack. Example paths and IPs are placeholders.
