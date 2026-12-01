# Handoff — sec-review of `nginx-local/` (config set + TLS renewal script)

**State:** active **Last updated:** 2026-11-30

## Context

- This session ran **sec-review** (on user request, **direct run** — no handoff was the target; the conversation was the record) over the `nginx-local/` config set at `nginx-local/`: `README.md`, `bin/renew-tls.sh`, `conf.d/default.conf`, `conf.d/orig.conf`, `podman-compose.yml`, `run.sh`, `.env.example`, `.gitignore`. All four areas (SE, NE, CP, SO) completed.
- **User warning honored:** `nginx-local/certs/` holds live TLS private keys and was **not scanned** (existence + gitignore status were in scope only). `nginx-local/.env` was checked by variable names only — no values read.
- Pipeline/tooling background (issuance Lambda→S3, staged bundle, trial-run status) lives in [handoff-tls-renewal.md](handoff-tls-renewal.md) — reference, don't duplicate.
- Files changed in/around this session: `run.sh` deleted (user decision — see `## Decisions`); **`bin/renew-tls.sh` deleted by the user 2026-11-30** (retired — the actual install process is now: download the new bundle (however chosen) → copy the files into `certs/` → restart the service); `certs/pending/` removed by the user (staging no longer used); `certs/` now holds the live set (4 files, mode 644) and OWUI serves a valid cert on :443 (Let's Encrypt, notAfter **2026-12-16**, confirmed 2026-11-30 via `openssl s_client`). `nginx-local/.env` + `.env.example` **deleted** (user decision 2026-11-30 — sole consumer was the retired script; S3 staging location stays documented in the README). `nginx-local/README.md` §"TLS Certificate Renewal" rewritten to the manual process (issuer description kept; script mechanics replaced). Stale "cert expired" notes corrected in root `README.md` + `docs/openwebui.md`; `AGENTS.md` live-map line updated.

## Security Review — prior run (sec-review · 2026-11-30, run 1) — superseded by run 2

Result: **ESCALATE — cleared by user decision (2026-11-30)**; both Criticals resolved (see `## Decisions`)

- SE: complete
  - concern: the AWS profile credential the S3 fetch depends on is touched without stating its lifetime or how it is verified as live — scope stated, lifetime not; the only live-check signal is the generic "S3 fetch failed" die — `bin/renew-tls.sh` (header, S3-fetch step); README §"TLS Certificate Renewal"; `.env.example` — severity: **High** — CWE: (operational)
- NE: complete
  - concern: the :443 listener is opened and the README states no auth mechanism and no trust boundary at either end (untrusted client → 127.0.0.1:8080 backend) — `conf.d/default.conf` (`listen 443 ssl http2;` / `proxy_pass http://openwebui`); README "Architecture" / "Proxy Configuration" — severity: **High** — CWE: CWE-306
  - concern: a local service endpoint made reachable from the public :443 endpoint with no auth stated: `location /ollama/ { proxy_pass http://localhost:11434/; }` behind `listen 443 ssl; server_name dj7900-local...` — `conf.d/orig.conf` lines 16–18 — severity: **High** — CWE: CWE-923
- CP: complete
  - concern: unquoted command-substitution expansion in a command — `-v $(pwd)/conf.d:/etc/nginx/conf.d` and `-v $(pwd)/certs:/etc/nginx/certs:ro` — `run.sh` lines 5–6 — severity: **Critical** — CWE: CWE-78 — **cleared: `run.sh` retired/deleted; quoted reference example in README**
  - concern: check-then-act on the live cert dir with no lock or atomic swap, while the README invites concurrency ("Idempotent: re-run it any time") — freshness gate (line 161) → sequential 4-file install (line 211), no `flock` anywhere — `bin/renew-tls.sh` — severity: **High** — CWE: CWE-367
- SO: complete
  - concern: an unattended/remote actor (certbot-in-Lambda → S3 → auto-install) granted standing authority over the user's AWS resources and the live trust surface, with no record of an explicit user delegation decision — README §"TLS Certificate Renewal"; `bin/renew-tls.sh` fetch→install flow — severity: **Critical** — CWE: CWE-863 — **cleared: delegation recorded (issuance + S3 staging only, install always manual)**

## Security Review (sec-review · 2026-11-30, run 2 — fresh, complete, over the remediated tree)

Result: **ESCALATE — cleared by user decision (2026-11-30)** — SE ×2 cleared by retirement of `bin/renew-tls.sh` (user decision, same day); SO cleared per the delegation on record. **The tree changed after this run** (`bin/renew-tls.sh` deleted) → a fresh, complete run (run 3) over the post-change tree is the valid closing run.

- SE: complete
  - concern: `renew-tls.sh` copies the live private key into accumulating backup dirs — `BAK="$(dirname "$DST")/certs-bak-$(date +%Y%m%d-%H%M%S)"; cp -a "$DST" "$BAK"` — which it never removes, leaving secret files in persistent, readable host state — `bin/renew-tls.sh` §5 "back up the current live certs" — severity: **Critical** — CWE: CWE-532 — **cleared: material deleted by user decision 2026-11-30 (script retired)**
  - concern: the fetched `privkey.pem` lands world-readable (S3 sync's default umask) before the post-fetch `chmod 700`/`chmod 600` tighten it — `bin/renew-tls.sh` fetch step — severity: **Critical** — CWE: CWE-532 — **cleared: material deleted by user decision 2026-11-30 (script retired)**
- NE: complete
  - concern: a listener is opened without stating its auth and the trust boundary at both ends — `conf.d/default.conf` (`listen 443 ssl`, `server_name dj7900-local…`); README "Architecture" (binds 443/80, no auth stated) — severity: **High** — CWE: CWE-306
  - concern: a credential-bearing endpoint made reachable from a lower-trust position — README "Currently this hosts Open WebUI at the root of the hostname" + `location /api/ { proxy_pass http://openwebui; }` published on the public domain — severity: **High** — CWE: CWE-923
  - concern: a port published without auth — `conf.d/orig.conf` `location /ollama/ { proxy_pass http://localhost:11434/; }` under `listen 443 ssl` (pre-change reference config, not live) — severity: **High** — CWE: CWE-923
- CP: complete — no findings (run 1's CWE-78 Critical no longer fires — `run.sh` retired; run 1's CWE-367 High did not re-fire in this run, and is moot with the script retired)
- SO: complete
  - concern: an unattended/remote actor (certbot-in-Lambda → S3, DynamoDB TTL trigger) granted authority to act on the user's behalf — README §"TLS Certificate Renewal" (line 50) — severity: **Critical** — CWE: CWE-863 — **cleared: delegation decision on record (2026-11-30, see `## Decisions`) — issuance + S3 staging only; install manual**

## Escalation guidance (next step is a decision, not a fix)

Per the area skills' Guidance sections — **standing position is deny until the user decides**:

- **CP Critical (CWE-78, OWASP ASI05 — RCE class):** prefer language-native invocation (quoting, parameterized APIs); any dynamic-input path named at the decision site. This class **must not be mitigated by documentation alone**. Decision needed: does `run.sh` stay as a runbook snippet, or is it retired/rewritten before any further change.
- **SO Critical (CWE-863, OWASP ASI03, AISVS C9.5):** name the **minimum authority** the unattended Lambda→S3→auto-install chain actually needs, the **audit trail** for its actions, and the user's **explicit delegation decision** for this standing authority.

## Decisions (2026-11-30, user)

- **SO — `ESCALATE — cleared by user decision`.** Delegation granted, explicitly scoped: the unattended standing authority covers **issuance + staging only** (certbot-in-Lambda, DNS-01 via Route 53, LE; expiry-triggered via a DynamoDB TTL record; deterministic — no agentic logic). **Install/deploy is always manual and user-triggered** (`bin/renew-tls.sh`, sudo prompt at the deploy step) — the user is fine with that and it is the "logical last step".
  - **Minimum-authority + audit facts (user-stated, 2026-11-30; route agreed: describe now, verify later):**
    - **Trigger surface:** DynamoDB TTL expiry (deterministic) **plus** human invoke via the user's SSO role (manual re-issue). No other known paths (user-stated).
    - **S3:** the Lambda writes the bundle prefix; the user reads. Scoped, no wildcards (user-stated; live verification deferred).
    - **Lambda role:** the Lambda issues certs for **a number of the user's personal domains** — the standing authority is **multi-domain**, not just `dj7900-local` (delegation covers this as stated). Role "pretty well locked down" (user-stated) — **live verification deferred to a future session per user instruction (2026-11-30), not now**; verify priorities: role scope, then bucket policy.
    - **Audit trail:** CloudWatch logs only (every Lambda invocation + certbot output). No CloudTrail / S3 access logging (user-stated). A central API-level trail (CloudTrail or S3 access logs) is an open optional enhancement — not gating.
- **CP — `ESCALATE — cleared by user decision`.** `run.sh` was the user's personal reference (how to use podman). Decision: **retire the script** — file deleted. The invocation is preserved as a reference example in `nginx-local/README.md` (§ "Running the container directly (reference)") in **quoted form** (`"$PWD"`) with a note that the unquoted original was the CWE-78 finding — the vulnerable pattern is not re-embedded in tracked docs. The systemd unit + `podman-compose.yml` remain the single deployment path.
- **SE — `ESCALATE — cleared by user decision (2026-11-30)`.** Both run-2 SE Criticals (CWE-532) were anchored entirely in `bin/renew-tls.sh`, which the user retired the same day (actual install process is now manual: download bundle → copy into `certs/` → restart service). The material carrying the findings no longer exists in the tree. **Open fact:** whether any `certs-bak-*` backup dirs exist on disk is unverified (verification command interrupted; the script's backup step was never cleaned up by design) — if the script never completed a run, none exist.
- **`.env` pair — `ESCALATE — cleared by user decision (retirement, 2026-11-30)`.** `nginx-local/.env` + `.env.example` existed solely to configure the retired script; **both deleted** (user chose "retire both"). The S3 staging location remains documented in `nginx-local/README.md` (issuer pipeline **still live** — user confirmed 2026-11-30 that the Lambda→S3→TTL pipeline is still the cert source). The `nginx-local/.env` + `certs-bak-*/` gitignore rules are **deliberately kept** as cheap safety nets (prevent any future `.env` or key-backup dir from being tracked).

## Advisory (High) — mitigation or user decision needed; not gating

Open per run 2 (mitigate-or-accept walk pending): **NE ×3** — open :443 listener with no auth stated (CWE-306, `conf.d/default.conf` + README); credential-bearing Open WebUI `/api/` on the public endpoint (CWE-923); `/ollama/` exposure in `orig.conf` (CWE-923 — pre-change reference config, not live; `default.conf` is live-mounted). Run 1's CP CWE-367 (no-lock renewal) did not re-fire in run 2 and is moot with the script retired; run 1's SE High (credential lifetime) did not re-fire in run 2 (material deleted — run 3 evaluates the rewritten README, which no longer describes any host-side fetch path or `.env`).

## Open decisions / next phases

1. ~~User guidance on the two Criticals~~ — **landed 2026-11-30** (see Decisions).
1. **SO: facts recorded** (user-stated, 2026-11-30 — see Decisions). **Deferred by user instruction:** live verification of the Lambda role scope + S3 bucket policy in a **future session** — needs a human SSO profile (mgmt account; the `ai-agent` profile cannot see it), so **prior explicit user approval** per the posture baseline. Optional, not gating: enable CloudTrail or S3 access logging for an API-level trail (CloudWatch already covers the function side).
1. Run 2 completed 2026-11-30 (see `## Security Review` above). The tree changed since (`bin/renew-tls.sh` + `.env` pair deleted; README rewritten to the manual flow) → a **fresh, complete run (run 3) over the post-change tree** is the valid closing run. **Before run 3:** the README/`.env` update described above is done — launch run 3 **after this batch is committed** so the run binds to a committed tree. Expect `ESCALATE — cleared` (the SO item re-fires while the unattended issuer is documented; the delegation is on record) — a plain `PASS` is unreachable while that material stands.
1. Cross-check [handoff-tls-renewal.md](handoff-tls-renewal.md) — its trial run is now **moot** (user deployed manually 2026-11-30; OWUI serving a valid cert; `certs/pending/` removed). **Confirmed 2026-11-30:** the live :443 cert is Let's Encrypt, notAfter **2026-12-16 04:31 UTC** — it is the staged bundle. **Digest decision pending:** the handoff is now largely stale (script, `.env` keys, expired-cert narrative all moot); removal is gated by the sec-review exit gate per the lifecycle skill.

## Suggested skills for next session

- **grill-me** — walk the SO delegation decision (min authority, audit trail, explicit go/no-go) one question at a time before touching anything.
- **sec-review** — re-run (complete, all 4 areas) after any remediation lands.
- **handoff-lifecycle** — at digestion: the sec-review exit gate covers what persists after removal (the `nginx-local/` tree is live-served config + key material).

## Resume checklist

1. Re-read the `## Security Review` section (findings record) and `## Decisions (2026-11-30)` (clearances + scope).
1. Next work items: **run 3** (all 4 areas, over the post-change tree — launch after the current uncommitted batch is committed) → walk the **NE High advisories (3)** one at a time for mitigate-or-accept. Expect run 3's result to read `ESCALATE — cleared` (the SO item re-fires as long as the unattended issuer is documented; the delegation is on record) — a plain `PASS` is unreachable while that material stands.
1. Check [handoff-tls-renewal.md](handoff-tls-renewal.md) for pipeline state (trial run still pending; staged bundle expires **2026-12-16**).
