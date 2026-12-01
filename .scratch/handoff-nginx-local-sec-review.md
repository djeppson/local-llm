# Handoff — sec-review of `nginx-local/` (config set + TLS renewal script)

**State:** active **Last updated:** 2026-11-30

## Context

- This session ran **sec-review** (on user request, **direct run** — no handoff was the target; the conversation was the record) over the `nginx-local/` config set at `nginx-local/`: `README.md`, `bin/renew-tls.sh`, `conf.d/default.conf`, `conf.d/orig.conf`, `podman-compose.yml`, `run.sh`, `.env.example`, `.gitignore`. All four areas (SE, NE, CP, SO) completed.
- **User warning honored:** `nginx-local/certs/` holds live TLS private keys and was **not scanned** (existence + gitignore status were in scope only). `nginx-local/.env` was checked by variable names only — no values read.
- Pipeline/tooling background (issuance Lambda→S3, staged bundle, trial-run status) lives in [handoff-tls-renewal.md](handoff-tls-renewal.md) — reference, don't duplicate.
- No files in `nginx-local/` were modified by this session.

## Security Review (sec-review · 2026-11-30)

Result: **ESCALATE** — 2 Critical-severity findings; affected work stopped, gather guidance first
- SE: complete
  - concern: the AWS profile credential the S3 fetch depends on is touched without stating its lifetime or how it is verified as live — scope stated, lifetime not; the only live-check signal is the generic "S3 fetch failed" die — `bin/renew-tls.sh` (header, S3-fetch step); README §"TLS Certificate Renewal"; `.env.example` — severity: **High** — CWE: (operational)
- NE: complete
  - concern: the :443 listener is opened and the README states no auth mechanism and no trust boundary at either end (untrusted client → 127.0.0.1:8080 backend) — `conf.d/default.conf` (`listen 443 ssl http2;` / `proxy_pass http://openwebui`); README "Architecture" / "Proxy Configuration" — severity: **High** — CWE: CWE-306
  - concern: a local service endpoint made reachable from the public :443 endpoint with no auth stated: `location /ollama/ { proxy_pass http://localhost:11434/; }` behind `listen 443 ssl; server_name dj7900-local...` — `conf.d/orig.conf` lines 16–18 — severity: **High** — CWE: CWE-923
- CP: complete
  - concern: unquoted command-substitution expansion in a command — `-v $(pwd)/conf.d:/etc/nginx/conf.d` and `-v $(pwd)/certs:/etc/nginx/certs:ro` — `run.sh` lines 5–6 — severity: **Critical** — CWE: CWE-78
  - concern: check-then-act on the live cert dir with no lock or atomic swap, while the README invites concurrency ("Idempotent: re-run it any time") — freshness gate (line 161) → sequential 4-file install (line 211), no `flock` anywhere — `bin/renew-tls.sh` — severity: **High** — CWE: CWE-367
- SO: complete
  - concern: an unattended/remote actor (certbot-in-Lambda → S3 → auto-install) granted standing authority over the user's AWS resources and the live trust surface, with no record of an explicit user delegation decision — README §"TLS Certificate Renewal"; `bin/renew-tls.sh` fetch→install flow — severity: **Critical** — CWE: CWE-863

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

## Advisory (High) — mitigation or user decision needed; not gating

The four High findings above (SE credential lifetime; NE open :443 endpoint; NE `/ollama/` exposure in `orig.conf`; CP no-lock renewal). Note `conf.d/orig.conf` is a pre-change reference config, not the live one (`default.conf` is live-mounted).

## Open decisions / next phases

1. ~~User guidance on the two Criticals~~ — **landed 2026-11-30** (see Decisions).
2. **SO: facts recorded** (user-stated, 2026-11-30 — see Decisions). **Deferred by user instruction:** live verification of the Lambda role scope + S3 bucket policy in a **future session** — needs a human SSO profile (mgmt account; the `ai-agent` profile cannot see it), so **prior explicit user approval** per the posture baseline. Optional, not gating: enable CloudTrail or S3 access logging for an API-level trail (CloudWatch already covers the function side).
3. CP remediation is **applied** (`run.sh` deleted 2026-11-30; README reference example added). After the SO facts land (or are explicitly waived): a **fresh, complete sec-review** — an interrupted or superseded run is never a resume point; only a complete 4-area run passes.
4. Cross-check [handoff-tls-renewal.md](handoff-tls-renewal.md) — its trial run (still pending: 3 blank AWS keys in `.env`) + staged-bundle expiry (2026-12-16) interact with the SO facts above.

## Suggested skills for next session

- **grill-me** — walk the SO delegation decision (min authority, audit trail, explicit go/no-go) one question at a time before touching anything.
- **sec-review** — re-run (complete, all 4 areas) after any remediation lands.
- **handoff-lifecycle** — at digestion: the sec-review exit gate covers what persists after removal (the `nginx-local/` tree is live-served config + key material).

## Resume checklist

1. Re-read the `## Security Review` section (findings record) and `## Decisions (2026-11-30)` (clearances + scope).
2. Next work item: **fresh, complete sec-review** (all 4 areas, over the updated tree — `run.sh` gone, README example added). The 2 Criticals are resolved; the 4 High advisories each need a mitigation-or-accept user decision during the fresh run.
3. Check [handoff-tls-renewal.md](handoff-tls-renewal.md) for pipeline state (trial run still pending; staged bundle expires **2026-12-16**).
