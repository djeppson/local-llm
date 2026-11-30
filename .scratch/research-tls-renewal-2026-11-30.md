# CA / ACME alternatives research — for `dj7900` (nginx, single domain `dj7900-local.darrenjeppson.com`)

Research date: late Nov 2026. Sources are inline; version/star claims verified against GitHub API and project release pages on the dates cited.

> **SUPERSEDED RECOMMENDATION — read [handoff-tls-renewal.md](handoff-tls-renewal.md) first (noted 2026-11-30):**
> Issuance is **already automated in AWS**: certbot in a Lambda (DNS-01 via Route 53) → S3 + DynamoDB TTL trigger for re-issuance. The chosen path is to **keep that pipeline** and automate only the *delivery* half (S3 pull → `deploy-cert.sh` → nginx reload). The ranking and "Recommended stack" sections below are therefore the **fallback** if the Lambda pipeline is ever retired — not the current plan. The gotchas section (zombie-account rule, no expiry emails, shrinking lifetimes, watchdog) still applies unchanged.

## 1. CA alternatives

| CA | Free tier | ACME | EAB | Rate / limits | DNS-01 / wildcard | Notes 2025–2026 |
|---|---|---|---|---|---|---|
| **Let's Encrypt** | 90d today → **64d Feb 2027 → 45d Feb 2028** (https://letsencrypt.org/2026-02-24/rate-limits-45-day-certs) | Yes (reference CA) | No | 50 certs/domain/7d, 300 orders/3h, 1,152 auth failures → account pause (https://letsencrypt.org/docs/rate-limits/); **ARI renewals exempt from all limits** | HTTP-01, TLS-ALPN-01, DNS-01 (wildcard only via DNS-01) | OCSP shut down Aug 2025; expiry **emails killed Jun 2025**; opt-in 45d `tlsserver` profile since May 2026; new "Generation Y" roots (https://letsencrypt.org/2025-11-24/gen-y-hierarchy) |
| **ZeroSSL** | 90d, unlimited certs; free plan ~1 domain/cert, no wildcard/IP | Yes (acme.sh's default CA) | **Required** (fetchable via email alone; acme.sh does this automatically) | 3 certs per domain per 7d (free) | HTTP-01, DNS-01 | CAA ids `sectigo.com`/`trust-provider.com`/`usertrust.com`; no staging env. Caddy uses it as built-in LE failover. (https://acmeprotocol.dev/getting-started/) |
| **Google Trust Services (E1/E2/E3)** | Free DV/EV, **user-selectable lifetime** | Yes, incl. **staging** dir (`dv.acme-v02.test-api.pki.goog`) and **ARI** | Required — create via `gcloud publicca external-account-keys create` (keys single-use) | Account-based; not the tight per-domain caps of LE | All three challenges | Best "free + flexible" option; broad trust incl. old Android (https://acmeprotocol.dev/getting-started/) |
| **SSL.com** | Free 90d DV, 1 domain + optional www | Yes (separate RSA/ECC directories) | Optional | Free tier caps | HTTP-01, DNS-01 only; no ARI | Fine as a second opinion CA |
| **Sectigo / DigiCert** | Trial/cert-per-month pricing; not free at homelab scale | Yes (Sectigo per-account SCM URL; DigiCert via CertCentral `one.digicert.com/mpki/...`) | Required | Per-contract | DV/OV/EV; DNS-01 available | Overkill here — cost per renewal, no free tier (https://vpsdime.com/knowledgebase/getting-started/ssl-certificates, rev. 2026-07) |
| **Buypass Go SSL** | — | — | — | — | — | **Dead**: stopped issuing Oct 2025, ACME shut down Apr 2026. Do not use (many stale guides still reference it). |
| **smallstep `step-ca`** (private CA) | Unlimited, any lifetime | ACME server + `step-ca` client (https://smallstep.com/blog/private-acme-server) | Provisioner-based | None | Internal hostnames, any key | Certs **only trusted by devices that install the root** (or via Caddy's internal-CA path for `.local`/`.home.arpa` names). Zero public exposure, zero rate limits — but real operational cost in browser/phone trust and revocation. |

Context driving all of this: CA/Browser Forum max lifetime drops to **200d (2026) → 100d (2027) → 47d (2029)** (https://cabforum.org/working-groups/server/baseline-requirements/documents/CA-Browser-Forum-TLS-BR-2.3.1.pdf). Renewal toil is only *increasing* industry-wide; a human-in-the-loop model (like expiry emails — which LE has removed) is dead.

## 2. ACME clients

Stars verified 2026-11-30 via GitHub API; all active (last push ≤5 days old).

| Client | Stars | Challenge support | DNS-provider breadth | Container friendliness | Renewal story |
|---|---|---|---|---|---|
| **Caddy** (2.11.x) | ~80k | HTTP-01, TLS-ALPN-01, DNS-01 (DNS providers compiled in via `xcaddy`) | Via plugins (Cloudflare etc.) | Single static Go binary, official image; certs auto-placed, no deploy step | **Best**: automatic, LE + ZeroSSL failover, **ARI since 2.8**, ACME profiles since 2.10; on-demand TLS optional |
| **acme.sh** | ~48k | All three | **Broadest**: ~70 DNS providers built in; `--server google` / `--server sslcom` / ZeroSSL shortcuts | Pure shell, tiny; official `neilpang/acme.sh` container; trivial cron in container | `--cron-job` self-schedules; `--deploy-hook` fires per cert; **default CA is ZeroSSL** |
| **certbot** (EFF) | ~33k | All three | Via plugins (certbot-dns-cloudflare etc.) | Official image; needs volume for `/etc/letsencrypt` + hook for reload | systemd timer or cron + `renew --deploy-hook`; most-documented path, LE-centric (https://rivalivo.com/blog/acme-clients-certbot-acme-sh-lego-cert-manager-win-acme) |
| **lego** (v5.8.2) | ~10k | All three | ~60 providers, built into one binary | **Best raw container fit**: single static binary, no deps, no daemon; common `lego run` + `lego run --renew --lego.path` pattern | You drive it (cron/entrypoint); great in CI/one-shot containers |
| **Traefik** (3.7.x) | ~66k | Via lego under the hood (HTTP-01, TLS-ALPN-01, DNS-01) | Natively in lego lib | Official image; **Docker-label discovery** | Auto-renew, assumes 90d (2160h) lifetime; no ARI in docs as of Oct 2026 |
| **smallstep** | ~9k | Internal ACME only | n/a (self-issued) | Container or binary | Automatic via provisioner |
| **Nginx native ACME** (new) | — | HTTP-01, TLS-ALPN-01; `nginx-module-acme` (Rust, preview since Aug 2025), **ARI added 2026-04-20** (nginx-acme 0.4.0) | n/a (no DNS-01 yet) | Dynamic module; still early/preview | Reload-based | (https://www.ajayk.sh/blog/nginx-vs-caddy-vs-traefik-2026/) |

Note for this setup: if keeping nginx, the nginx-native ACME module is *preview* quality and **lacks DNS-01** — not a set-and-forget bet this year.

## 3. Renewal architectures, ranked for this host

1. **Caddy replacing nginx as the TLS terminator** (single container). 3-line Caddyfile per site; ACME is a first-class citizen — obtain, renew (ARI-aware), reload, LE→ZeroSSL failover, all internal to the process. The current S3-copy + deploy-script + restart chain disappears entirely. Cost: rewriting nginx vhosts (small for a single domain); Caddy closes WebSockets on config reload unless `stream_close_delay` is set. (https://www.bigiron.cc/guides/caddy-vs-nginx-vs-traefik, https://techfuelhq.com/homelab/caddy-vs-nginx-proxy-manager-vs-traefik-2026/)
2. **Keep nginx + containerized `acme.sh`** (least-churn option). One container, volume for `~/.acme.sh`, cron inside the container, `--deploy-hook` does the S3 pull (or better: acme.sh issues into a shared volume nginx mounts) + `podman-compose restart`. Self-contained, no S3 dependency needed at all once the container holds state. ZeroSSL EAB + `--renew-by-default` are one flag each. (https://acmeprotocol.dev/getting-started/)
3. **Traefik** — only if Docker-label self-registration for *all* future services is wanted. Right tool if the lab grows that direction; steepest learning curve; keeps one `acme.json` (protect it), no ARI. (https://techfuelhq.com/homelab/caddy-vs-nginx-proxy-manager-vs-traefik-2026/)
4. **DNS-01 via Cloudflare** (client-agnostic add-on, works with 1–3). Only needed if port 80 ever stops being reachable (CGNAT change), or for wildcards. DNS TXT records are **never proxied** by Cloudflare (orange cloud is irrelevant to DNS-01 — https://developers.cloudflare.com/dns/proxy-status/), but scoped token (Zone read + DNS edit) and recursive-resolver settings are the classic failure points (https://woitzik.dev/blog/cert-manager-wildcard-k3s-cloudflare/, https://community.cloudflare.com/t/letsencrypt-certificate-does-not-work-with-cloudflare-proxied-on/268403). ⚠️ If Cloudflare Universal SSL is ever enabled on the zone, its hidden ACME challenge TXT records break LE DNS-01 — use a CF Origin Certificate instead (https://docs.fly.io/networking/understanding-cloudflare).
5. **`step-ca` private CA** — only attractive for LAN-only names (`.home.arpa`-style); for `dj7900-local.darrenjeppson.com`, which is wanted to be *publicly* trusted, it trades one dependency (LE) for N device-trust installations. Not worth it at 1 domain. (https://smallstep.com/blog/private-acme-server)

## 4. Key gotchas

- **LE rate limits & zombie pauses**: 50 certs/registered-domain/7d; 1,152 consecutive auth failures pauses the whole account — a broken deploy-hook can silently brick all future renewals. **ARI-coordinated renewals are exempt from rate limits** — prefer clients that use ARI (Caddy ≥2.8, nginx-acme ≥0.4; acme.sh/certbot support it via ARI on LE) (https://letsencrypt.org/docs/rate-limits/, https://letsencrypt.org/2025-06-04/how-we-reduced-the-impact-of-zombie-clients.html).
- **Shorter lifetimes make the cadence matter**: 64d (Feb 2027) means renewal roughly every 40d; any "renew 30 days before expiry" logic (Traefik's 2160h default) gets tight. (https://letsencrypt.org/2026-02-24/rate-limits-45-day-certs)
- **No more expiry emails** (LE killed them Jun 2025, OCSP gone Aug 2025): you *must* add your own dead man's switch — e.g. `curl` your own endpoint from a cron and ping healthchecks.io / Uptime Kuma; a "renew succeeded" heartbeat every ~45d that pings a watchdog. A cert can renew while the *served* cert is still stale — check what the public endpoint actually presents, not just the issuance log (https://rivalivo.com/blog/acme-clients-certbot-acme-sh-lego-cert-manager-win-acme).
- **HTTP-01 vs CGNAT/CDN**: HTTP-01 needs inbound :80 reachable (and, via Cloudflare proxy, un-intercepted); TLS-ALPN-01 needs :443. DNS-01 needs no inbound ports and is the only wildcard path. Currently on HTTP-01 and working, so fine — but keep DNS-01 as the documented fallback.
- **ACME account-key / EAB hygiene**: keep the account key in one container volume, not S3-shared state; GTS EAB keys are *single-use* (generate fresh per enrollment, https://acmeprotocol.dev/getting-started/); never commit ZeroSSL EAB HMAC keys.
- **Container UID/GID + volume perms**: cert/key files written by the ACME container must be readable by the nginx container user (or use one shared volume); the usual failure is a renew-OK-but-403-nginx-can't-read-key. Keep `acme.json`/account dir 600 and on a bind mount, not S3 — S3 round-trips add a failure mode per renewal.
- **Staging**: test renewal paths against GTS's staging dir (`dv.acme-v02.test-api.pki.goog`) or LE staging before touching production state — ZeroSSL/SSL.com free tiers don't have clean staging.

## Recommended stack for `dj7900`

**Shortest path to zero toil (recommended):** replace the nginx TLS-termination role with **Caddy in a Podman container** (2.11.x), same upstream services, LE as primary CA (ARI auto) with Caddy's built-in ZeroSSL fallback. Delete the S3 copy step and the deploy script; Caddy owns issuance, renewal, and reload in one process. Keep a healthchecks.io heartbeat (curl over the public HTTPS endpoint) as the dead man's switch.

**If keeping nginx:** one `acme.sh` container (`neilpang/acme.sh`) with its state directory as a shared volume; nginx mounts the same volume and reloads on `--deploy-hook`. Drop S3 entirely. Optionally add GTS as a second CA (`--server google`) — the only free CA with user-defined lifetime and a real staging environment, hedging the 2027/2028 lifetime shrink.

Either way: **LE remains fine as primary** (ARI-exempt renewals), ZeroSSL as automatic fallback, and a watchdog ping as the only new moving part.

Caveats: star/version numbers are snapshots (2026-11-30 GitHub API; Caddy 2.11.7–2.11.9, lego v5.8.2, Traefik 3.7.17–3.7.19); no files were modified — this report is the full deliverable.
