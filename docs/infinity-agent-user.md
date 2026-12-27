# Infinity Code as a dedicated system user

Run [Hydro Infinity](https://hydro.run) (the Infinity Code agentic coding tool) as a dedicated `infinity-agent` system user on dj7900. The isolation model is **ownership boundaries**: `infinity-agent` cannot read `~jeppson/.aws`, `~jeppson/.ssh`, or anything not explicitly granted — no container, no namespaces. This replaces the abandoned containerization exploration for Infinity (build complexity exceeded the isolation value, and containers fought Infinity's architecture: unix sockets, hardcoded `~/.infinity`, out-of-process providers). The OpenCode agent container is a separate, still-live pattern — see [`opencode-container.md`](opencode-container.md) for contrast, not as a model.

## Topology

- **Daemon** — the `infinity` CLI binary (pinned 0.2.0) hosts the daemon in-process: `infinity daemon` → `run_daemon`. Runs as system user `infinity-agent` via `/etc/systemd/system/infinity-agent.service`; SIGTERM/SIGINT shut it down cleanly (removes sock + pid), so `systemctl restart` is clean. State lives in `/home/infinity-agent/.infinity` (`daemon.sock`, `providers.json`, …).
- **Provider** — out-of-process child: the daemon spawns `ia-provider-openai` (built from the `ia` repo, `crate-split` branch) per `~infinity-agent/.infinity/providers.json`, with **inherited env** — the unit's `IA_*` variables flow straight through to the provider child, where `ia-core::Config::from_env` is the single env boundary.
- **Toolsets** — RAP servers the daemon spawns per session, declared in the merged `rap.json` (project-level `<repo>/.infinity/rap.json` + user-level `~infinity-agent/.infinity/rap.json`; dedup by `id`, local entries win over user-level). Registered commands: `ia-sandbox-guard` (the front for `sandbox-local` — own section below) and `rap-steering-server` (upstream steering tools, which read the original directory with no workspace claim).
- **Client** — the `infinity` TUI run by `jeppson` connects to the agent's socket through the `~jeppson/.infinity` → `/home/infinity-agent/.infinity` symlink (socket path resolves via `home_dir()`), no sudo for routine ops.
- **Boundary** — the shared group `infinity`: `infinity-agent`'s primary group; `jeppson` a supplementary member. One mechanism covers repos (setgid + group RW), the socket (unit `UMask=0007` → `0770`), and logs (group `r`). The `ia` platform repo is **read-only** for the group — the agent reads provider source; only the human builds it.

## Decisions implemented here

| # | Decision |
| -- | -- |
| Q1 | Single shared group `infinity` (see Topology). |
| Q1b | `ia` repo is RO for the group (setgid inheritance keeps new files group-readable; group write never granted). |
| Q2 | Provider built in place by the user (`cargo build --release` in `ia`); binary stays at `ia/target/release/`, group-executable. |
| Q4 | Agent commits carry the user's jj identity (`JJ_USER`/`JJ_EMAIL` in the unit). Accepted consequence: logs don't distinguish agent from human commits. |
| Q5 | CLI pinned to 0.2.0 source, installed to a root-owned path the agent cannot write; the `infinity` clone stays pure reference. **Amended 2026-12-10:** `--features bundled-web` cannot build from the crates.io publish (the `infinity-daemon` crate ships without `infinity-ui`/`infinity-web`), so the pin is `--git --tag infinity-agent-cli-v0.2.0` — an immutable snapshot, not the mutable `main` clone. |
| Q6 | Fresh state: archive `~jeppson/.infinity` aside; the daemon creates `/home/infinity-agent/.infinity` clean. |

## Deployment (one-time; sudo steps need physical presence)

Run as `jeppson` unless prefixed with `sudo`. Order matters — notes inline.

1. **Stop the existing direct-install daemon** (it fights the managed one over `daemon.sock`):

   ```console
   infinity daemon stop
   ```

1. **Create the group and user** (sudo):

   ```console
   sudo groupadd infinity
   sudo useradd -r -m -g infinity -s /usr/sbin/nologin infinity-agent
   sudo usermod -aG infinity jeppson
   ```

   `-s /usr/sbin/nologin` is deliberate: the daemon needs no interactive shell; humans interact through the TUI as `jeppson`. `usermod` group membership takes effect on **new login** — re-login (or `newgrp infinity`) before the verification steps.

1. **Home traversal + repo access** (sudo). The symlink model requires `jeppson` (via group `infinity`) to traverse `/home/infinity-agent`; `useradd` may create it `700` depending on `HOME_MODE` in `/etc/login.defs`:

   ```console
   sudo chmod 750 /home/infinity-agent   # rwxr-x--- : group traverse+list
   ```

   Entire `~/projects` shared (group RW + setgid inheritance — new files land group `infinity`, and repos created under `~/projects` later inherit automatically):

   ```console
   sudo chgrp -R infinity ~/projects
   sudo find ~/projects -type d -exec chmod g+s {} +
   sudo chmod -R g+rwX ~/projects
   sudo chmod -R g-w ~/projects/ia        # Q1b: ia stays group-RO
   ```

   **umask discipline:** files `jeppson` creates in the shared repos that the agent must *write* need group-write — `jeppson`'s shell umask must be `002` there (or globally). Caveat: under `002`, files created inside `ia` land group-writable (`0664`), eroding Q1b — re-run the `g-w` strip if that matters. Default ACLs (`setfacl -d -m g::rw …`) are a discipline-free alternative if this ever bites (see Follow-ups).

1. **Install the pinned CLI** (Q5, amended for bundled-web). The published `infinity-daemon 0.2.0` crate ships without the `infinity-ui`/`infinity-web` sources, so `--features bundled-web` **cannot** build from a plain `cargo install --version` — install from the pinned upstream git tag instead (immutable snapshot; the `infinity` clone stays pure reference and is deliberately *not* a build input). `bundled-web` needs node on the host at build time — check `node --version` first. Install as `jeppson` (cargo cache stays in `jeppson`'s home, so rollback is a reinstall away), then copy the binary to a root-owned path the agent cannot write:

   ```console
   cargo install --git https://github.com/hydro-project/infinity --tag infinity-agent-cli-v0.2.0 infinity-agent-cli --features bundled-web
   sudo install -m 755 -o root -g root ~/.cargo/bin/infinity /usr/local/bin/infinity
   ```

   Version discipline: TUI client and daemon must stay the same version — after any future `cargo install` upgrade, re-copy to `/usr/local/bin` and `sudo systemctl restart infinity-agent`.

1. **Build the provider** in `ia` (Q2):

   ```console
   cd ~/projects/ia && cargo build --release
   ```

   The binary lands at `~/projects/ia/target/release/ia-provider-openai`, world-executable under a `022` umask. The daemon (as `infinity-agent`) must be able to **traverse** to it: `sudo -u infinity-agent test -x ~/projects/ia/target/release/ia-provider-openai && echo OK`. If that fails, the gap is `/home/jeppson` itself (typically `750`/`700`): `sudo chmod o+x /home/jeppson` — traversal only, no listing.

1. **State** (Q6). Archive the old direct-install state, pre-create the agent's state dir + `providers.json` **before first start** (the daemon refuses to start without `providers.json`; pre-creating avoids the chicken-and-egg with the daemon-created home):

   ```console
   mv ~/.infinity ~/.infinity.pre-infinity-agent
   sudo -u infinity-agent mkdir -p /home/infinity-agent/.infinity
   sudo -u infinity-agent sh -c 'cat > /home/infinity-agent/.infinity/providers.json' <<'JSON'
   {
     "ollama": {
       "command": ["/home/jeppson/projects/ia/target/release/ia-provider-openai"]
     }
   }
   JSON
   sudo chown infinity-agent:infinity /home/infinity-agent/.infinity /home/infinity-agent/.infinity/providers.json
   sudo chmod 770 /home/infinity-agent/.infinity
   sudo chmod 660 /home/infinity-agent/.infinity/providers.json
   ln -s /home/infinity-agent/.infinity ~/.infinity
   ```

   The `providers.json` shape is the published-0.2.0 contract: a JSON object mapping provider id → `{"command": [...]}`; hand-written entries need **no** `crate_name` (`infinity provider install` exists as the managed alternative). Provider id `ollama` is arbitrary — it is what the TUI shows next to the model.

1. **Install and start the unit** (sudo) — contents in the next section; then:

   ```console
   sudo systemctl daemon-reload
   sudo systemctl enable --now infinity-agent.service
   ```

1. **Verify** (checklist below). After the unit exists on the host, expose it for audit per the repo pattern: `ln -s /etc/systemd/system/infinity-agent.service <repo-root>/infinity-agent.service` (root-level symlink, like `nginx-local.service`).

## Unit file — `/etc/systemd/system/infinity-agent.service`

```ini
[Unit]
Description=Infinity Code daemon — agentic coding runtime (user: infinity-agent)
Documentation=file:///home/jeppson/projects/local-llm/docs/infinity-agent-user.md
After=network.target

[Service]
User=infinity-agent
Group=infinity
UMask=0007
WorkingDirectory=/home/infinity-agent
ExecStart=/usr/local/bin/infinity daemon
Restart=on-failure

# Daemon knobs (default WS port is 8080 — taken by Open WebUI).
Environment=INFINITY_WS_PORT=8081
Environment=INFINITY_WS_BIND=127.0.0.1

# Toolset PATH — the daemon resolves RAP toolset commands through this path;
# jeppson's ~/.cargo/bin carries every binary a `cargo install` produced, and
# the standard chain follows so system tools still resolve. Pinned 2026-12-11
# (the split-user trap under Traps); verify against the live unit before trust.
Environment=PATH=/home/jeppson/.cargo/bin:/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin

# Provider knobs — read once by ia-core::Config::from_env in the
# ia-provider-openai child; the daemon spawns providers with inherited env.
# IA_CONTEXT_WINDOW must track Ollama's actual num_ctx (compaction hook):
# keep it equal to OLLAMA_CONTEXT_LENGTH in podman-compose.yml.
Environment=IA_BASE_URL=http://127.0.0.1:11434/v1
Environment=IA_MODEL_ID=qwen4:35b-a3b
Environment=IA_CONTEXT_WINDOW=131072
Environment=IA_LOG=warn
Environment=IA_RUNTIME_LOG=warn

# jj identity for commits the agent makes (Q4: the user's identity).
Environment="JJ_USER=Darren Jeppson"
Environment=JJ_EMAIL=7977144+djeppson@users.noreply.github.com

[Install]
WantedBy=multi-user.target
```

`UMask=0007` is the socket lever: unix-socket `connect()` requires **write** permission, and `infinity-daemon` binds with no chmod — mode is purely `0777 & ~umask` → `0770` → group-writable → `jeppson` (supplementary member of `infinity`) connects without sudo.

## Toolset front — `ia-sandbox-guard` (added 2026-12-22)

The requirement behind the component: **sandbox file access must be preceded by `clone_repo`** — a fail-safe bootstrap before any workspace file-access attempt. The separately registered `rap-steering-server` is an intentional exception: its controlled, allowlisted steering-file reads use the original project directory without a workspace claim. Stock upstream advertises `open_sandbox_direct` and dead-ends pre-claim operations with generic errors, so the access policy is implemented by a front rather than a wrapper-only workaround. `ia-sandbox-guard` (crate in the `ia` repo; modules `wire`, `state`, `gate`, `manifest`, `invoke`, `forward` under `main`) speaks the RAP wire, privately spawns `sandbox-local`, and hides the direct tool entirely. The only upstream change is the separately authorized loopback-bind fix in `crates/sandbox-local/src/server.rs`, documented below.

- **Spawn & handshake.** The daemon registers it as a `toolset_command` and spawns it with inherited env. The guard resolves the bare name `sandbox-local` through the unit's pinned PATH, passes the private child an explicit absolute `--metadata-dir` (one store shared by both processes), then binds its own ephemeral loopback port and emits `{"port": …}` as the required first stdout line. It learns the child's port from the child's piped stdout (stdin/stderr nulled, `kill_on_drop`); the announce must arrive within 10 s. A one-shot liveness probe follows — connect failure there is a hard boot failure — after which every request is relayed byte-transparently except the one class of call the gate intercepts.

- **Network trust boundary — localhost containment.** Neither the guard nor the sandbox backend has application-layer authentication; both use plaintext HTTP. The guard binds `127.0.0.1` on an ephemeral port. On 2026-12-23 the user authorized a focused upstream patch to `sandbox-local` so it also binds `127.0.0.1` instead of `0.0.0.0`; the daemon remains the intended caller. Loopback is a host boundary, not a Unix-user boundary: any local process or user that can reach it can connect, and the guard's manifest filtering and claim gate are not a security boundary against direct same-host backend access. Before the patch, a caller who discovered the backend's ephemeral port could bypass the guard directly, including calling `open_sandbox_direct` or pre-claim file operations; the backend also posts results to the invocation's caller-supplied `callback_url`, so a direct caller could direct file or command results to an HTTP endpoint they control. Binding loopback removes the all-interface/LAN backend surface, but same-host direct access remains possible and is the accepted residual boundary for this local deployment. Do not treat the guard as protection against untrusted local users; if that must be enforced rather than assumed, add host containment or authentication as a separate decision.

- **The gate.** Pre-claim, any invocation other than `clone_repo` receives the single corrective line "No workspace claimed for this thread — call `clone_repo` first", posted to the daemon's callback URL and answered **200** (a non-2xx makes the daemon fall back to its generic template). Malformed invocation JSON → **422**, mirroring upstream; callback-delivery failure or unreachable backend → **502**. Claim state is the backend's own record store — `<metadata_dir>/<group_id>.json` present ⇒ claimed, written by the backend on a successful claim and read by the guard through the shared metadata dir; once it exists, everything passes through untouched.

- **The manifest.** `open_sandbox_direct` is filtered out of the advertised toolset entirely, and the lifecycle rule (call `clone_repo` first) is prepended to every remaining description — the model never sees the direct tool to reach for, and each visible tool leads with the rule.

- **Registration — replace, never append.** All three identity values (`command`/`id`/`crate_name`) swap to `"ia-sandbox-guard"` in the existing entry:

  ```json
  {
    "type": "toolset_command",
    "command": "ia-sandbox-guard",
    "id": "ia-sandbox-guard",
    "crate_name": "ia-sandbox-guard"
  }
  ```

  Merge dedups by `id` (local wins over user-level), but two entries in one file both spawn — duplicate tool names, an ambiguous manifest. The `rap-steering-server` entry stays untouched: those controlled steering reads are intentionally exempt from the guard's clone-first gate. The user approved this registration replacement for diff review on 2026-12-23; commit, push, and merge authority remains with the user.

- **Install & rebuild discipline.** Quality gates first — `cargo fmt`, clippy (no new warnings), tests green — then `cargo install --path crates/ia-sandbox-guard` as `jeppson`: the binary lands in `~/.cargo/bin`, traversable via the pinned `Environment=PATH=` above. After any rebuild: reinstall the binary **and restart the unit** — the daemon caches toolset manifests per boot. The writability traps below apply unchanged: the guard writes its log beside the records it describes, so a group-no-write `.infinity` kills the backend before it announces, and the guard fails its boot the same opaque way (the daemon NULs stderr).

**Earlier host-side proof (pre-loopback-patch, verified on dj7900, 2026-12-23):** after reinstalling the guard and restarting `infinity-agent`, fresh sessions loaded 10 RAP tools (eight filtered sandbox tools plus two steering tools) without the earlier boot warning; the model-facing list omitted `open_sandbox_direct`. A pre-claim `read_file` returned exactly “No workspace claimed for this thread — call `clone_repo` first”. `clone_repo` initialized Jujutsu workspaces; `pwd`, `git rev-parse --show-toplevel`, and `jj root` confirmed the sandbox at `/home/jeppson/projects/ia/.infinity/.sandboxes/.tmpjuZJvM`, and post-claim reads passed through. This predates the loopback-bind patch and is not evidence that the current patched binaries are live.

**Current containment verification (partially verified on dj7900, 2026-12-23):** the daemon restart succeeded. With a fresh session active, `sandbox-local` was observed on `127.0.0.1:45337`; the guard process was present, but the filtered listener output did not show a guard listener. This confirms the backend bind only. The guard listener and current fresh-session manifest/pre-claim behavior still need verification; do not mark containment live until that output is recorded. The host-side procedure for completing the check is:

```console
cd /home/jeppson/projects/infinity
cargo fmt --all -- --check
cargo test -p sandbox-local
cargo clippy -p sandbox-local --all-targets
cargo install --path crates/sandbox-local --force

cd /home/jeppson/projects/ia
cargo fmt --all -- --check
cargo test -p ia-sandbox-guard
cargo clippy -p ia-sandbox-guard --all-targets -- -D warnings
cargo install --path crates/ia-sandbox-guard --force

sudo systemctl restart infinity-agent.service
sudo ss -ltnp | grep -E 'ia-sandbox-guard|sandbox-local'
```

If the host lacks the sandbox build prerequisites, stop and report the error rather than substituting an unpatched binary. The daemon boots RAP servers lazily on the first session step, so an empty `ss` result immediately after restart with no session active is expected. The listener output must show `127.0.0.1`, not `0.0.0.0`; a fresh session must omit `open_sandbox_direct` and return the corrective pre-claim response.

## Verification

After a (re)login as `jeppson` (group membership is active):

- `systemctl status infinity-agent` — active (running); `journalctl -u infinity-agent -n 20` — websocket listener line, provider loaded.
- `ls -l /home/infinity-agent/.infinity/daemon.sock` — `srwxrwx---` (`0770`).
- `infinity` (TUI as `jeppson`) — connects through the symlink, model list shows `qwen4:35b-a3b`; run a task end-to-end.
- `ss -ltnp | grep 8081` — daemon WS surface listening on loopback only.
- `pgrep -a -u infinity-agent` — exactly one `infinity daemon` + the spawned `ia-provider-openai`; `pgrep -a -u jeppson` — only the TUI client, **no rogue daemon** (a bare `infinity` run as `jeppson` with no reachable socket auto-spawns a daemon over `daemon.sock` — keep the unit running so that path never fires).
- Agent commits carry `Darren Jeppson <7977144+djeppson@users.noreply.github.com>` (accepted consequence, Q4).
- Full endpoint posture: [`docs/README.md`](./README.md) — Stack components table (Ollama `:11434`, Open WebUI `:8080`, SearXNG `:8411` unaffected by this deployment).

**Verified on dj7900, 2026-12-11:** unit active; journal clean; socket `srwxrwx---`; `:8081` loopback-only; one daemon + one provider; no rogue daemon. TUI end-to-end: session thread `cc0a3997…` loaded as `jeppson` without sudo; `hello` → model reply — the provider → Ollama `qwen4:35b-a3b` path works. RAP config empty ("Neither local nor user RAP configs exist, using empty config"). Agent-commit identity (Q4) not yet proven by an agent-made commit.

## Rollback

```console
sudo systemctl disable --now infinity-agent.service
rm ~/.infinity                                  # the symlink
mv ~/.infinity.pre-infinity-agent ~/.infinity    # restore the old direct-install state
```

The old direct-install daemon can then run as `jeppson` exactly as before (a bare `infinity` auto-spawns it). The `infinity-agent` user/group may stay (inert) or be removed later (`sudo userdel infinity-agent; sudo groupdel infinity` after removing `jeppson` from the group).

## Traps

- **CWD-relative state:** the CLI creates `.infinity/cli.log` (or `acp.log`) relative to CWD for non-daemon commands — `WorkingDirectory=/home/infinity-agent` keeps them out of random shells' CWDs. A bare `infinity` run by `jeppson` from any CWD drops a `.infinity/` dir there; harmless, but notice it when triaging.
- **Rogue daemon:** two daemons fight over `daemon.sock` — stop the direct-install one before deploying; keep the unit enabled so the TUI never auto-spawns a rival.
- **Socket permissions:** connect() requires write on the socket; if `jeppson` gets `EACCES`, check `UMask=0007` is actually applied (`systemctl show infinity-agent -p UMask`) and that group membership is active in the current session (re-login after `usermod`).
- **Context window:** `IA_CONTEXT_WINDOW` is the compaction (~¾) hook — declare Ollama's **actual** `num_ctx`, not the model's theoretical max. It must track `OLLAMA_CONTEXT_LENGTH` in `podman-compose.yml`; change one, change both.
- **Version skew:** TUI and daemon must be the same `infinity` version; re-copy to `/usr/local/bin` after any upgrade.
- **bundled-web packaging gap:** the crates.io `infinity-daemon` publish omits `infinity-ui`/`infinity-web` + `package-lock.json`; with `--features bundled-web`, its `build.rs` runs `npm ci` against sibling dirs that don't exist in the registry layout → EUSAGE panic. The pinned install must come from the git tag (step 4); upstream docs say the same ("bundled-web keeps `--git`").
- **`providers.json` is mandatory:** the daemon refuses to start without it; pre-create it before first start (see the **State** deployment step).
- **The `:8081` WS surface has no application-layer auth:** verified in upstream `infinity-daemon/src/ws_handler.rs` — any WebSocket upgrade request is accepted (no token, no Origin check). The only boundary is the bind address, so `INFINITY_WS_BIND=127.0.0.1` is the whole trust boundary: never rebind to a routable address without adding auth.
- **systemd `Environment=` values with spaces must be quoted:** unquoted, systemd splits the line on whitespace — `Environment=JJ_USER=Darren Jeppson` parses as `JJ_USER=Darren` plus a discarded `Jeppson` token (warning `Invalid environment assignment, ignoring`, unit still starts → **silent** truncation of the Q4 identity). Use `Environment="JJ_USER=Darren Jeppson"`. Found 2026-12-11 in the unit file above before the first start.
- **RAP tools need the daemon's PATH (split-user trap):** `infinity rap install --user` puts the `sandbox-local` binary in *jeppson's* `~/.cargo/bin`, but the daemon runs as `infinity-agent` under a unit whose `PATH` omits it, so `sh -c "sandbox-local"` exits 127 → empty toolset (the session reports "no shell or filesystem access"). Fixed 2026-12-11 by option B: `Environment=PATH=/home/jeppson/.cargo/bin:…` in the unit (robust across future `cargo install` RAP tools; `install -m 755 … /usr/local/bin` is option A). The daemon NULs the child's stderr (`spawn_rap_server`, `Stdio::null()`), so a failed boot surfaces only as `Warning: failed to start RAP server: server exited before emitting port` — reproduce with stderr visible to see the cause.
- **RAP boot panics if the session repo's `.infinity` isn't group-writable:** `sandbox-local`'s first acts are `create_dir_all(<cwd>/.infinity/sandbox).ok()` then `File::create(…/sandbox/rap-sandbox.log).expect(…)` (`main.rs:38,44`). The daemon's `UMask=0007` makes any `.infinity` it creates `0750` (group-no-write), and a pre-existing group-no-write `.infinity` (the group-RO `ia` repo; critter's `drwxr-sr-x`) blocks it too. The `create_dir_all` result is `.ok()`-discarded, so the nested `File::create` then fails with **ENOENT** (`Os{code:2}`, *not* EACCES — the *parent* is missing) and `.expect()` panics → empty stdout → the **same** `server exited before emitting port` warning as the PATH case, but invisible in the TUI. Two tiers: immediate `sudo chmod g+w <repo>/.infinity` (the daemon, as owner, then writes `sandbox/` for the rest of the boot); robust = the default-ACL follow-up in **Follow-ups** (`setfacl -d -m g::rw <repo>` + mask) so future `.infinity`/`sandbox` inherit group-rw — the default ACL does not retro-fix existing dirs, so the immediate `chmod` still stands for the current repo. Confirmed 2026-12-17 on critter (`test -w …/critter/.infinity` → `NOT-WRITABLE`; repro panic at `main.rs:44`); the robust tier is the default-ACL follow-up in **Follow-ups**.

## Upstream architecture notes (mined from the superseded containerization handoff, 2026-12-11)

Facts about upstream Infinity 0.2.0 recorded here so they survive digestion of the scratch handoffs. All re-derivable from the `~/projects/infinity` clone (reference only).

- **VCS sandbox model:** Infinity auto-detects per repo — jj workspace if `.jj` is present, else git worktree; the working copy is never touched. The Linux sandbox backend is Bubblewrap (`bwrap`) — the fact the sandboxing follow-up below builds on.
- **Provider contract (pinned from 0.2.0):** `providers.json` = `{"<id>": {"command": [...], "crate_name"?, "git"?, "path"?}}`; hand-written entries need only `command`. The daemon spawns each provider command with **inherited env** (no `.env_clear()`). First model of first provider = the daemon's default model. Wire protocol: newline-delimited JSON over a unix socket; the provider binary prints its socket path as the **first stdout line**; `ListModels` → one `Models`/`Error`; `InvokeModel` → `InvokeStarted` + zero or more `Chunk`s + final `StreamEnd` (mid-stream errors arrive as `Chunk(Err)`). `ModelEntry { model_id, display_name, context_window, max_output_tokens, supports_image_input }`.
- **Why `ia-provider-openai` exists:** no OpenAI-compatible provider ships upstream (only `infinity-provider-bedrock`). It pins rig 0.31's classic `CompletionsClient` because rig's default client speaks the Responses API while Ollama serves classic `/v1/chat/completions`.

## Follow-ups (optional, not blocking)

- systemd hardening on the unit (`NoNewPrivileges=`, `ProtectSystem=`, `PrivateTmp=`, `ReadWritePaths=`) — the ownership boundary is the isolation model today; sandboxing is a later increment that must not break the socket/symlink paths.
- Default ACLs instead of umask discipline for the shared repos (`setfacl -d -m g::rw …` + mask) — removes the human-factor trap.
- `machine/dj7900/` inventory entry — **done 2026-12-11** ([`machine/dj7900/infinity-agent.md`](../machine/dj7900/infinity-agent.md), pending commit).
- Agent-commit identity proof (Q4) — deferred by user decision 2026-12-11 ("the agent will need to be provided with tools first"); the Verification checklist line above is the pending proof.

## Security Review (sec-review · 2026-12-11)

Digestion exit gate over the post-removal artifacts (this runbook, `machine/dj7900/infinity-agent.md`, the unit, the `ia` provider commit). Result: `ESCALATE — cleared by user decision (2026-12-11)`; the cleared record persists and is never rewritten as PASS.

- SE (credentials & secrets): complete — no findings.
- NE (network/SSH exposure): complete — 1 advisory High, recorded in Traps above (WS surface auth mechanism).
- CP (code unsafe patterns): complete — no findings.
- SO (trust surface): complete — 2 Criticals, both cleared by user decision:
  - Q4 jj identity (agent commits carry the user's identity, audit trail indistinguishable by design) — cleared: the user views the agent as a tool for their work and wants agent-made changes attributed to them (explicit delegation decision).
  - RW self-config trust anchor (agent-writable permission config, post-hoc diff gate) — cleared: accepted residual of the pre-existing opencode container pattern (`docs/opencode-container.md`); not introduced by this deployment.
