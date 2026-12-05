# Handoff: OpenCode in a Podman Container

**Created:** 2026-12-03 · **State:** **active — cutover pending.** P0 complete (image built + accepted), P1 agent-side prep complete (compose service + env file + AWS carve-out). Remaining: user-executed cutover steps ③–⑧ (runbook below), then P2/P3/P4.

> Slimmed 2026-12-05: digested phases compressed to "Digested phases" below; the full research narrative (environment map, client/server architecture, isolation-model survey, OpenSandbox evaluation, recon logs) lives in this file's git history.

## Goal

Run OpenCode itself in a podman container as part of the `local-llm` compose stack, so that agent access to the host filesystem is controlled **exclusively through directory mounts** (no `~/.aws`, no `~/.ssh`, no accidental/malicious read of host secrets), and the agent platform becomes one managed unit ("a real platform, not a collection of tools"). Secondary benefit: portability/architectural consistency (agent runs the same way the stack does).

## Decisions

- **Q1 — Zed is orphaned for phase 1.** The containerized `opencode serve` platform service is the target; Zed keeps its host-native ACP binaries as a known gap. Zed integration (stdio wrapper piping `podman run` into ACP, or Zed pointed at the containerized service) is a **later phase** — keep in mind it partially undoes the isolation story while it exists. — *Rationale: User confirmed 2026-12-03.*
- **Q4 — The agent never touches the container runtime.** No podman socket, no podman/nerdctl tools in the agent container — mounting the socket is a full runtime pass and would let the agent escape its own boundary (`podman run -v ~:/host:ro`). Standing rule: the agent may edit compose/repo files; **applying and verifying runtime changes (restarts, `podman ps`, endpoint checks) is human-executed** — the agent yields exact commands, the user runs them. "The platform manages the agent, never the reverse." Rejected alternatives: socket + policy firewall (option 2), bespoke operator daemon (option 3) — over-engineered for phase 1; revisit if verification round-trips become a real pain. — *Rationale: User chose option 1 (2026-12-03, answer "1").*
- **Q3 — Per-repo mounts, not `~/projects` wholesale.** Phase 1 initial set: `local-llm`, `critter`, `ia` (all RW at `~/projects/<repo>`). Adding a repo = one compose edit (deliberate cost the user accepted). The in-repo-secret residual now applies only to these 3 repos. Config dir (`local-llm/opencode/`) and state (`~/.local/share/opencode`) still mounted as planned. — *Rationale: User chose per-repo selectivity 2026-12-03 over the simpler whole-projects boundary.*
- **Q2 — Agent-specific credential paths, mounted surgically. Phase 1 = AWS `ai-agent` profile only.** Credential store is a carved-out artifact in a **non-repo location** (user-proposed: `~/.aws/opencode/credentials`), mounted read-only into the container at standard paths. SSH and other credentials (`.hf-cli`, `.gnupg`, `.netrc`) are follow-on phases, each with its own provisioning task — do not provision blind. — *Rationale: User confirmed 2026-12-03: rejects in-repo store ("trusting .gitignore alone" is not good enough); rejects "no AWS" as too restrictive; wants agent-specific paths he controls via mounts.*
- **Q5 — Image = derive from official `ghcr.io/anomalyco/opencode:2.4.x`** (Alpine/musl; entrypoint `opencode`, so compose passes `serve …` as command). Layer tooling via `apk add` (git, bash, python3, py3-pip, aws-cli, build-base, musl-dev) + rust via rustup (musl toolchain) + `pip install mdformat yamllint`. Pin an explicit 2.x tag — **never `latest`** (stale V1 1.19.6). Guardrail: acceptance build in-image before any cutover. — *Rationale: User confirmed 2026-12-04 ("yes, derive"). Musl recon: critter pure-Rust; ia only `ring` (official musl support, needs C compiler).*
- **Q6 — Egress: no dedicated control in phase 1.** Practical scope = **host networking** (see Net decision), i.e. same egress surface as today's host agent — no regression. No egress proxy/sidecar; documented upgrade path = forward-proxy allowlist (`HTTPS_PROXY`, which OpenCode's docs support). User context: the *strong* controls (egress policy, credential injection, sandbox lifecycle) are intended for his **unattended agents built on the Hydro Infinity runtime (`ia` project, Rust, AWS-donated)** — deliberately *not* duplicated in the attended engineering context. — *Rationale: User confirmed 2026-12-04 ("no need for a strong egress control now"; attended vs unattended split).*
- **Q7 — Scratch = container-private `/tmp` as tmpfs** (compose `tmpfs: /tmp`). This *is* the containerization motivation (user: agents need their own scratch that "cannot conflict and could not be used to distract or leak data"). Wiped on restart, zero host trace; Rust `target/` dirs live in the repo mounts so no durable scratch needed in phase 1. Durable scratch dir = explicit follow-on only if a need appears. Invert `external_directory` to deny-by-default in container config. — *Rationale: User confirmed 2026-12-04 (motivation restated).*
- **Q8 — State = bind-mount host `~/.local/share/opencode` at `/root/.local/share/opencode`; container service is the SINGLE WRITER.** Session continuity preserved (227M sqlite store comes with it); host TUI sees same history via `--server`. Host service must be **stopped before cutover** (no dual-writer on one sqlite file — no dual-run on shared state). Verify sqlite+WAL on rootless bind mount in P1 smoke test. — *Rationale: User confirmed 2026-12-04 (A).*
- **Net — `network_mode: host`** (precedent: `open-webui`). Forced by Ollama (`127.0.0.1:11434`) + SearXNG (`127.0.0.1:8411`) loopback bindings — a bridge container can't reach them without reconfiguring live services. Named trade-off: egress = host scope (identical to today's host agent; no regression); proxy upgrade path works under either mode. **Bind decision (2026-12-04, user):** `serve --hostname 127.0.0.1 --port 4096` — loopback-only, not `0.0.0.0`; service reachable from host clients (TUI, host browser, `pair`) only; not LAN-reachable. — *Rationale: User confirmed 2026-12-04 (net: "yes"; bind: "prefer loopback if we can").*
- **Cfg — Config = repo's `opencode/` dir mounted RW at `/root/.config/opencode`** (same surface as host; runtime state files land in-dir, already gitignored — existing blessed pattern). Auth: **`OPENCODE_PASSWORD` from a gitignored env file** (`core-config/.env` precedent) — deterministic client auth, no `service.json` race on cutover. Stated assumption: agent could loosen its *own* allowlist via RW config — same as today; git diff is the review gate. — *Rationale: User confirmed 2026-12-04 ("A").*

