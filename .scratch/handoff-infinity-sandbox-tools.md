# Handoff — Infinity Code sessions report "no shell or filesystem access" (critter test)

**Goal:** An Infinity Code session tested against the `critter` repo reported "it turns out this session doesn't have shell or filesystem access" even after the user fixed a missing-tools problem with `infinity rap install --user --crate sandbox-local`. This handoff exists to finish the diagnosis on the host, apply the fix, verify, and record the trap so sandbox-local's tools (`execute_command`, `read_file`, `edit_file`, `grep`, …) actually reach sessions.

**State:** Diagnosis complete at source level (read-only; no files modified). Fix **not applied**. Next: user runs the host-side confirmation commands (below), then applies the chosen fix option, verifies with a fresh session, and we record the trap in the knowledge base.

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

**Step 1 — confirm on the host** (user runs):

- `sudo -u infinity-agent sh -c 'command -v sandbox-local'` → expect empty (confirms PATH)
- `sudo -u infinity-agent test -x /home/jeppson/.cargo/bin/sandbox-local && echo reachable` → confirms the daemon *could* execute it if it found the name
- `command -v bwrap`
- In the TUI, watch daemon Info lines: `Loaded N RAP tool(s)` vs `Warning: failed to start RAP server: …`

**Step 2 — fix** (user's choice):

- **A (matches existing infinity-binary pattern):** `sudo install -m 755 /home/jeppson/.cargo/bin/sandbox-local /usr/local/bin/sandbox-local`. Consistent with how `/usr/local/bin/infinity` is handled; downside: re-copy after any `infinity rap update`.
- **B (fixes every future RAP tool at once):** add `Environment=PATH=/home/jeppson/.cargo/bin:/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin` to the unit. Robust against `rap update`, but a live-unit change (sudo + `systemctl restart infinity-agent`) that couples the unit to jeppson's home.

**Step 3 — verify:** restart the daemon (also clears stale per-session caches), start a **fresh** TUI session, re-run the list-files request. Old sessions stay broken until shutdown/archive/restart. Verify per `docs/infinity-agent-user.md` Testing/Verification.

**Step 4 — record:** add the trap to `docs/infinity-agent-user.md` (Traps section) and the machine note, per repo pattern. Propose edits; user reviews diff and commits (propose-and-review policy).

## Open question for the user

Were the post-install retries in the **same** TUI session or a new one? Same-session → cache also in play; brand-new session failing → purely PATH. Settled by Step 1 in 30 seconds.

## Suggested skills

- `grill-me` — if the fix choice (A vs B) or unit-file change needs a stress-test before the user applies it.
- `handoff-lifecycle` — for digesting this handoff once the fix lands (sec-review exit gate applies at digestion; this touches a live systemd unit, so run it unless the user waives).
