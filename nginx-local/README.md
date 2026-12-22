# Nginx Local Reverse Proxy

TLS terminator for Open WebUI (`:443`) and the LAN-only plain-HTTP front door for the Infinity Code web UI (`:8082`), managed via **podman-compose** + **systemd**.

## Quick Start

```bash
# Start / stop / restart
sudo systemctl start nginx-local
sudo systemctl stop nginx-local
sudo systemctl restart nginx-local

# Check status
sudo systemctl status nginx-local
```

## Architecture

Same pattern as [`local-llm`](../README.md) — a `podman-compose.yml` driven by a systemd service unit.

| Component     | Detail                                                                                    |
| ------------- | ----------------------------------------------------------------------------------------- |
| **Container** | `nginx:alpine` on host network                                                            |
| **Ports**     | 443 (SSL), 80 (HTTP) — privileged, requires root; plus non-privileged `:8082` (Infinity)  |
| **Systemd**   | System-level service at `/etc/systemd/system/nginx-local.service`                         |
| **Config**    | `conf.d/` mounted read-only into `/etc/nginx/conf.d`                                       |
| **Certs**     | `certs/` mounted read-only into `/etc/nginx/certs`                                          |

### Why a System Service (not user service)?

Nginx binds to ports 443 and 80, which are privileged (< 1024). The container must run as root, so the systemd service lives in `/etc/systemd/system/` rather than `~/.config/systemd/user/`.

### Running the container directly (reference)

The service unit is the deployment mechanism. The equivalent manual invocation (run from this directory) is:

```bash
sudo podman run -d --name nginx-local \
  --network=host \
  --restart on-failure:5 \
  -v "$PWD"/conf.d:/etc/nginx/conf.d \
  -v "$PWD"/certs:/etc/nginx/certs:ro \
  docker.io/library/nginx:alpine
```

(2026-11-30: the former `run.sh` was retired — its unquoted `$(pwd)` was a CWE-78 finding in the sec-review. This quoted form is kept only as reference; the unit remains the single deployment path.)

## TLS Certificate Renewal

The cert for `dj7900-local.darrenjeppson.com` is issued for you in AWS: certbot runs in a **Lambda** (DNS-01 via Route 53), drops the bundle in S3 (`s3://certbot-{MANAGEMENT_ACCOUNT}-us-east-1/dj7900-local.darrenjeppson.com/`), and re-issuance is triggered by a DynamoDB record whose TTL expires before the real one.

> **2026-11-30:** the host-side automation (`bin/renew-tls.sh` — fetch → validate → install → restart → verify) and the `.env`/`.env.example` that configured it were **retired** (sec-review; user decision). Renewal is deliberately manual — the unattended pipeline's authority is scoped to **issuance + S3 staging only**, and install is always user-triggered.

### Renewal (manual)

1. **Fetch the newest bundle** from the pipeline — however you choose (e.g. `aws s3 cp` from the S3 prefix above, or the console).

1. **Copy the bundle files into `certs/`**, replacing the current set — at minimum `fullchain.pem` and `privkey.pem`, the two files `conf.d/default.conf` loads.

1. **Validate and restart:**

   ```bash
   sudo podman exec nginx-local nginx -t
   sudo systemctl restart nginx-local
   ```

1. **Verify what `:443` is actually serving:**

   ```bash
   echo | openssl s_client -connect localhost:443 -servername dj7900-local.darrenjeppson.com 2>/dev/null \
     | openssl x509 -noout -subject -issuer -enddate
   ```

The current live cert is Let's Encrypt, valid to **2026-12-16** (installed 2026-11-30); the TTL-triggered re-issuance should land a fresh bundle in S3 before then.

### Operational gotchas

- **No expiry emails, no OCSP:** Let's Encrypt killed expiry emails (Jun 2025) and OCSP (Aug 2025). The only warning that a cert is about to die is the pipeline's TTL re-issuance landing a fresh bundle in S3. There is an existing mechanism to email the user when a new certificate bundle is generated (typically days before expiration).
- **A broken issuance can pause the whole ACME account** (LE rate limits: repeated auth failures → account pause) — keep the trigger surface deterministic (TTL expiry + manual invoke only).
- **Lifetimes are shrinking:** LE 90d today → 64d Feb 2027 → 45d Feb 2028 — the renewal cycle gets tighter, not looser.

## Proxy Configuration

Two vhosts live in `conf.d/default.conf`:

### `:8082` — Infinity Code web UI (plain HTTP)

