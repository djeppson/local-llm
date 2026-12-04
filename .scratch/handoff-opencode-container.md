# Handoff: OpenCode in a Podman Container

**Created:** 2026-12-03 · **State:** grilling in progress (Q1 of ~N resolved)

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
- **Image:** no official OpenCode container image in the V2 docs (checked `llms.txt` 2026-12-03) — we build our own.

## Open questions (grill continues)

- Client preference for phase-1 validation (TUI via `--server`? browser via `serve` web UI / `pair`? opencode-pty app?) — any thin client works against the containerized service; this is a test-priority question, not a design fork.
- Mount surface: which project dirs (`~/projects` wholesale vs selective)? RW vs RO? `/tmp`?
- Image: official OpenCode image vs node-based build; tooling surface (cargo? aws cli? mdformat? yamllint?) — allowlist assumes these.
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
