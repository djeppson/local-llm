# OpenCode agent container

The OpenCode agent itself runs in the compose stack: container `opencode-agent` (`podman-compose.yml` service `opencode`, derived image in `agent-image/`). Cutover completed and verified 2026-12-06 (state-dir backup taken; browser-pairing redemption confirmed; reboot-durability confirmed). This note is the durable record of the architecture, the decisions behind it, and the operational findings from the cutover; the working handoff is digested against it.

## Topology

- **Server** — container `opencode-agent`, `serve --hostname 127.0.0.1 --port 4096`, `network_mode: host`. Host networking is forced by the Ollama (`:11434`) and SearXNG (`:8411`) loopback binds — a bridge container can't reach them without reconfiguring live services. Egress = host scope, same as the host agent today (no regression). Loopback-only bind: reachable from host clients (TUI, browser) only — not LAN-reachable.

- **Client** — the host TUI is a thin client: every session, tool execution, and path resolution happens in the container. Client 2.4.2 ↔ server 2.4.4 verified at cutover (2026-12-06); no skew problems observed in the 2.4.x series. Client auth: `OPENCODE_PASSWORD` supplied in the launch env (server-side `opencode/.env`, gitignored).

- **Client rewiring (host `~/.zshrc`, user-applied)** — a zsh function, not an alias (alias-in-alias recursion needs care):

  ```zsh
  opencode() { command opencode --server http://127.0.0.1:4096 "$@"; }
  export OPENCODE_PASSWORD="$(grep '^OPENCODE_PASSWORD=' ~/projects/local-llm/opencode/.env | cut -d= -f2-)"
  ```

  Extraction is by key, not whole-file: a bare `cut -d= -f2-` emits every line's value field, so the first second variable in `.env` silently corrupts the export. This bit us 2026-12-12 when a `SPLASH_API_KEY` line landed and the host TUI started failing `rejected the password` (single-line password verified HTTP 200 on `/api/pair`, two-line value 401 — same day).

  Whether the client needs the password env at all (vs. the server accepting loopback unauthenticated) is untested — the proven-working path includes it.

- **Single writer** — the container service is the sole writer of `~/.local/share/opencode` (bind-mounted at `/root/.local/share/opencode`). The host service is durably disabled (`opencode service set disabled true`). The spawn trigger was client auto-spawn (every client discovers/starts the shared background service), not a unit — no autostart entry is needed. Residual: a bare `opencode` from an un-rewired shell still starts a standalone private server writing the same DB; the shell rewiring is the real single-writer guard.

- **Rootless mapping** — container root ↔ host uid 1000 (host user `jeppson`); same pattern as the ollama store — no ownership dance needed.

## Isolation model (the point of the exercise)

Container + mounts **is** the isolation unit: OpenCode's own model is in-process policy only, no OS sandbox (vendor-blessed pattern: official Docker image + `serve`).

- **Per-repo mounts** — `local-llm`, `critter`, `ia` at `/root/projects/<repo>` (RW). Adding a repo = one deliberate compose edit. The mount set is the hard boundary between repos under any permission posture.

- **No container runtime access** — no podman socket, no podman/nerdctl in the image. Mounting the socket would be a full runtime pass and would let the agent escape its own boundary. Standing rule (Q4): the agent may edit compose/repo files; **applying and verifying runtime changes (restarts, `podman ps`, endpoint checks) is human-executed** — the agent yields exact commands, the user runs them. "The platform manages the agent, never the reverse."