All traffic proxies to the Infinity daemon's WS surface on `127.0.0.1:8081` (the systemd unit `infinity-agent.service`; see [`docs/infinity-agent-user.md`](../docs/infinity-agent-user.md)).

**Why plain HTTP and why a separate port:** the bundled Web UI hardcodes its client URL as `ws://${window.location.host}` with no scheme override — serving it behind the TLS vhost would make browsers load an https page that then attempts a plaintext `ws://` connection, which they block (mixed content). A dedicated non-TLS listener keeps the scheme consistent end-to-end without app-side changes. There is no auth anywhere in this path (see Trust boundary below).

- **Default** (`/`) — the entire surface: static files + WebSocket upgrade, all on the same upstream; WS headers forwarded, buffering off, `tcp_nodelay` on
- **Timeouts** — 24h on connect/send/read so long-lived agent sessions survive idle periods

### `:443` — Open WebUI (TLS)

Open WebUI served at the root of the hostname. The config includes:

- **API endpoints** (`/api/`) — streaming-optimized, no buffering, extended timeouts for LLM completions
- **WebSocket endpoints** (`/ws/`, `/socket.io/`) — 24-hour timeout for persistent connections
- **Static assets** (`/static/`) — buffered, cached for 7 days
- **Default** (`/`) — standard proxy pass to Open WebUI on `127.0.0.1:8080`

## Trust boundary

The endpoint is a **single-user personal stack** — nginx itself performs no authentication on either vhost.

- **`:443` (Open WebUI):** the edge auth is **Open WebUI's own account authentication** (self-registration is **closed**; user-confirmed 2026-11-30).
- **`:8082` (Infinity Code web UI): no auth at any layer.** Verified in upstream `infinity-daemon/src/ws_handler.rs`: any WebSocket upgrade request is accepted (no token, no Origin check) and the same listener serves the UI + shell access via RAP tools. Anyone who can reach the port gets an agent with write access to group-writable repos. The boundaries are: bind address (`INFINITY_WS_BIND=127.0.0.1`, so only this proxy can reach it) + firewalld public zone allowing `8082/tcp` from the LAN (opened 2026-12-18; `firewall-cmd --permanent --add-port=8082/tcp`). Same rule as for the daemon's direct surface: never make the port routable beyond the home LAN without adding auth (recorded in the runbook §Traps).

**Reachability: LAN-only, both ports (user decisions 2026-12-08 + 2026-12-18).** There are no port forwards from the internet to this host; `:443` (Open WebUI) and `:8082` (Infinity web UI) are reachable from the home LAN only, with remote access via WireGuard (see [`network/network.md`](../network/network.md)). This supersedes the 2026-11-30 posture in which the endpoint was intentionally reachable from the internet over TLS with no IP/origin restriction.

> Recorded 2026-11-30 (sec-review run 3, NE-1 CWE-306 + NE-2 CWE-923 — **accepted + documented**). **2026-12-08 update:** the 2026-11-30 acceptance was premised on intentional internet reachability; with no port forwards in place, that premise no longer holds (the CWE-923 zone-reachability concern is mitigated at the network layer). NE-1 (CWE-306, no edge auth) is unchanged for `:443` — Open WebUI account auth remains the only auth at the edge. **2026-12-18 update:** `:8082` opened in firewalld public zone (`8082/tcp`) for LAN access to the Infinity web UI — a **no-auth** surface (see above), strictly weaker than the Open WebUI path.

## Verifying the proxy surface

```bash
# Both listeners up (host network — nginx itself binds them)
ss -ltn | grep -E ':(443|8082)\b'

# Infinity answers on :8082 and serves the bundled Web UI HTML
curl -s http://127.0.0.1:8082/ | head -5

# Open WebUI on :443 + its auth gate is still intact
curl -sk https://127.0.0.1/ -o /dev/null -w '%{http_code}\n'   # expect 200 or 302 to /signin

# Firewalld state for the exposed ports
sudo firewall-cmd --list-ports    # expect: 11434/tcp 80/tcp 443/tcp 8082/tcp ...
```

A phone/laptop on the LAN can reach `http://<host-ip>:8082/` (no TLS, no auth). If it does not, the two suspects are the firewalld zone (`8082/tcp` missing) and Wi-Fi client isolation on the AP — see [`network/client-connectivity.md`](../network/client-connectivity.md).

## Management

```bash
# View container logs
sudo podman logs -f nginx-local

# Restart after config/cert changes
sudo systemctl restart nginx-local

# Check nginx config syntax
sudo podman exec nginx-local nginx -t
```