## Known residual (accepted, not a blocker)

- **Repo-local gitignored secrets** (e.g. `core-config/.env`, `nginx-local/certs/`, `.env`) live *inside* `~/projects` and will be agent-visible if `~/projects` is the mount boundary — same exposure as today's host agent. Accept for phase 1; per-repo mounts or exclusion overlays are the later lever if it matters.
- Agent credential store is a **carved-out artifact, never a view into the human's live files** (`~/.aws/credentials` contains human SSO sessions; `~/.ssh` personal keys). Human and agent credentials never share a file.

## Digested phases (records)

- **P0 — image build + acceptance (2026-12-05, complete):** `agent-image/{Dockerfile,build.sh,acceptance.sh}` committed (`6dacaf5`, `1624d3d`). Base pinned **2.4.4**; ghcr shows 2.4.5 as the latest 2.x — bump = one-line `OPENCODE_VERSION` edit + rebuild + acceptance; `latest` remains banned (stale V1 1.19.6). Build 100% cache-hit (image ID `3a81378cda4a` — the committed Dockerfile reproduces the pre-existing local build byte-for-byte at the layer level); acceptance all gates PASS (gate 0 tooling, critter + ia build/test in-image, `static-pie linked` musl binaries, both host trees clean post-run). In-image rustup default host triple is `x86_64-unknown-linux-musl` and the **only** installed target — plain `cargo build` can only yield musl statics (neither repo carries a `.cargo/config.toml`). Host user `jeppson` = uid **1000** (rootless mapping: container root ↔ host uid 1000, same pattern as the ollama store — no ownership dance needed).
- **P1 agent prep (2026-12-05, complete):** compose `opencode` service written + `podman-compose config`-validated (commit `a013f54`); `opencode/.env` = 64-hex `OPENCODE_PASSWORD` (`openssl rand`, chmod 600, gitignored via root `.env` pattern — secret deliberately not echoed anywhere in the repo); AWS `ai-agent` credential carve-out to `~/.aws/opencode/credentials` **done, user-executed + user-confirmed** (in-container verification rides smoke step ⑧). Extraction precedent, reusable for the P4 credential phases: `awk '/^\[/{insec=($0=="[ai-agent]")} insec' ~/.aws/credentials > ~/.aws/opencode/credentials && chmod 600 …`; verification mechanism = `AWS_SHARED_CREDENTIALS_FILE=… aws sts get-caller-identity --profile ai-agent` (`--credentials-file` is **not** a CLI 2.x flag — verified 2026-12-05). `external_directory` invert-to-deny **deferred to cutover** (user decision; cutover step ⑥).
- **Design-fork research (2026-12-03/04):** all forks closed (Q1–Q8, Net, Cfg — list above). Isolation-model survey conclusion: OpenCode's own model is **in-process policy only, no OS sandbox** — the container + mounts *is* the isolation unit (vendor-blessed pattern: official Docker image + `serve`). OpenSandbox evaluated + rejected (control plane with Docker-daemon authority, disposable-many lifecycle model — wrong fit for one long-lived stateful sandbox); borrowed ideas recorded in Q6/Net. Full narrative: git history of this file.

## Live unknowns (resolve during/after cutover)

