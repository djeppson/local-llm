# Handoff — Infinity Code sessions report "no shell or filesystem access" (critter test)

**Goal:** An Infinity Code session tested against the `critter` repo reported "it turns out this session doesn't have shell or filesystem access" even after the user fixed a missing-tools problem with `infinity rap install --user --crate sandbox-local`. This handoff exists to finish the diagnosis on the host, apply the fix, verify, and record the trap so sandbox-local's tools (`execute_command`, `read_file`, `edit_file`, `grep`, …) actually reach sessions.

**State (2026-12-12):** Step 1 host confirmation **done** — PATH hypothesis **confirmed**: `sudo -u infinity-agent sh -c 'command -v sandbox-local'` → empty, exit 1; `test -x /home/jeppson/.cargo/bin/sandbox-local` as infinity-agent → reachable (home traversal fine); `bwrap` present at `/usr/bin/bwrap` (hypothesis 3 eliminated). Decision: **option B** — `Environment=PATH=` in the unit (user expects lots of future RAP tool work). User then reported the TUI warning `failed to start RAP server: server exited before emitting port` — **whether the unit change was applied + daemon-reload + restart is unconfirmed**. This exact string is ambiguous by design: it appears both when `sh -c "sandbox-local"` can't find the binary (sh exits 127 → empty stdout) and when the binary is found but dies before its first stdout line — the daemon **discards the child's stderr** (`spawn_rap_server`, rap_servers.rs: `Stdio::null()`), so the real error is invisible in the TUI. Early-exit paths in sandbox-local `main()` before the `{"port": N}` println: `File::create(<cwd>/.infinity/sandbox/rap-sandbox.log).expect(...)` panic if the session repo isn't writable by infinity-agent (e.g. a session in the group-RO `ia` repo), or the `TcpListener::bind` error. **bwrap is NOT involved at boot** — only at command execution. Next: host triage — (1) `systemctl show infinity-agent -p Environment` (did the unit env land?), (2) manual spawn repro with stderr visible, (3) check `<repo>/.infinity/sandbox/` + journal. Then Step 4 record.

## Topology facts a fresh agent needs

- Infinity daemon runs on host **dj7900** as system user `infinity-agent` (systemd system unit `/etc/systemd/system/infinity-agent.service`; repo symlink at `local-llm/infinity-agent.service`). TUI runs as `jeppson`; `~jeppson/.infinity` is a **symlink** to `/home/infinity-agent/.infinity`, so user-level `rap.json` is shared — a `rap install` as jeppson is visible to the daemon.
- The diagnosing agent session runs inside the OpenCode agent container (uid 0) and **cannot reach the host daemon** — host-side commands must be run by the user.
- Source clone: `/root/projects/infinity` @ `ade70fe` (2026-11-26); relevant files verified identical to the `infinity-daemon-v0.2.0` tag, matching the pinned 0.2.0.
- Host runbook for this setup: `docs/infinity-agent-user.md`; inventory pointer: `machine/dj7900/infinity-agent.md`.

## Mechanism (verified from source, in `/root/projects/infinity`)

1. `infinity rap install --user` runs `cargo install sandbox-local` (binary lands in **jeppson's** `~/.cargo/bin`) and writes a `ToolsetCommand { command: "sandbox-local" }` entry into user-level `~/.infinity/rap.json` (`crates/infinity-agent-cli/src/install.rs`).
1. The daemon merges cwd-local `.infinity/rap.json` with the user-level one (`crates/infinity-daemon/src/config.rs::load_merged_rap_config`). Config side is fine.
1. `SessionRapManager::get_or_init` (`crates/infinity-daemon/src/rap_servers.rs`) resolves and **caches the toolset once per session** in daemon memory; idle shutdown keeps the cache — only session shutdown/archive (`evict_session`) or a daemon restart re-resolves. **`rap install` never refreshes a live session.**
1. The daemon boots each configured server via `sh -c "<command>"` with the **daemon process's** environment. Under the systemd unit that user's PATH is `/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin` — **`/home/jeppson/.cargo/bin` is not on it** → `sandbox-local` not found → boot fails → empty toolset. This is the leading hypothesis: a trap specific to the split-user topology (upstream assumes daemon and CLI are the same user).
1. Corroborating evidence visible from the container: `critter/.infinity/` holds only an empty `cli.log` and **no `sandbox/` dir** — sandbox-local creates `sandbox/rap-sandbox.log` as its first act, so the server process has never successfully started.
1. Secondary: sandbox-local sandboxes commands via `bwrap` on Linux (enabled by default); confirm it exists. Its `build.rs` can build bwrap from source if missing (needs git, cc, libcap dev).

## Hypotheses, ranked

1. **PATH** — daemon (as `infinity-agent`) cannot find `sandbox-local` in jeppson's cargo bin. Leading; explains everything.
1. **Stale cached empty toolset** — a session created before the install keeps its empty cache for its lifetime.
1. **bwrap missing** at runtime.

Both 1 and 2 converge on the same plan; hypothesis 1 predicts a brand-new session still fails.

## Plan (presented to the user, awaiting confirmation)

**Step 1 — confirm on the host** (user runs) — **DONE 2026-12-11: PATH confirmed (exit 1, empty); binary reachable as infinity-agent; bwrap present**:

- `sudo -u infinity-agent sh -c 'command -v sandbox-local'` → expect empty (confirms PATH)
- `sudo -u infinity-agent test -x /home/jeppson/.cargo/bin/sandbox-local && echo reachable` → confirms the daemon *could* execute it if it found the name
- `command -v bwrap`
- In the TUI, watch daemon Info lines: `Loaded N RAP tool(s)` vs `Warning: failed to start RAP server: …`

**Step 2 — fix** — **DECIDED 2026-12-11: option B** (user: "likely focus on a lot of tool work" → B fixes every future cargo-installed RAP tool at once):

- **A (matches existing infinity-binary pattern):** `sudo install -m 755 /home/jeppson/.cargo/bin/sandbox-local /usr/local/bin/sandbox-local`. Consistent with how `/usr/local/bin/infinity` is handled; downside: re-copy after any `infinity rap update`.
- **B (fixes every future RAP tool at once):** add `Environment=PATH=/home/jeppson/.cargo/bin:/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin` to the unit. Robust against `rap update`, but a live-unit change (sudo + `systemctl restart infinity-agent`) that couples the unit to jeppson's home.

**Step 3 — verify:** restart the daemon (also clears stale per-session caches), start a **fresh** TUI session, re-run the list-files request. Old sessions stay broken until shutdown/archive/restart. Verify per `docs/infinity-agent-user.md` Testing/Verification.

**Step 4 — record:** add the trap to `docs/infinity-agent-user.md` (Traps section) and the machine note, per repo pattern. Propose edits; user reviews diff and commits (propose-and-review policy).

## Open question for the user — settled 2026-12-11

Moot: the daemon restart in Step 3 clears every cached toolset regardless, and PATH is confirmed as the blocker by Step 1.

## Suggested skills

- `grill-me` — if the fix choice (A vs B) or unit-file change needs a stress-test before the user applies it.
- `handoff-lifecycle` — for digesting this handoff once the fix lands (sec-review exit gate applies at digestion; this touches a live systemd unit, so run it unless the user waives).
