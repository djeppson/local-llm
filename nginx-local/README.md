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

The cert for `dj7900-local.darrenjeppson.com` is issued for you in AWS: certbot runs in a **Lambda** (DNS-01 via Route 53), drops the bundle in S3 (`s3://certbot-{MANAGEMENT_ACCOUNT}-us-east-1/dj7900-local.darrenjeppson.com/`), and re-issuance is triggered by a DynamoDB record whose TTL expires before the real one. **`bin/renew-tls.sh` is the whole host side**: fetch the newest bundle from S3 → pick the freshest one → validate it → back up + install into `certs/` → `nginx -t` (auto-rollback) → restart the service → verify what `:443` is actually serving.

Idempotent: re-run any time; if S3 holds nothing newer than the live cert, it exits without touching anything.

### One-time setup

```bash
cd ~/projects/local-llm/nginx-local
cp .env.example .env   # then fill in all four values — the script refuses to run without them
```

| `.env` key               | Meaning                                               |
| ------------------------ | ----------------------------------------------------- |
| `S3_BUCKET`, `S3_PREFIX` | Where the Lambda drops the bundles                    |
| `AWS_REGION`             | Region the bucket lives in                            |
| `AWS_PROFILE`            | Profile (in `~/.aws`) with read access to that prefix |

Local paths are not config: the script stages bundles in `certs/pending/` (wiped after every completed run) and installs into `certs/`, both relative to this directory.

No secrets belong in `.env` — credentials stay in `~/.aws`. The script runs the fetch through a one-shot `amazon/aws-cli` container with `~/.aws` mounted read-only, so no aws-cli install is needed on the host.

### Running

```bash
cd ~/projects/local-llm/nginx-local

# Rehearsal, no AWS call, nothing live touched (needs a bundle already in certs/pending/):
SKIP_FETCH=1 DRY_RUN=1 bin/renew-tls.sh

# The real run (sudo prompt at the deploy step):
bin/renew-tls.sh

# Watchdog: report the cert actually served on :443, no .env / AWS / changes.
# Exit 1 = expired or <14 days left. Cron/alert ready.
bin/renew-tls.sh --check
```

Optional one-off env: `ENV_FILE=<path>` (use a different config file), `SKIP_FETCH=1`, `DRY_RUN=1` (stop after pick + validate).

> Scheduling (systemd timer / cron) is deliberately not wired up yet — the script is idempotent and `--check` is cron-ready whenever that's wanted.

## Proxy Configuration

Currently this hosts Open WebUI at the root of the hostname. The config in `conf.d/default.conf` includes:

- **API endpoints** (`/api/`) — streaming-optimized, no buffering, extended timeouts for LLM completions
- **WebSocket endpoints** (`/ws/`, `/socket.io/`) — 24-hour timeout for persistent connections
- **Static assets** (`/static/`) — buffered, cached for 7 days
- **Default** (`/`) — standard proxy pass to Open WebUI on `127.0.0.1:8080`

## Management

```bash
# View container logs
sudo podman logs -f nginx-local

# Restart after config/cert changes
sudo systemctl restart nginx-local

# Check nginx config syntax
sudo podman exec nginx-local nginx -t
```