- **Host-service spawn trigger unidentified** — `opencode serve --service` runs as a lone process (PPid=1, self-daemonized); no autostart entry or unit found that spawns it. Until P3 proves otherwise, cutover must assume it can reappear — a respawn during cutover = the CP-1 dual-writer race on the sqlite store.
- **Client auth + version skew** — host client 2.4.2 (Arch package) vs container server 2.4.4 (same 2.4.x series); how the TUI authenticates to the containerized service (`opencode --server` + `OPENCODE_PASSWORD`) is empirical — gate = smoke test ⑧.
- **yamllint absent from host PATH** — the repo's YAML gate can't run on the host until installed (cutover step ③; it exists in-image).
- **No `git fetch`/`pull` from the container** — all three repos' remotes are `git@github.com` SSH and `~/.ssh` is excluded by design (Q4). Human fetches on the host; agent works the local tree until the P4 deploy-key phase.

## Cutover runbook (user-executed — Q4 standing rule: the agent proposes, the user applies)

1. ① build image (`agent-image/build.sh`) + `acceptance.sh` — **DONE 2026-12-05** (see Digested phases)
2. ② AWS carve-out to `~/.aws/opencode/credentials` — **DONE 2026-12-05** (user-executed; in-container verification rides ⑧)
3. ③ optional: install yamllint on the host (`pip install --break-system-packages yamllint`) so the repo YAML gate can run
4. ④ back up the state dir (`~/.local/share/opencode` — at minimum `opencode.db` + WAL) to a dated copy **outside** the state dir
5. ⑤ stop the host service (`opencode serve --service`) — ends any sessions it serves; cut over at a natural break
6. ⑥ apply the `external_directory` invert (`opencode/opencode.json`: `*` rule ask→deny; `/tmp` + `/tmp/**` allows stay) — **live config**: hot-reloads into every session on this machine; blast radius = all sessions hard-deny access outside workspace + /tmp (the Q7 posture arrives with the container taking over)
7. ⑦ `podman-compose up -d`
8. ⑧ smoke test — host TUI `opencode --server` first (exercises auth, session continuity on rootless bind — verify sqlite+WAL, skills, shell tooling, webfetch, `/tmp` scratch), then browser `pair` + opencode-pty; in-container: `aws sts get-caller-identity --profile ai-agent` (sec-review SE-2 — creds sit at the standard path in-container; add `--region us-west-2` if the carved-out profile lacks one)

**Rollback if smoke fails:** stop container → restore backup over the state dir → restart host service.

## Next steps

1. **Cutover ③–⑧** — user-executed (runbook above). Ends the hosting session by design.
2. **P2:** client rewiring (TUI `opencode --server`; browser via `serve` web UI / `pair`) + shell-allowlist adjustments for container tooling.
3. **P3:** verify the host service's retirement is durable — find and disable its spawn trigger so it cannot reappear (e.g. after reboot) and re-take the single-writer slot; keep the Arch package as thin client (opencode-pty daemons depend on the host binary).
4. **P4 (deferred, tracked):** Zed ACP integration or documented gap; SSH read-only deploy keys per repo (enables fetch; consistent with the existing `git push` deny); other credentials (`.hf-cli`, `.gnupg`, `.netrc`); egress proxy upgrade if the threat model hardens. The user's unattended-agent platform (Hydro Infinity / `ia`) is where the strong controls live — do not duplicate here.

## Security Review (sec-review · 2026-12-04)

Result: PASS (2026-12-04) — complete run, no Critical-severity findings; 6 advisory High findings recorded below

- SE: complete
  - concern: long-lived static AWS `ai-agent` credential mounted where a scoped, session-bound credential would do — Decisions Q2 / P1 — severity: High — CWE: CWE-522
  - concern: P1 smoke test has no step verifying the mounted credential as live (scope/lifetime unstated) — Decisions Q2 / P1 — severity: High — CWE: (operational)
- NE: complete
  - concern: `serve --hostname 0.0.0.0 --port 4096` + `network_mode: host` reachable from every host interface (LAN); plan names host TUI/browser as only intended clients, no boundary statement or mitigation for other reachers — Decisions Net/Cfg, P1 — severity: High — CWE: CWE-306
- CP: complete
  - concern: dual-writer race window on the shared sqlite store — container writer starts in P1, host service retirement deferred to P3; Q8 requires stop-before-cutover but the phase order doesn't enforce it — Decisions Q8, P1/P3 — severity: High — CWE: CWE-367
  - concern: cutover of the only durable state (shared sqlite session store) + client wiring with no backup, verify, or rollback step written down in the same phase — Decisions Q8, P3 — severity: High — CWE: (operational)
- SO: complete
  - concern: agent can modify its own permission config (`opencode.json` shell allowlist, `external_directory`) via RW config mount; gate is post-hoc git diff, not an explicit in-phase user decision — Decisions Cfg, P1 — severity: High — CWE: (operational)

Addressed in plan (2026-12-04, per user): SE-2 (credential smoke step added to P1), NE-1 (bind now `127.0.0.1` loopback-only — Net decision), CP-1 (cutover order: stop host service before container start, moved into P1), CP-2 (backup + rollback procedure in P1). Standing/accepted trade-offs, recorded for the record: SE-1 (static `ai-agent` credential — pre-existing user decision; session-bound credential is the possible end-state), SO-1 (RW self-config gate = git diff, named assumption in Cfg decision).