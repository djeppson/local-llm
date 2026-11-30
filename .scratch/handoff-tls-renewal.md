# Handoff — TLS cert deployment + renewal automation (dj7900-local)

**State:** active **Last updated:** 2026-11-30

## Context

- Open WebUI (`:8080`, rootless podman, host network) is fronted by a **nginx container** (`nginx-local`, system service `nginx-local`) that terminates TLS on `:443`. Live certs in `~/projects/local-llm/nginx-local/certs/` (certbot 4-file layout); vhost config `~/projects/local-llm/nginx-local/conf.d/default.conf` (hardcodes `dj7900-local.darrenjeppson.com`).
- **The renewal tooling lives in the nginx-local repo, not this one** (relocated 2026-11-30 — see below): `~/projects/local-llm/nginx-local/bin/renew-tls.sh` + `.env.example` + the README "TLS Certificate Renewal" section (setup + running instructions live there — don't duplicate them here).
- **Verified 2026-11-30: the live-served cert on `:443` has been EXPIRED since 2026-08-02 (120 days).** Staged bundle (moved out of `~/Downloads` into `nginx-local/certs/pending/dj7900-local/` during the pending/ layout change) is valid → **2026-12-16**.
- **User framing:** "no real urgency — still a prototype. I don't want you to *fix* it — build me the process/script so I can do this (now and on an ongoing basis)." Credentials: **user sorts the AWS side; the script parameterizes `AWS_PROFILE`** and never creates/stores keys.
- **Issuance pipeline (AWS-side, already automated):** certbot in a **Lambda** (DNS-01 via Route 53) → bundles to **S3** (`certbot-{mgmt}-us-east-1/dj7900-local.darrenjeppson.com/`) + a **DynamoDB** TTL record whose deletion triggers re-issuance. The script is the manual half (S3 download → validate → install → restart), now automated.
- **DNS reality (verified 2026-11-30):** the public record points at the LAN IP (192.168.7.79) — **DNS-01 is the only viable challenge for this domain**, which is what the Lambda does. Host binds `:80` (image default site, 301).

## Relocation (2026-11-30)

- `bin/renew-tls.sh` and `.env.example` **moved out of local-llm into `~/projects/local-llm/nginx-local`** (user: the TLS renewal process is nginx-specific). local-llm's `bin/` removed; both files had been untracked there. **nginx-local is NOT a git repo** (has a `.gitignore`, no `.git`) — "uncommitted" doesn't apply there; the script is currently tracked by nothing.
- Script header no longer points at this repo's disposable `.scratch/handoff-tls-renewal.md`; it points at the nginx-local README. **No code changes were needed for the move:** `ENV_FILE` resolves to `<script>/../.env`, so the root `.env.example` + `bin/` layout carries over as-is.
- **Same directory is now a subdirectory of this repo (see Relocation II below).**
- nginx-local `.gitignore` now covers `.env` and `certs-bak-*/` (the script's backup dirs) alongside the pre-existing `certs/` — correct-by-default if that repo is ever `git init`ed.
- nginx-local `README.md` gained the **"TLS Certificate Renewal"** section: what the script does, one-time setup (`cp .env.example .env` + the four AWS keys), running (rehearsal / real run / `--check`), scheduling note.
- **Verified post-move (all read-only):** `bash -n` OK; `--check` reports the live 120-day-expired cert (exit 1); bare run refuses naming all required keys.
- Pre-move testing carried over with the file: `--check` works with no `.env` at all; dotenv loader semantics (comments, quotes, env-override, `ENV_FILE=` location override) all verified against the real bundle on 2026-11-30.

## Relocation II — into local-llm (2026-11-30, same day)

User realized `~/projects/nginx-local` had never become a git repo and wanted it managed here. **Physically moved to `local-llm/nginx-local/`** (grilled and agreed: physical move, top-level dir, tree intact so relative compose binds and the script's `../.env` logic carry over; old path deleted). Scope decided by user: reorg + path fixes + AGENTS.md live-map entry land now; expired-cert narrative refreshes stay gated on the trial run.

- `.gitignore`: local-llm gained **path-scoped** rules (`nginx-local/certs/`, `nginx-local/certs-bak-*/`, `nginx-local/.env`) BEFORE the tree landed — `privkey.pem` is live key material and the repo pushes to GitHub (private repo per user). Nested `nginx-local/.gitignore` kept as defense-in-depth. Verified: `git check-ignore` fires on `certs/privkey.pem` and `.env`.
- **Systemd cutover is USER-applied** (agent has no sudo password; user is present at terminal): replace `/etc/systemd/system/nginx-local.service` with the single-anchor form — ONE absolute path (`WorkingDirectory=/home/jeppson/projects/local-llm/nginx-local`), `ExecStart`/`ExecStop` use `-f ./podman-compose.yml` resolved against that CWD (relative binds in the compose file resolve against the compose file's dir, unaffected). User explicitly preferred this over `sed`-ing the path into all 3 spots: fewer update points on future moves, and the one absolute path is "labeled" as the working directory. Then `daemon-reload` + `restart nginx-local`. Window between file move and unit fix is benign while the container runs (bind mounts follow the inode); a reboot in the window would leave `:443` down. Restart blips only the nginx container — **Ollama and OpenCode verified unaffected** (Ollama is host-native on `:11434`; OpenCode providers are Ollama-direct/cloud). **APPLIED + VERIFIED by user 2026-11-30 20:48:** `active`, `nginx-local` Up, `:443` → HTTP/2 200 (still serving the expired cert — expected); `systemctl cat` confirms the single-anchor unit.
- Path fixes: `.env.example` (`NGINX_LOCAL_CERTS_DIR` — was the old path, would have pointed the trial run at a dead dir; later removed entirely by the pending/ layout change), `nginx-local/README.md` (`cd` lines ×2, cert-dir table row, and the `../local-llm/` sibling link — now `../README.md`), `docs/openwebui.md` (4 refs), `local-llm/AGENTS.md` (live-map + where-things-live entries). `bin/renew-tls.sh` verified to contain no hardcoded paths.
- Local-llm git status had **pre-existing unrelated changes** (`docs/ollama.md`, `telemetry/README.md`, `telemetry/usage-2026-11-30.md`) — NOT part of the reorg commit; add explicit paths only.

## Staging layout — `certs/pending/` (2026-11-30, same day; user-approved)

User's concern: staging keys in `~/Downloads` = "downloading and forgetting about these sensitive files." Decision (grilled): **live cert stays flat in `certs/`** (bind, config, and file layout all unchanged — no `active/` split), and S3 bundles stage in **`certs/pending/`** which the script **wipes whole after every completed run** (success path AND the "not newer than live" path; NOT on `DRY_RUN` or a failed run, where inspection may be wanted). Consequences:

- `.env` contract **6 → 4 keys**: `STAGING_DIR` + `NGINX_LOCAL_CERTS_DIR` deleted from `.env.example` and the user's `.env`; the script now derives `CERTS_DIR`/`PENDING_DIR` from `SCRIPT_DIR` (fixed local layout = not config, consistent with the script's "constants describe the fixed setup" principle). The open `~`-expansion question dissolved — there are no local paths in config at all.
- Script changes: 4-key required list, fetch/`find`/`die` targets → `$PENDING_DIR`, new `chmod 700 pending/ + 600 privkey` tighten step after fetch, two whole-dir `rm -rf "$PENDING_DIR"` cleanup call-sites, header docs (four values, `SKIP_FETCH` wording, `ENV_FILE` default wording). `bash -n` clean.
- `nginx-local/README.md`: four-key table + "local paths are not config" line; `.env.example`: two keys + dir comment removed; `nginx-local/.gitignore` unchanged (`certs/` already covers `pending/` — `git check-ignore` verified).
- **Rehearsal passed (2026-11-30, agent-run with dummy `ENV_FILE` since user's AWS keys are still blank):** `SKIP_FETCH=1 DRY_RUN=1` → picked `certs/pending/dj7900-local` (notAfter Dec 16 2026), detected live in flat `certs/` (expired Aug 2), validated, stopped before install; permissions tightened as designed. `~/Downloads/dj7900-local` moved in and is now empty (user may delete the empty dir). **Still not exercised:** the real S3 fetch (needs the user's 3 blank `.env` keys) and the real deploy (sudo).

The user explicitly held these back: *"I do not want to execute the handoff updates immediately — I will trial run the process before that happens."* None of this has been done:

1. **nginx-local repo-local `AGENTS.md`** (new file — none exists there): nudge that TLS renewal lives in this repo (`bin/renew-tls.sh`), `.env` is required and never committed, `certs/` is the live-mounted surface, and `sudo systemctl restart nginx-local` is live-impact. Keep it short and map-style (local-llm's `AGENTS.md` is the pattern).

## Deferred by user (2026-11-30) — do only AFTER the user trial-runs the relocated script

The user explicitly held these back: *"I do not want to execute the handoff updates immediately — I will trial run the process before that happens."* None of this has been done. (Partially superseded by Relocation II — see notes per item.)

1. **nginx-local repo-local `AGENTS.md`** (new file — none exists there): nudge that TLS renewal lives in this repo (`bin/renew-tls.sh`), `.env` is required and never committed, `certs/` is the live-mounted surface, and `sudo systemctl restart nginx-local` is live-impact. Keep it short and map-style (local-llm's `AGENTS.md` is the pattern). **Post-reorg status: handled by the live-map entry in local-llm's AGENTS.md instead — a nested AGENTS.md was skipped (uncertain whether OpenCode loads nested files; the root map covers it).**
1. **local-llm `AGENTS.md`** (repo-local, exists): add a pointer that `:443`/TLS renewal tooling lives in the **external** `~/projects/local-llm/nginx-local` repo — otherwise diagnose-from-docs sessions dead-end at the `nginx-local.service` symlink entry. **Post-reorg status: DONE in Relocation II (live-map entry; wording updated from "external repo" to an in-repo directory).**
1. **Global `opencode/AGENTS.md`** — likely **not needed** (nginx-local is machine-specific and already mapped by local-llm's repo-local file). Only raise with the user if they want cross-repo awareness; edits there require explicit user confirmation per that file's own caution.
1. **Doc updates — only once the new cert is actually live** (both statements are still TRUE today, so don't pre-empt):
   - local-llm `README.md` (~line 52) expired-cert warning — refresh + point at nginx-local for renewal.
   - `docs/openwebui.md` Gotchas (~line 101) expired-cert note — same treatment.

## Open decisions

- **User trial run** (gates the whole Deferred section): `.env` already exists in `nginx-local/` with `S3_PREFIX` set — user fills the **three blank AWS keys** (`S3_BUCKET`, `AWS_REGION`, `AWS_PROFILE`; local paths are no longer config), then `cd local-llm/nginx-local && bin/renew-tls.sh` (real run; sudo prompt at the deploy step). Systemd cutover (Relocation II) and the pending/ layout are both **APPLIED/VERIFIED**; agent-side `SKIP_FETCH=1 DRY_RUN=1` rehearsal already passed (see staging-layout section).
- ⚠️ **Staged bundle expires 2026-12-16** — if S3 holds nothing newer, deploying it burns the last 16 days of a 90-day cycle; a fresh re-issuance (delete the DynamoDB TTL record / invoke the Lambda, AWS side) should follow so the next cycle starts clean.
- **Scheduling:** deliberately deferred — the script is idempotent and `--check` is cron-ready; a systemd timer is a one-liner whenever wanted.
- **Watchdog wiring (optional):** `--check`'s failing exit → an alert channel (healthchecks.io / Uptime Kuma) if push alerting is wanted.

## Research findings (fallback options)

Full report with sources: [research-tls-renewal-2026-11-30.md](research-tls-renewal-2026-11-30.md). It is the **fallback** if the Lambda pipeline is ever retired (Caddy-replaces-nginx ranked best for a rebuild; nginx + `acme.sh` container + deploy hook is the closest swap) and the source of standing gotchas: LE killed expiry emails (Jun 2025) and OCSP (Aug 2025) → a dead man's switch is mandatory; a broken deploy hook can pause the whole ACME account; lifetimes are shrinking (LE 90d → 64d Feb 2027 → 45d Feb 2028).

## Suggested skills for next session

- **handoff-lifecycle** — when digesting this doc (sec-review exit gate applies: the script is live-impact — touches `~/projects/local-llm/nginx-local/certs/` and runs sudo).
- **sec-review** — if the script grows before digestion; keep its sudo/podman surface small.

## Resume checklist

1. `cd ~/projects/local-llm/nginx-local && bin/renew-tls.sh --check` — current ground truth on :443 (expected: EXPIRED until the first real deploy).
1. User trial run: fill the 3 blank AWS keys in `nginx-local/.env` → `bin/renew-tls.sh` (real run; sudo prompt at the deploy step; script wipes `certs/pending/` on success).
1. Only after the user confirms the trial run went well: execute the **Deferred** section (AGENTS.md pointers + doc updates).
1. `git -C ~/projects/local-llm status` — the reorg changes are staged-ready; propose a commit when the user is ready (nginx-local is now tracked by this repo — no separate commit needed).