- **AWS credentials** — carved-out artifact: `~/.aws/opencode/credentials` (host) → `/root/.aws/credentials:ro` (container). Never a view into the human's live files (`~/.aws/credentials` holds human SSO sessions; `~/.ssh` personal keys). Human and agent credentials never share a file. Extraction recipe (reusable for future credential phases): `awk '/^\[/{insec=($0=="[ai-agent]")} insec' ~/.aws/credentials > ~/.aws/opencode/credentials && chmod 600 …`. Verification: `AWS_SHARED_CREDENTIALS_FILE=… aws sts get-caller-identity --profile ai-agent` (`--credentials-file` is **not** a CLI 2.x flag — verified 2026-12-05).

- **Scratch** — container-private tmpfs `/tmp`: wiped on restart, zero host trace. Rust `target/` dirs live in the repo mounts; durable scratch dir is an explicit follow-on only if a need appears.

- **Config** — canonical address `~/.config/opencode`: on the host, a whole-directory symlink into the repo's `opencode/` dir; in-container, that same dir bind-mounted RW at `/root/.config/opencode`, presenting as a real directory. One directory behind every path form — same device:inode, link-shape checks prove nothing. The agent could loosen its own allowlist via RW config — same as today; git diff is the review gate (accepted trade-off, sec-review SO-1).

  Decisive identity check, runnable on either side (`-L` resolves the host-side symlink, a no-op on the container mountpoint):

  ```console
  stat -Lc '%d:%i %n' ~/.config/opencode ~/projects/local-llm/opencode
  ```

  Both lines must print the same device:inode — equality, not link shape, is the test.

  Consumption model: the on-disk dir is the delivery surface, not a reading interface — the `instructions` list in `opencode.json` injects the rule files, the `skill` tool activates skills. Reading `skills/` files directly as a loading substitute bypasses that machinery; the governing rule lives in user-wide AGENTS.md § "Skills and tool permissions".

- **Path bridge (S1)** — in-image symlink `/home/jeppson` → `/root` (Dockerfile, commented at the decision site). The host shell names repos `/home/jeppson/projects/<repo>`; compose mounts them at `/root/projects/<repo>`. The symlink makes host path strings resolve as-is, so `cd ~/projects/foo && opencode` keeps working and `opencode.json` keeps portable `~` paths (expanded per side: `/home/jeppson` host, `/root` container). Confirmed empirically 2026-12-06: the container server accepts and anchors client-supplied host path strings across the bridge.

## Permission posture (observed behavior)

- `external_directory` `*` = **ask** — settled 2026-12-06 by user decision (keep `*`=ask; the 2026-12-05 deny→ask revert was for visibility). Observed 2026-12-06: the ask shape presents a user-declinable TUI prompt; decline = hard abort (`The user declined this tool call`). Live inventory = `opencode.json` (single source of truth per AGENTS.md).
- Shell is path-blind regardless of posture: allow rules match command text only (`ls` on a sibling repo ran silently). V2 docs confirm shell external-directory gating is best-effort scanner inference — the mount set is the hard boundary.

## Browser pairing (operational findings, 2026-12-06)

- CLI `opencode pair` is hard-gated on the managed background service: with the service disabled (the single-writer guard) it errors `Pairing requires the background service; run \`opencode service unset disabled\` first`. The `.zshrc`function's injected`--server`is also rejected by the`pair` subcommand (`Unrecognized flag`) — bypass with `command opencode pair\`.
- Working route against the container server = server-side API: `POST /api/pair` with Basic auth (`opencode:$OPENCODE_PASSWORD`) → `{"code":…,"expires_in":300}`; redeem via `GET /auth/connect/{code}` (same link shape the CLI prints, retargeted at `:4096`). Issuance confirmed against `:4096`; redemption verified 2026-12-06 (200 + token).
- The Web UI is served by the same server (`GET /` → 200 SPA shell even unauthenticated; API enforces auth, 401 without creds).

## Image build facts (`agent-image/`)

- Base pinned to the explicit tag in `agent-image/OPENCODE_VERSION` — never `latest` (it tracks a stale V1, 1.19.6). Bump = edit that file + `./build.sh` + `./acceptance.sh`; build.sh rewrites the `podman-compose.yml` image tag as part of the build.
- In-image rustup default host triple is `x86_64-unknown-linux-musl` and the **only** installed target — plain `cargo build` can only yield musl statics (neither repo carries a `.cargo/config.toml`). Rust pinned 1.100.1; edition 2024 (critter) needs ≥ 1.85.
- Rust install is a checksum-verified `rustup-init` (no `curl | sh`): pinned `RUSTUP_VERSION`/`RUSTUP_INIT_SHA256` ARGs, immutable `archive/` URL, `sha256sum -c` fail-closed — the same pattern rust-lang/docker-rust uses for every official image. Bumps are deliberate edits; the hash must match the upstream sidecar (URL in the Dockerfile comment). `acceptance.sh` gate 0 checks `rustup --version` as a drift tripwire.
- Alpine's python3 has no ensurepip and no package provides one — `python3 -m venv` can never work in-image; the venv (`/opt/venv`, first on PATH) is built by apk's `py3-virtualenv`, which seeds pip from bundled wheels (offline).
- Trap: `py3-virtualenv` 21.3.3 (Alpine 3.24) imports `packaging` at load time but declares no dependency on it — `virtualenv /opt/venv` dies with `ModuleNotFoundError: No module named 'packaging'` (same shape as NixOS #587111). Fix: explicit `py3-packaging` in the apk layer (2026-12-08: verified end-to-end in-container).
- Python quality tools are version-pinned in the venv (2026-12-08 verified set): mdformat 1.0.0 + **mdformat-gfm 1.0.0** + **mdformat-frontmatter 2.2.0** + yamllint 1.38.0. mdformat-gfm is what provides `--compact-tables` — without it the AGENTS.md docs gate fails (`unrecognized arguments`). That was the 2026-12-08 breakage: the host setup had the plugin, the image shipped core mdformat only. mdformat-frontmatter is what keeps SKILL.md-style YAML frontmatter intact under the gate — without it the `---` fence parses as a thematic break + setext heading and the frontmatter is destroyed (verified 2026-12-08; plugin version requires Python ≥ 3.10, image ships 3.14).
- aws-cli: Alpine package (v2) with a pip fallback through the venv.
- Acceptance gates: gate 0 tooling (incl. functional mdformat `--compact-tables` **and frontmatter round-trip** checks — fail the build if the gfm / frontmatter plugins are missing); `critter` + `ia` build **and test** in-image; produced binaries statically linked against musl; host repo trees clean post-run (`CARGO_TARGET_DIR` keeps artifacts off the mounts).
- Host user `jeppson` = uid **1000**; container rootless mapping means container root writes land as host uid 1000.

## Accepted residuals

- Repo-local gitignored secrets (e.g. `core-config/.env`, `nginx-local/certs/`) live inside the mounted repos and are agent-visible — same exposure as the host agent. Per-repo mounts already limit this to the three mounted repos.
- Static `ai-agent` credential (sec-review SE-1): pre-existing user decision; session-bound credential is the possible end-state.
- RW self-config (sec-review SO-1): gate is post-hoc git diff.
- No `git fetch`/`pull` from the container — remotes are `git@github.com` SSH and `~/.ssh` is excluded by design. Human fetches on the host until the P4 deploy-key phase.
- Strong controls (egress policy, credential injection, sandbox lifecycle) belong to the user's unattended-agent platform (Hydro Infinity / `ia`) — deliberately not duplicated in the attended engineering context.

## Follow-ons (tracked)

- P4 deferred: Zed ACP integration or documented gap; SSH read-only deploy keys per repo (enables fetch); other credentials (`.hf-cli`, `.gnupg`, `.netrc`); egress proxy upgrade (forward-proxy allowlist via `HTTPS_PROXY`) if the threat model hardens.
- Host inventory note: `nginx-local` runs **rootful** (conmon paths `/var/lib/containers/...`) while the other four stack containers are rootless (`/home/jeppson/.local/share/containers`) — recorded in `machine/dj7900/containers.md`.

## Security review record (2026-12-04, PASS)

Complete run, no Critical findings; 6 advisory High findings, all addressed or accepted: SE-2 (credential smoke step — done, identity verified in-container), NE-1 (LAN-reachable bind — resolved: loopback-only `127.0.0.1`), CP-1/CP-2 (dual-writer race, no backup/rollback — resolved by cutover order: host service stopped before container start; backup + rollback procedure written), SE-1 and SO-1 accepted as standing trade-offs above.

## Security review record (2026-12-08, PASS)

Complete 4-area run after the CWE-78 fix (checksum-verified rustup-init): CP/NE/SO clean; SE fired 1 High — the static `ai-agent` credential (SE-1, accepted standing trade-off above), re-firing by wording match. No Critical findings.

## Rollback (historical — cutover complete)

Stop container → restore backup over the state dir → restart host service.
