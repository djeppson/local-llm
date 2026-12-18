# infinity-agent — Infinity Code daemon (dj7900)

Hydro Infinity Code (agentic coding tool) runs as a dedicated system user `infinity-agent` (uid 956, group `infinity`), isolated from `jeppson`'s home by **ownership boundaries** — no container, no namespaces. The formal runbook, decisions table, unit file, and rollback live in [`docs/infinity-agent-user.md`](../../docs/infinity-agent-user.md); this entry is the inventory pointer.

## Live surface

- **Unit** — `/etc/systemd/system/infinity-agent.service` (system; audited via the repo-root `infinity-agent.service` symlink, same pattern as `nginx-local.service`). `ExecStart=/usr/local/bin/infinity daemon`; CLI pinned to 0.2.0 via git tag `infinity-agent-cli-v0.2.0` (crates.io publish cannot satisfy `--features bundled-web` — missing UI sources).
- **State** — `/home/infinity-agent/.infinity` (`daemon.sock` mode `0770` via unit `UMask=0007`, `providers.json`). The TUI client connects as `jeppson` through the `~/.infinity` → `/home/infinity-agent/.infinity` symlink (socket path resolves via `home_dir()`); no sudo for routine ops.
- **Provider** — out-of-process child `ia-provider-openai` (built in place from `~/projects/ia`, `crate-split` branch), spawned by the daemon with inherited env; `ia-core::Config::from_env` (in the unit) is the single env boundary.
- **WS surface** — `127.0.0.1:8081` (default 8080 is taken by Open WebUI).

## Boundary mechanics

- Shared group `infinity`: `infinity-agent`'s primary group; `jeppson` a supplementary member (**new login required after `usermod`**).
- `~/projects` group-RW + setgid inheritance; `ia` is group-**RO** (`chmod -R g-w` strip) — the agent reads provider source, only the human builds it.
- `/home/jeppson` is `o+x` (traversal-only, no listing) — required so `infinity-agent` can reach the provider binary under `~/projects/ia/target/release/`.

## Change discipline

- `IA_CONTEXT_WINDOW` (unit) must track `OLLAMA_CONTEXT_LENGTH` (`podman-compose.yml`) — change one, change both.
- TUI client and daemon must stay the same version; after any `cargo install` upgrade, re-copy the binary to `/usr/local/bin` and restart the unit.
- Two daemons fight over `daemon.sock` — keep the unit enabled so a bare `infinity` run as `jeppson` never auto-spawns a rogue daemon.
- **RAP tools (`sandbox-local`) need a group-writable `.infinity` + the daemon's PATH:** sessions in a group-no-write repo (the group-RO `ia`; critter's `drwxr-sr-x` `.infinity`) boot-fail *silently* — `server exited before emitting port` (root cause NULled). Immediate `sudo chmod g+w <repo>/.infinity`; robust = the default-ACL follow-up (`setfacl -d -m g::rw <repo>` + mask, see runbook §Follow-ups). PATH is fixed in the unit (`Environment=PATH=…/jeppson/.cargo/bin`). Full detail + the `UMask=0007` cause: runbook §Traps.
