# Handoff — TLS cert deployment + renewal automation (dj7900-local)

**State:** active **Last updated:** 2026-11-30

## Context

- Open WebUI (`:8080`, rootless podman, host network) is fronted by a **nginx container** (`nginx-local`, system service `nginx-local`) that terminates TLS on `:443`. Live certs in `~/projects/nginx-local/certs/` (certbot 4-file layout); vhost config `~/projects/nginx-local/conf.d/default.conf` (hardcodes `dj7900-local.darrenjeppson.com`).
- **The renewal tooling lives in the nginx-local repo, not this one** (relocated 2026-11-30 — see below): `~/projects/nginx-local/bin/renew-tls.sh` + `.env.example` + the README "TLS Certificate Renewal" section (setup + running instructions live there — don't duplicate them here).
- **Verified 2026-11-30: the live-served cert on `:443` has been EXPIRED since 2026-08-02 (120 days).** Staged bundle in `~/Downloads/dj7900-local/` is valid → **2026-12-16**.
- **User framing:** "no real urgency — still a prototype. I don't want you to *fix* it — build me the process/script so I can do this (now and on an ongoing basis)." Credentials: **user sorts the AWS side; the script parameterizes `AWS_PROFILE`** and never creates/stores keys.
- **Issuance pipeline (AWS-side, already automated):** certbot in a **Lambda** (DNS-01 via Route 53) → bundles to **S3** (`certbot-{mgmt}-us-east-1/dj7900-local.darrenjeppson.com/`) + a **DynamoDB** TTL record whose deletion triggers re-issuance. The script is the manual half (S3 download → validate → install → restart), now automated.
- **DNS reality (verified 2026-11-30):** the public record points at the LAN IP (192.168.7.79) — **DNS-01 is the only viable challenge for this domain**, which is what the Lambda does. Host binds `:80` (image default site, 301).

## Relocation (2026-11-30)

- `bin/renew-tls.sh` and `.env.example` **moved out of local-llm into `~/projects/nginx-local`** (user: the TLS renewal process is nginx-specific). local-llm's `bin/` removed; both files had been untracked there. **nginx-local is NOT a git repo** (has a `.gitignore`, no `.git`) — "uncommitted" doesn't apply there; the script is currently tracked by nothing.
- Script header no longer points at this repo's disposable `.scratch/handoff-tls-renewal.md`; it points at the nginx-local README. **No code changes were needed for the move:** `ENV_FILE` resolves to `<script>/../.env`, so the root `.env.example` + `bin/` layout carries over as-is.
- nginx-local `.gitignore` now covers `.env` and `certs-bak-*/` (the script's backup dirs) alongside the pre-existing `certs/` — correct-by-default if that repo is ever `git init`ed.
- nginx-local `README.md` gained the **"TLS Certificate Renewal"** section: what the script does, one-time setup (`cp .env.example .env` + the six keys), running (rehearsal / real run / `--check`), scheduling note.
- **Verified post-move (all read-only):** `bash -n` OK; `--check` reports the live 120-day-expired cert (exit 1); bare run refuses naming all six required keys; `SKIP_FETCH=1 DRY_RUN=1` correctly demand only the five non-`STAGING_DIR` keys (env-provided values win). **Not yet exercised:** real S3 fetch and the real deploy — those need the user's profile + sudo (the first real run covers both).
- Pre-move testing carried over with the file: `--check` works with no `.env` at all; dotenv loader semantics (comments, quotes, env-override, `ENV_FILE=` location override) all verified against the real bundle on 2026-11-30.

## Deferred by user (2026-11-30) — do only AFTER the user trial-runs the relocated script

The user explicitly held these back: *"I do not want to execute the handoff updates immediately — I will trial run the process before that happens."* None of this has been done:

1. **nginx-local repo-local `AGENTS.md`** (new file — none exists there): nudge that TLS renewal lives in this repo (`bin/renew-tls.sh`), `.env` is required and never committed, `certs/` is the live-mounted surface, and `sudo systemctl restart nginx-local` is live-impact. Keep it short and map-style (local-llm's `AGENTS.md` is the pattern).
1. **local-llm `AGENTS.md`** (repo-local, exists): add a pointer that `:443`/TLS renewal tooling lives in the **external** `~/projects/nginx-local` repo — otherwise diagnose-from-docs sessions dead-end at the `nginx-local.service` symlink entry.
1. **Global `opencode/AGENTS.md`** — likely **not needed** (nginx-local is machine-specific and already mapped by local-llm's repo-local file). Only raise with the user if they want cross-repo awareness; edits there require explicit user confirmation per that file's own caution.
1. **Doc updates — only once the new cert is actually live** (both statements are still TRUE today, so don't pre-empt):
   - local-llm `README.md` (~line 52) expired-cert warning — refresh + point at nginx-local for renewal.
   - `docs/openwebui.md` Gotchas (~line 101) expired-cert note — same treatment.

## Open decisions

- **User trial run** (gates the whole Deferred section): `cd ~/projects/nginx-local && cp .env.example .env`, fill the six values (`S3_BUCKET`, `S3_PREFIX`, `AWS_PROFILE`, `AWS_REGION`, `STAGING_DIR`, `NGINX_LOCAL_CERTS_DIR` — no defaults anywhere, script refuses without them), then the rehearsal and/or real run per the README.
- ⚠️ **Staged bundle expires 2026-12-16** — if S3 holds nothing newer, deploying it burns the last 16 days of a 90-day cycle; a fresh re-issuance (delete the DynamoDB TTL record / invoke the Lambda, AWS side) should follow so the next cycle starts clean.
- **Scheduling:** deliberately deferred — the script is idempotent and `--check` is cron-ready; a systemd timer is a one-liner whenever wanted.
- **Watchdog wiring (optional):** `--check`'s failing exit → an alert channel (healthchecks.io / Uptime Kuma) if push alerting is wanted.

## Research findings (fallback options)

Full report with sources: [research-tls-renewal-2026-11-30.md](research-tls-renewal-2026-11-30.md). It is the **fallback** if the Lambda pipeline is ever retired (Caddy-replaces-nginx ranked best for a rebuild; nginx + `acme.sh` container + deploy hook is the closest swap) and the source of standing gotchas: LE killed expiry emails (Jun 2025) and OCSP (Aug 2025) → a dead man's switch is mandatory; a broken deploy hook can pause the whole ACME account; lifetimes are shrinking (LE 90d → 64d Feb 2027 → 45d Feb 2028).

## Suggested skills for next session

- **handoff-lifecycle** — when digesting this doc (sec-review exit gate applies: the script is live-impact — touches `~/projects/nginx-local/certs/` and runs sudo).
- **sec-review** — if the script grows before digestion; keep its sudo/podman surface small.

## Resume checklist

1. `cd ~/projects/nginx-local && bin/renew-tls.sh --check` — current ground truth on :443 (expected: EXPIRED until the first real deploy).
1. User trial run: `cp .env.example .env` + fill the six values → `SKIP_FETCH=1 DRY_RUN=1 bin/renew-tls.sh` (rehearsal) → then `bin/renew-tls.sh` (real run; sudo prompt at the deploy step).
1. Only after the user confirms the trial run went well: execute the **Deferred** section (AGENTS.md pointers + doc updates).
1. `git -C ~/projects/local-llm status` — the `.scratch/` handoff/INDEX updates are uncommitted; propose a commit when the user is ready (nginx-local has no git repo to commit to).
