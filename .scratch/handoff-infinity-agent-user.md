# Handoff: Infinity Code as Dedicated System User

**Goal:** Run Infinity Code (Hydro's agentic coding tool) as a dedicated `infinity-agent` system user on dj7900, isolating it from the primary user's home directory (`~/.aws`, `~/.ssh`, etc.) while keeping routine remote ops sudo-free (YubiKey constraint). Replaces the abandoned containerization approach with an ownership-boundary isolation model.

**State:** Implementation underway (2026-12-10) — grilling complete (all six decision branches resolved, table below); provider-registration mechanism pinned from published 0.2.0; **provider crate implemented + orphan-removal cleanup complete on `ia` `crate-split`, all gates green** (fmt/clippy 0-warnings/test; socket round-trip passes), **uncommitted — user review + commit pending** (Propose-and-Review). **Deployment runbook + unit file drafted: [`docs/infinity-agent-user.md`](../docs/infinity-agent-user.md)** (self-contained — carries the decisions table, exact sudo commands, unit contents, verification checklist, rollback). Branch `infinity-agent-user` created in local-llm (off `5dfdff4`); provider work stacks on `ia`'s `crate-split` branch. Sudo steps (create user, install unit) must happen with physical presence.

## Background (compressed)

The containerization design (`handoff-infinity-code.md`, superseded) was abandoned: build complexity (musl/multi-stage) exceeded the value of the isolation, and the design fought Infinity's architecture (unix sockets, hardcoded `~/.infinity`, out-of-process providers). Method C (dedicated system user) was selected instead: the boundary is ownership — `infinity-agent` cannot read `~jeppson/.aws`, `~jeppson/.ssh`, or anything not explicitly granted. Architecture facts (providers as separate processes, `~/.infinity` layout, wire protocol, `bundled-web` feature) live in the superseded handoff — mine it, don't re-explore.

## Resolved decisions (2026-12-10)

| Branch | Decision |
| -- | -- |
| Q1 mechanism | **A — single shared group `infinity`**: `infinity-agent`'s group; `jeppson` added as supplementary member. One mechanism covers repos (`chgrp -R` + setgid), socket (unit `UMask=0007` → `0770`), logs (group `r`). |
| Q1 self-modification | **B — `ia` is RO for the group**: agent reads provider source; user edits/builds. The `ia` platform stays human-controlled. |
| Q2 provider build | **A — user builds in place** (`cargo build --release` in `ia`); binary stays at `ia/target/release/`, group `g+rX` lets the daemon execute it; agent consumes, no build role. |
| Q3 unit structure | deferred to implementation (minor). |
| Q4 jj identity | **A — user's identity** (`Darren Jeppson <7977144+djeppson@users.noreply.github.com>`) via `JJ_USER`/`JJ_EMAIL` in the unit. Accepted consequence: logs won't distinguish agent commits from human ones. |
| Q5 versioning | **A — `cargo install --version X` pinned**, installed by the user to a path `infinity-agent` can't write; provenance lives outside the agent's write surface; the `infinity` clone stays pure reference. |
| Q6 state | **B — start fresh + archive**: rename `~jeppson/.infinity` aside; daemon creates clean `~infinity-agent/.infinity` from scratch. |
| Provider crate placement | Stacks on `ia`'s `crate-split` branch (engine-only workspace base matches the plan; lands in one merge when `crate-split` merges). `crates/ia-provider-openai` is greenfield → new workspace member. |
| Provider env boundary | **Reuse `ia-core::Config::from_env`** — the repo's own `clippy.toml` names `crates/ia-core/src/config.rs` as *the* single sanctioned boundary (daemon inherits env → unit's `IA_*` vars flow straight through). `ia-core::provider` made **public** (`build` + type aliases) so the host serves the core's wiring instead of duplicating it. Tracing-init = the deleted-CLI pattern (`IA_LOG` global + `IA_RUNTIME_LOG` `infinity*` pin, stderr writer — stdout reserved for the handshake). |
| Provider output | One sanctioned print: the socket-path handshake line (protocol discovery mechanism, `remote.rs` docs). Implemented as `print_socket_path()` with the deliberate single-site `#[allow(clippy::disallowed_macros)]` — statement-level allows do *not* suppress `disallowed_macros` (compiler-verified). |

