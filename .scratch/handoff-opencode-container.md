# Handoff: OpenCode in a Podman Container

**Created:** 2026-12-03 · **State:** grilling in progress (Q1–Q4 resolved; **container direction confirmed by user 2026-12-03** after lockdown-alternatives spectrum; open: scratch/tmp strategy, tooling surface, network, state continuity, clients)

> **Correction (2026-12-03):** the earlier claim "no official OpenCode container image" was **wrong** — it rested on a truncated `llms.txt` fetch. The official V2 docs (`opencode.ai/docs/cli/web/` → Docker section) state: *"Each release publishes an image to `ghcr.io/anomalyco/opencode`, tagged with its version."* Image entrypoint is `opencode`; docs recommend: `serve --hostname 0.0.0.0 --port 4096`, `OPENCODE_PASSWORD` env for stable auth, mount `/root/.local/share/opencode` (sessions) + `/root/.config/opencode` (config) + workspace. This reshapes Q5 from "build our own image" to "derive from the official image if its base/tooling fit".

## Goal

Run OpenCode itself in a podman container as part of the `local-llm` compose stack, so that agent access to the host filesystem is controlled **exclusively through directory mounts** (no `~/.aws`, no `~/.ssh`, no accidental/malicious read of host secrets), and the agent platform becomes one managed unit ("a real platform, not a collection of tools"). Secondary benefit: portability/architectural consistency (agent runs the same way the stack does).

## Environment map (research, 2026-12-03)

- **Host install:** `/usr/bin/opencode` — Arch package `opencode` 2.4.2-1 (deps: curl, glibc, icu, ripgrep, tar). Currently serving this session via `opencode serve --service`.
- **State dir:** `~/.local/share/opencode/` ≈ 273M — `opencode.db` (+wal) 227M sqlite session store, `snapshot/` 19M, `shell/` 13M, `log/` 12M, `storage/` 2.5M, `tool-output/`, `worktree/`, `repos/`.
- **Config:** `~/.config/opencode` → symlink to **this repo's `opencode/`** dir: `AGENTS.md`, `CONTEXT.md`, `opencode.json`, 15 skills in `skills/`. Runtime state files (`service.json` etc.) are gitignored in that dir.
- **`opencode.json` key facts:** model `ollama/qwen3.8:27b` via `http://127.0.0.1:11434/v1`; `instructions` point at `~/projects/local-llm/opencode/*`; shell allowlist assumes **host tooling** (`cargo`, `git`, `opencode stats`); `git push` denied; `sudo` denied.
- **Zed (orphaned for now — see Decisions):** maintains its own OpenCode binaries in `~/.local/share/zed/external_agents/registry/opencode/` (v2.4.3 and v2.4.4 both present), running `opencode acp` + `opencode serve --stdio --port 0`. Host-native surface, full host FS access.
- **opencode-pty:** `~/.cache/opencode/bin/opencode-pty/0.6.0-3a781ac5ff8bc189/opencode-pty daemon` (≥2 instances) — a client (web app? TUI?) drives OpenCode through a PTY runtime; runtime-dir `~/.local/state/opencode/pty`. Not yet fully characterized.
- **Compose stack:** `local-llm` project (podman 6.2.1, rootless; host user uid 100976): `searxng-core` (127.0.0.1:8411, bind-mounted `core-config/`) + `open-webui` (host networking, 127.0.0.1:8080). Unit: `local-llm.service` (symlink → live user unit; runs `podman compose up -d` from this repo).
- **Disk:** 790G free on `/`.

## Known residual (accepted, not a blocker)

- **Repo-local gitignored secrets** (e.g. `core-config/.env`, `nginx-local/certs/`, `.env`) live *inside* `~/projects` and will be agent-visible if `~/projects` is the mount boundary — same exposure as today's host agent. Accept for phase 1; per-repo mounts or exclusion overlays are the later lever if it matters.
- Agent credential store is a **carved-out artifact, never a view into the human's live files** (`~/.aws/credentials` contains human SSO sessions; `~/.ssh` personal keys). Human and agent credentials never share a file.

## Client/server architecture (verified 2026-12-03)

From OpenCode V2 docs + host CLI:

- **Clients are thin; the service owns everything** (sessions, config, plugins, permissions, tool execution). Containerizing `opencode serve` containerizes the agent's full blast radius.
- **Host client flag:** `opencode --server <url>` — "Connect to a server URL instead of the background service." The host TUI/mini can point straight at the containerized service.
- **`opencode serve` flags:** `--hostname`, `--port`, `--cors`, `--service`, `--stdio`. `serve` "starts the v2 API **and web server**" — the service itself can serve a browser UI. `opencode pair` prints one-time links for browser/app clients.
- **Service auth:** `~/.config/opencode/service.json` (gitignored) holds a service password (64-char token). The containerized service needs a stable password the host client knows — candidate: same password, or a gitignored env file (precedent: `core-config/.env`).
- **Host package stays as a client.** Uninstalling the Arch package would break the opencode-pty daemons (they spawn the host `opencode` binary as a PTY client) and the TUI. Phase 1 retires only the host **service** (`opencode serve --service`), keeping the host binary as a thin client.
- **Zed ACP is the only host-native *runtime* surface** (it embeds the full agent) — consistent with the orphan decision.

