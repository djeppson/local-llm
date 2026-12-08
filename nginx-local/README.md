# Nginx Local Reverse Proxy

SSL-terminating reverse proxy for Open WebUI, managed via **podman-compose** + **systemd**.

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

| Component     | Detail                                                            |
| ------------- | ----------------------------------------------------------------- |
| **Container** | `nginx:alpine` on host network                                    |
| **Ports**     | 443 (SSL), 80 (HTTP) — privileged, requires root                  |
| **Systemd**   | System-level service at `/etc/systemd/system/nginx-local.service` |
| **Config**    | `conf.d/` mounted read-only into `/etc/nginx/conf.d`              |
| **Certs**     | `certs/` mounted read-only into `/etc/nginx/certs`                |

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

Currently this hosts Open WebUI at the root of the hostname. The config in `conf.d/default.conf` includes:

- **API endpoints** (`/api/`) — streaming-optimized, no buffering, extended timeouts for LLM completions
- **WebSocket endpoints** (`/ws/`, `/socket.io/`) — 24-hour timeout for persistent connections
- **Static assets** (`/static/`) — buffered, cached for 7 days
- **Default** (`/`) — standard proxy pass to Open WebUI on `127.0.0.1:8080`

## Trust boundary

The endpoint is a **single-user personal stack** — the trust boundary at the edge is **Open WebUI's own account authentication** (self-registration is **closed**; user-confirmed 2026-11-30). Nginx performs no authentication of its own.

**2026-12-08 (user decision): not internet-reachable.** There are no port forwards from the internet to this address; `:443` is reachable from the home LAN only, with remote access via WireGuard (see [`network/network.md`](../network/network.md)). This supersedes the 2026-11-30 posture in which the endpoint was intentionally reachable from the internet over TLS with no IP/origin restriction.

> Recorded 2026-11-30 (sec-review run 3, NE-1 CWE-306 + NE-2 CWE-923 — **accepted + documented**). **2026-12-08 update:** the 2026-11-30 acceptance was premised on intentional internet reachability; with no port forwards in place, that premise no longer holds (the CWE-923 zone-reachability concern is mitigated at the network layer). NE-1 (CWE-306, no edge auth) is unchanged — Open WebUI account auth remains the only auth at the edge.

## Management

```bash
# View container logs
sudo podman logs -f nginx-local

# Restart after config/cert changes
sudo systemctl restart nginx-local

# Check nginx config syntax
sudo podman exec nginx-local nginx -t
```