## Established facts (verified this session)

- **Socket fact corrected (old handoff line 32 was wrong):** unix-socket `connect()` requires **write** permission on the socket — tested as `nobody` against a 0755 socket → `PermissionError: [Errno 13]`. Socket mode is purely `0777 & ~umask`: `infinity-daemon`'s `run_daemon` does `UnixListener::bind(&sock_path)` with **no chmod anywhere** (verified from upstream source via GitHub API). The unit lever `UMask=0007` → `0770` → group-writable → `jeppson` (supplementary member of `infinity`) connects without sudo.
- **crates.io:** `infinity-agent-cli` latest **0.2.0** (2026-10-22), publisher MingweiSamuel (hydro-project); binary name `infinity`; feature `bundled-web` forwards to `infinity-daemon/bundled-web`. Q5=A is viable. `bundled-web` needs node on the host at install time.
- **Daemon launch path (settles Q3's ExecStart shape):** the CLI binary hosts the daemon in-process — `infinity daemon` runs `run_daemon`; `infinity daemon stop|restart` exist as CLI subcommands; SIGTERM/SIGINT shut down cleanly (removes sock + pid), so `systemctl restart` is clean.
- **YubiKey constraint:** no remote sudo. Routine ops (TUI connect, view logs, daemon restart via socket) must work without sudo; `systemctl restart` accepted as the one physical-presence operation.
- **The `infinity` repo is not visible in-container** (mount added at commit `e9e0c28` but the running container predates it) — upstream source was read via the GitHub API instead.
- **Wire protocol fully mapped from published 0.2.0** (extracted to `/tmp/opencode/published/`): newline-delimited JSON over a unix socket; `serve_provider(Arc<dyn ModelProvider>) -> (PathBuf, future)` behind the protocol crate's `remote` feature; provider binary prints the socket path as its first stdout line and logs to stderr; one request per connection; `ListModels` → one `Models`/`Error` response; `InvokeModel` → `InvokeStarted` + zero or more `Chunk`s + final `StreamEnd` (mid-stream errors arrive as `Chunk(Err)` without ending the stream). `ModelEntry { model_id, display_name, context_window, max_output_tokens, supports_image_input }`; `SingleModelProvider::new(entry, model)` exists.
- **Provider-registration contract pinned from published 0.2.0** (`daemon/src/models.rs`, `daemon/src/config.rs`): `~/.infinity/providers.json` = `{"<id>": {"command": [...]}}`; hand-written entries need **no** `crate_name` (`Option` + `serde(default)`); the daemon **refuses to start without** providers.json; it spawns each command with **inherited env** (no `.env_clear()`) → the unit's env vars flow daemon → provider child. CLI 0.2.0 also has `infinity provider install/update` subcommands (managed alternative to hand-writing).
- **Socket-path/symlink strategy validated:** `infinity_protocol::socket_path()` resolves via `dirs::home_dir()` → `~/.infinity/daemon.sock` — so the `~jeppson/.infinity` → `/home/infinity-agent/.infinity` symlink lets the TUI connect to the agent's socket as `jeppson` without sudo. CWD-relative `.infinity/cli.log` confirmed in published source — the `WorkingDirectory` trap is real.
- **Repo state (2026-12-10):** local-llm on branch `infinity-agent-user` (off `5dfdff4`, clean; `main` is [ahead 2] unpushed — push is the user's call); `ia` on `crate-split` (ahead of `main`), workspace now `ia-core` + `ia-provider-openai`. `ia-core` POC wiring studied: `provider.rs` builds `SingleModelProvider<RigCompletionModel<CompletionsClient>>`; `Config::from_env` is the single env boundary (clippy.toml enforces); the engine installs no tracing-subscriber — the host process does.
- **Provider crate implemented + gated (2026-12-10, uncommitted):** `ia` `crate-split`: `ia-core::provider` now public (`build`, `Ollama`/`Model`/`Provider` aliases; `verify` stays `pub(crate)`); new bin crate `crates/ia-provider-openai` — `Config::from_env` → tracing-init (deleted-CLI pattern, `tracing-subscriber` env-filter, stderr writer) → `provider::build` → `serve_provider(Arc::new(provider))` (feature `remote`) → `print_socket_path` (single-site allow) → `serve.await`. One offline test: serve over socket + `RemoteModelProvider::list_models` round-trip (also proves the `Send + Sync` bounds on the concrete rig provider). Gates green: `cargo fmt`, `cargo clippy --all-targets` (0 warnings), `cargo test` (ia-core 11 + new 1). README + lib.rs/provider.rs docs updated; mdformat stable.
- **Orphan-removal cleanup complete + gated (2026-12-10, uncommitted, user-sanctioned "Remove all orphans"):** dropped `Config.uuid_file` + `IA_UUID_FILE` + `default_uuid_file()` + all test refs (`IA_VARS` 6→5); dropped `Error::{Thread,ModelCount,ModelMismatch}` (kept `Upstream` — documented catch-all `#[from] Box`); dropped six orphaned deps from `ia-core/Cargo.toml` (`uuid`, `rap-protocol`, `async-trait`, `tempfile`, `serde_json`, `infinity-agent-core` — zero-usage verified); stale docs fixed (`ia` README lines 9/21, clippy.toml reasons, AGENTS.md line 24, provider.rs intra-doc link, new lib.rs crate doc). Gates re-run green after removals (fmt / clippy 0 warnings / test 3+1). Whole-repo grep clean of `write_uuid|uuid_file|UUID_FILE|session.rs|ModelCount|ModelMismatch`.
- **Runbook drafted (2026-12-10):** [`docs/infinity-agent-user.md`](../docs/infinity-agent-user.md) — topology, decisions table (Q1/Q1b/Q2/Q4/Q5/Q6), 8-step deployment with exact commands (sudo = physical presence), full unit file, providers.json shape, verification checklist, rollback, traps, optional follow-ups (sandboxing, default ACLs, machine-inventory entry). Unit shape settled (Q3 no longer deferred): `infinity-agent.service` system unit — `User=infinity-agent`, `Group=infinity`, `UMask=0007`, `WorkingDirectory=/home/infinity-agent`, `ExecStart=/usr/local/bin/infinity daemon`, `Restart=on-failure`; env `INFINITY_WS_PORT=8081` (default 8080 = Open WebUI), `INFINITY_WS_BIND=127.0.0.1`, `IA_BASE_URL=http://127.0.0.1:11434/v1`, `IA_MODEL_ID=qwen4:35b-a3b`, `IA_CONTEXT_WINDOW=96000` (must track `OLLAMA_CONTEXT_LENGTH`), `IA_LOG`/`IA_RUNTIME_LOG=warn`, `JJ_USER`/`JJ_EMAIL`. CLI install path settled: `cargo install` as jeppson (cache in jeppson home → easy version rollback) + `sudo install` copy to `/usr/local/bin` (root-owned, agent can't write). Post-deploy: root-level symlink `infinity-agent.service` per repo live-unit pattern.

## Implementation quirks / traps

- **CWD-relative state:** the CLI creates `cli.log`/`acp.log` at a CWD-relative `.infinity/` path → set `WorkingDirectory=/home/infinity-agent` so they land in the state dir.
- **Rogue-daemon trap:** bare `infinity` run by `jeppson` auto-spawns a daemon **as jeppson** if none is running — keep the unit enabled so that path doesn't fight the managed one over `daemon.sock`.
- **Home traversal:** the symlink `~jeppson/.infinity` → `/home/infinity-agent/.infinity` requires `jeppson` to traverse `/home/infinity-agent`; if `useradd` creates it `700`, `chmod 750` + group `infinity`.
- **umask discipline:** files `jeppson` creates that the agent must write need `umask 002` (group-writable) under the shared-group model.
- **Two daemons fight over `daemon.sock`:** stop the existing direct-install daemon (currently running as `jeppson`) before deploying.

## Deployment plan

1. Stop the existing direct-install daemon (`infinity daemon stop` or kill via `daemon.pid`).
1. Create `infinity-agent` system user + `infinity` group (sudo — physical presence); add `jeppson` as supplementary member of `infinity`.
1. Repo access: `chgrp -R infinity` + setgid on `local-llm`, `infinity`, `critter` (group RW); `ia` gets group **read-only** (chgrp + remove group write).
1. Install daemon: `cargo install infinity-agent-cli --version 0.2.0 --features bundled-web` (needs node) to a path `infinity-agent` can read+execute but not write; unit `ExecStart=` points there; rollback = edit + restart.
1. Build provider as `jeppson` in `ia` (`cargo build --release`); ensure `ia/target/release/ia-provider-openai` is group-executable for the daemon.
1. Unit `/etc/systemd/system/infinity-agent.service`: `User=infinity-agent`, `UMask=0007`, `WorkingDirectory=/home/infinity-agent`, `Restart=on-failure`, `After=network.target`; `Environment=`: `INFINITY_WS_PORT=8081`, `INFINITY_WS_BIND=127.0.0.1`, `JJ_USER`/`JJ_EMAIL`, provider env vars (model list, context window; `OLLAMA_CONTEXT_LENGTH=96000` baseline). Q3 shape deferred.
1. State: archive old `~jeppson/.infinity` (rename aside); daemon creates clean state; symlink `~jeppson/.infinity` → `/home/infinity-agent/.infinity`; ensure `/home/infinity-agent` traversable by `jeppson`.
1. Register provider: hand-write `~infinity-agent/.infinity/providers.json` — entry `{"<id>": {"command": ["<path>/ia-provider-openai"]}}`; no `crate_name` needed (confirmed in published 0.2.0; `infinity provider install` exists as the managed alternative). Start unit, verify: TUI connects as `jeppson` without sudo, web UI on :8081 loopback, provider health, no rogue daemon.

## Next move

1. **User reviews + commits both repos** (Propose-and-review): `ia` = provider crate + user cleanup + orphan removal (all unstaged/untracked on `crate-split`); local-llm = runbook + handoff checkpoint on `infinity-agent-user`. Commit blocks presented at the yield.
1. User performs host-side sudo steps per [`docs/infinity-agent-user.md`](../docs/infinity-agent-user.md) (stop old daemon → group/user → repo perms + umask 002 → pinned CLI install + /usr/local copy → provider build → state archive + providers.json → unit install/start); verify per the runbook checklist + README **Testing/Verification**.
1. Post-deploy: root-level symlink `infinity-agent.service` (live-unit audit pattern); machine/dj7900 inventory entry.
1. At digestion: sec-review exit gate (waivable by user; recommended given the new credential/access surface).

## Suggested skills

- **handoff-lifecycle** — state transitions after implementation completes
- **sec-review** — digestion exit gate (waivable, but recommended given the new credential/access surface)
- **diagnose** — if runtime issues arise during implementation

## Key paths

- `/home/jeppson/projects/infinity` — upstream source (reference; not visible in-container)
- `/home/jeppson/projects/ia` — provider source: `crates/ia-provider-openai`; RO for the group
- `/home/jeppson/.infinity/` — current direct-install state (to be archived per Q6=B)
- `podman-compose.yml` — Ollama config (`OLLAMA_CONTEXT_LENGTH=96000`)
- `docs/opencode-container.md` — prior container precedent (contrast, not model)
- `github.com/hydro-project/infinity` — upstream source, read via GitHub API
- `/tmp/opencode/published/` — extracted published 0.2.0 crates (`cli/`, `daemon/`, `proto/`) — authoritative for the wire/registration mechanism (ephemeral; re-extract from crates.io if lost)
- `/tmp/opencode/inf-src/` — upstream main-branch sources for reference (ephemeral)