## Decisions

| # | Decision | Rationale |
|---|----------|-----------|
| Q1 | **Zed is orphaned for phase 1.** The containerized `opencode serve` platform service is the target; Zed keeps its host-native ACP binaries as a known gap. Zed integration (stdio wrapper piping `podman run` into ACP, or Zed pointed at the containerized service) is a **later phase** — keep in mind it partially undoes the isolation story while it exists. | User confirmed 2026-12-03. |
| Q4 | **The agent never touches the container runtime.** No podman socket, no podman/nerdctl tools in the agent container — mounting the socket is a full runtime pass and would let the agent escape its own boundary (`podman run -v ~:/host:ro`). Standing rule: the agent may edit compose/repo files; **applying and verifying runtime changes (restarts, `podman ps`, endpoint checks) is human-executed** — the agent yields exact commands, the user runs them. "The platform manages the agent, never the reverse." Rejected alternatives: socket + policy firewall (option 2), bespoke operator daemon (option 3) — over-engineered for phase 1; revisit if verification round-trips become a real pain. | User chose option 1 (2026-12-03, answer "1"). |
| Q3 | **Per-repo mounts, not `~/projects` wholesale.** Phase 1 initial set: `local-llm`, `critter`, `ia` (all RW at `~/projects/<repo>`). Adding a repo = one compose edit (deliberate cost the user accepted). The in-repo-secret residual now applies only to these 3 repos. Config dir (`local-llm/opencode/`) and state (`~/.local/share/opencode`) still mounted as planned. | User chose per-repo selectivity 2026-12-03 over the simpler whole-projects boundary. |
| Q2 | **Agent-specific credential paths, mounted surgically. Phase 1 = AWS `ai-agent` profile only.** Credential store is a carved-out artifact in a **non-repo location** (user-proposed: `~/.aws/opencode/credentials`), mounted read-only into the container at standard paths. SSH and other credentials (`.hf-cli`, `.gnupg`, `.netrc`) are follow-on phases, each with its own provisioning task — do not provision blind. | User confirmed 2026-12-03: rejects in-repo store ("trusting .gitignore alone" is not good enough); rejects "no AWS" as too restrictive; wants agent-specific paths he controls via mounts. |

## Target-repo facts (2026-12-03)

- **critter:** Rust workspace (`critter-core` engine + `critter-tui` ratatui), `cargo build/test` workflow; remote `git@github.com:djeppson/critter.git` (SSH).
- **ia** (infinity-agent): Rust, Hydro Infinity runtime + Ollama local inference; "frugal/governed AWS integration" (DynamoDB/SQS/Lambda) is a *future* expansion — phase 1 AWS need is the existing `ai-agent` channel only; remote `git@github.com:djeppson/ia.git` (SSH).
- **local-llm:** docs + live config; gates are `mdformat --wrap no` + `yamllint`; quality-gate verification uses `podman-compose ps` / service endpoints.
- **Consequence (flagged, user to confirm):** all remotes are `git@github.com` SSH. With no `~/.ssh` in the container, the agent **cannot `git fetch`/`pull`** from these repos until the deferred SSH phase lands — which would concretely be a **read-only GitHub deploy key per repo** (fetch only; consistent with the existing `git push` deny). Until then: human fetches/pulls on the host, agent works the local tree.
- **Image (verified 2026-12-03, corrected):** **official image exists** — `ghcr.io/anomalyco/opencode`, **versioned 2.x tags** (docs: `https://opencode.ai/docs/cli/web#docker`). Pulled `:2.4.4` on this host: **Alpine-based, minimal — only the `opencode` v2.4.4 binary + `rg`** (no git/node/python3/cargo/aws/curl/bash; busybox sh only). Caveats: `latest` tag is **stale V1** (1.19.6) — always pin a 2.x tag; entrypoint is `opencode`, so compose must pass `serve …` as the command. Tooling (git, rust, aws, mdformat/yamllint) must be added via a small derived Dockerfile (`apk add` + rustup-musl) or a second build base.

## Isolation-model research (docs-verified 2026-12-03)

