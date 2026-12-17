# AGENTS.md — local-llm

This is a **docs + live-config repo, not a code project.** Nothing builds, there is no test suite. The local LLM stack is the largest tenant; host inventory, agent tooling, and ancillary services also live here. This repo maintains the global system prompt, skill definitions, and other [`opencode`](opencode/) settings. Mid-session edits trigger immediate reloads making provisional rules the immediate active set - proposed edits **must** be raised to the user before they are persisted.

## Read first

1. `README.md` — stack overview and service management.
1. User-wide agent rules live in [`opencode/AGENTS.md`](opencode/AGENTS.md) (auto-loaded by OpenCode). Per its precedence ladder, **this file governs work in this repo; it wins over the global file here.** Inherited protocols (commit policy, handoffs, lanes) are not restated.
1. **Diagnose from the docs first.** Connectivity/stack issues often have a documented cause (e.g. [`network/client-connectivity.md`](network/client-connectivity.md)). Before re-deriving, check `docs/`, `network/`, `security/`, and the relevant `machine/<host>/` notes. And for weird, unique or surprising errors, web-search the **exact error string** early to give direction to local probing.

## Live redirect map — read before editing

Some files in this repo **are** the running system (or the machine-wide agent config). Editing them has immediate or restart-gated live effects:

- `local-llm.service` (symlink) → actually the systemd **user** unit `~/.config/systemd/user/local-llm.service`. Editing it: live user unit; starts `podman compose -f <this repo>/podman-compose.yml up -d` with `WorkingDirectory=<this repo>`.
- `ollama.service` (symlink) → the systemd **system** unit in `/etc/systemd/system/` — **retired 2026-12-05** (Ollama now runs as the `ollama` service in `podman-compose.yml`; unit disabled, file + host binary kept for rollback). Editing it: inert unless the unit is re-enabled.
- `nginx-local.service` (symlink) → actually the systemd **system** unit `/etc/systemd/system/`. Editing it: live **system**-scoped unit — different reload path than the user units.
- `podman-compose.yml` → actually the compose file the `local-llm` unit runs. Editing it: live stack (Ollama `:11434`, Open WebUI `:8080`, SearXNG `:8411`, `opencode-agent` `:4096`); change takes effect on `podman-compose up` / unit restart.
- `agent-image/` + compose `opencode` service → **the agent itself runs in a container** (cutover 2026-12-06): server in-container, loopback `:4096`; host TUI is a thin client (`--server`). Architecture, decisions, and the standing rule (agent never touches the container runtime; human applies/verifies): [`docs/opencode-container.md`](docs/opencode-container.md).
- `core-config/` → actually bind-mounted as `/etc/searxng/` in the live `searxng-core` container. Editing it: **live SearXNG config, not reference material**.
- `nginx-local/` → actually the TLS-terminating nginx (`:443` → `:8080`) the `nginx-local.service` unit runs: `conf.d/` + `certs/` are bind-mounted read-only into the live container, `podman-compose.yml` is the file that unit invokes, TLS renewal is **manual** (fetch bundle → copy files into `certs/` → restart — the former `bin/renew-tls.sh` was retired 2026-11-30). Editing it: **live proxy config and live-served key material — `certs/` and `.env` are gitignored and must never be committed**; changes take effect on `sudo systemctl restart nginx-local`.
- `opencode/` → the **global** OpenCode config; canonical address `~/.config/opencode` (whole-dir symlink on the host, RW bind-mount in the agent container, presenting as a real directory). One directory behind every path form: same device:inode, no copies — link shape proves nothing; settle identity with `stat -Lc '%d:%i %n' ~/.config/opencode ~/projects/local-llm/opencode`. Editing it: `AGENTS.md`, `CONTEXT.md`, `opencode.json`, `skills/` are injected with hot-reload into **every session of every repo on this machine**. User confirmation required before persisting edits (per the global file's own caution).

Traps agents have tripped on:

- The `*.service` symlinks are the mechanism for exposing important system settings directly in a git tracked repo for audit purposes.
- `machine/raspberry-pi/.config/` is **staging material for the Pi** (deployed there), not this host's live config and not a symlink.
- `opencode/` can accumulate runtime state files (e.g. `cli.json`, `service.json`, `node_modules`, `package.json`) written by OpenCode — those are transient, gitignored, and **not** configuration.
- "Docs" vs "live": `machine/`, `docs/`, `telemetry/`, `security/`, `network/`, `development/` are knowledge-base notes — edits are inert. The list above is the live surface — verify after editing (see Quality gates below).
- Large files in context: prefer **sliced reads** — `grep`, `sed -n "X,Yp"`, `head`/`tail`, or offset/limit — over dumping whole files (e.g. `cat core-config/settings.yml` ≈ 20k tokens). For multi-step surveys of large material, hand the work to a subagent and keep only its conclusions in this session.

## Where things live

- `machine/` — per-host hardware inventory + live diagnostics; `dj7900/` is an LLM host.
- `docs/` — stack setup guides + experiment notes; `prompts/` holds prompt-engineering notes.
- `telemetry/` — point-in-time baselines; newest date first.
- `core-config/` — live SearXNG config (see map above).
- `nginx-local/` — live nginx reverse proxy + TLS renewal tooling (see map above).
- `opencode/` — global agent config + skills (see map above).
- `.scratch/` — agent handoffs; **disposable**, lifecycle + state in `INDEX.md`. On resuming work, check `INDEX.md` before anything else.

## Quality gates (repo-specific)

- No build/test cycle exists; "nothing lands broken" here means:
  - Markdown: `mdformat --wrap no --compact-tables` over the directories being committed.
  - YAML (`.service`, `*.yml`): `yamllint` per `.yamllint.yml`.
  - Live-config changes: verified (`podman-compose ps`, service endpoints) before being called done.

## What belongs where

- **Repo-specific rules → this file.** Keep it short; this map is its job.
- **User-wide / cross-repo rules → `opencode/AGENTS.md`** (a live file — confirm before editing).
- **Knowledge** (how X works, what was tried, hardware facts) → `docs/` / `machine/`, not this file.