- **OpenCode's own model = in-process policy only; no OS sandbox.** `docs/permissions/` warning box: *"`shell` runs with the host user's filesystem, process, and network authority. Directory inference from command text is best effort, so prefer a narrow shell allowlist."* Permissions (per-agent allow/ask/deny, scanner-based for shell) + Policies (binary hard-deny, org-distributable) bind OpenCode's *tools*, not code the agent spawns. Containment is the deployment's job — the official Docker image + `serve` is the vendor-blessed isolation unit.
- **Default `external_directory` is ALLOW** (`docs/permissions/` Defaults section): on a host install the agent may read/write anywhere outside the Location with no prompt, unless an `external_directory` ask/deny rule is added. Container: invert to **deny-by-default** (belt for agent discipline + prompt-injection via read tools) with explicit allows (`/tmp`, scratch).
- **No built-in egress firewall** (`docs/network/`): network control is proxy-based — `HTTP_PROXY`/`HTTPS_PROXY`/`NO_PROXY` (loopback auto-excluded), `NODE_EXTRA_CA_CERTS` for CAs. Optional hardening later: forward proxy allowlisting egress domains; phase 1 can rely on the compose network scope.
- **`shell` tool** (`docs/tools/`): runs in the host user's shell with `workdir` param, 2-min default timeout, background mode; "use narrow rules in Permissions." No built-in tmpdir — the `/tmp/opencode` preference in our system prompt is an injected convention, not an OpenCode feature.
- **Ecosystem patterns** (for the comparison table given to user): (a) *disposable per-task machine* — Codex cloud / Copilot coding agent / e2b-Modal: fresh sandbox per task, egress allowlisted, zero state (not a fit for a stateful "home" platform); (b) *bubblewrap/Seatbelt around a host process* — Claude Code: per-shell-command namespaces, FS boundary (workspace writable, private /tmp), network **domain allowlist**, file tools remain unsandboxed, defense-in-depth under prompts; (c) *Dockerfile-defined environment* — Amp: environment is a committed artifact; (d) *syscall/microVM runtimes* — gVisor/kata: host-kernel hardening, one-line runtime change; (e) *long-lived managed container with mount surface* — **our choice**: the only pattern keeping persistent state + platform-managed unit.
- **Convergence across all patterns:** FS boundary via mounts/namespaces + egress restriction + **private ephemeral scratch** + in-tool policy on top. Differences: ephemeral vs persistent, and where the boundary lives.
- **OpenSandbox (open-sandbox.ai, LF project) — evaluated 2026-12-03, user-suggested, rejected as platform:** productized sandbox platform (e2b family): FastAPI control plane (lifecycle/pause-resume/snapshot/TTL) + `execd` data-plane daemon injected into sandboxes + **egress sidecar** (DNS+nftables FQDN filtering, runtime-mutable) + credential-vault TLS-MITM injection proxy; Docker backend supports single-host. **Why not:** adds a control plane with Docker-daemon authority + redundant execution surface (`execd` overlaps OpenCode's own shell/permissions) to run *one long-lived stateful* sandbox; wrong lifecycle model (optimizes disposable-many); credential proxy unverified for AWS SigV4 (local signing) and inapplicable to SSH. **Borrowed ideas:** (1) treat egress as an explicit policy surface (phase 1 ≈ compose network scope; upgrade path = forward/egress proxy); (2) "credentials as injected egress, not mounted files" as a possible future end-state for the deferred credential phases (SSH still = mounted read-only deploy key).

## Open questions (grill continues)

- **Scratch/tmp strategy (user's explicit concern 2026-12-03 — "hate the local /tmp dumping ground"):** container-private `/tmp` as **tmpfs** (compose `tmpfs:` → RAM-resident, wiped on restart, zero host trace) vs. named volume `scratch` vs. bind-mounted dir. Candidate: tmpfs `/tmp` (default scratch, safe by construction — the host `/tmp` is simply not visible) + optional named volume for durable artifacts. Invert `external_directory` default to deny in container config.
- **Image/tooling (Q5, unblocked):** derive from `ghcr.io/anomalyco/opencode:2.4.x` + `apk add` tooling vs. custom Debian base.
- Client preference for phase-1 validation (TUI via `--server`? browser via `serve` web UI / `pair`? opencode-pty app?) — any thin client works against the containerized service; this is a test-priority question, not a design fork.
- State: bind-mount `~/.local/share/opencode` at same path for session continuity? (sqlite + WAL on rootless bind mount — verify.)
- Network: `host.containers.internal` for Ollama/SearXNG vs `network_mode: host` (compose precedent is mixed: searxng loopback, open-webui host).
- Retire host `opencode serve --service` + pacman package after cutover, or dual-run during transition?
- Config mount: `opencode/` dir read-only? Runtime state files (service.json, cli.json) land where?

## Next steps

1. Finish grilling (questions above).
2. P0: resolve image question (does an official OpenCode container image exist? check ghcr/docker hub for `anomalyco/opencode`).
3. P1: compose service + mounts + smoke test (session continuity, shell tooling, Ollama reachability, skills).
4. P2: client rewiring (terminal/web) + allowlist adjustments for container tooling.
5. P3: retire host service/package (or keep dual-run).
6. P4 (deferred, tracked): Zed ACP integration or documented gap.

## Suggested skills

- `grill-me` — resume the open-questions list one at a time.
- `handoff-lifecycle` — state/index bookkeeping.
- `sec-review` — digestion exit gate (this work produces live config: compose service + mounts).
