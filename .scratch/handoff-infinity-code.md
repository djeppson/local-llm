# Handoff: Infinity Code in the local-llm stack

**Goal:** figure out how to run Infinity Code (Hydro's agentic coding tool, `/home/jeppson/projects/infinity`) in the local-llm stack as an alternative to or augmentation of opencode, with inference from dj7900's Ollama (`:11434`) rather than the default Bedrock. The `ia` project (`/home/jeppson/projects/ia`) is a POC/sandbox for getting familiar with the tooling — its provider wiring is the reference implementation, not the deliverable.

**State:** grilling session in progress (grill-me, one question at a time). Q1 (deployment shape) and Q2 (provider home) resolved. Next: image strategy, then remaining branches.

## What exploration established (facts)

### Infinity Code architecture

- Surfaces: CLI (`infinity`, crate `infinity-agent-cli`), background daemon, out-of-process model providers, optional bundled web UI. TUI, daemon mode, and web UI all share one daemon.
- Daemon state lives under `~/.infinity/` (`infinity-protocol/src/lib.rs`): `daemon.sock`, `daemon.pid`, `providers.json`, `remotes.json`, `daemon.log`, sessions. Direct mode (`infinity --local`) also creates a cwd-relative `.infinity/` for CLI logs (that is the `ia/.infinity/cli.log` observed).
- **Providers are separate processes** the daemon spawns, registered in `~/.infinity/providers.json` (JSON map: provider id → `{command, crate_name?, git?, path?}`). Wire protocol: newline-delimited JSON over a unix socket; the provider binary prints its socket path as the **first stdout line** (`infinity_provider_protocol::remote::serve_provider`). Order matters: first model of first provider is the default. The daemon reads providers.json at startup (`infinity daemon restart` after edits).
- **No Ollama/OpenAI-compatible provider exists in the infinity repo** — only `infinity-provider-bedrock`. Making Ollama available requires building a small provider binary. The `ia` POC already proves the core wiring: rig classic `CompletionsClient` (pinned because rig 0.31's default client speaks the Responses API while Ollama serves classic `/v1/chat/completions`) + `infinity_provider_rig::RigCompletionModel` + `SingleModelProvider`. A provider-process version of that is the `ia` provider code plus a `serve_provider` main.
- Env knobs found in code: `INFINITY_WS_PORT` / `INFINITY_WS_BIND` (web UI; defaults **8080** / 127.0.0.1 — **collides with Open WebUI**), `RUST_LOG` (daemon client). Providers are configured only via providers.json — no env path.
- Sandbox model: the agent edits in a **jj workspace or git worktree** (auto-detected per repo); the working copy is never touched. On Linux the sandbox uses Bubblewrap (`bwrap`) — `sandbox-local` needs it installed (system package or built from source).
- Docs in-repo: `infinity/docs/docs/infinity-code/` (overview, model-providers, configuring-mcp, rap-servers, background-agents) and `infinity/docs/docs/infinity-runtime/model-providers.md` (the "Writing a provider" guide).

### Stack facts (local-llm)

- Ports in use: 8411 SearXNG, 11434 Ollama, 8080 Open WebUI, 4096 opencode-agent.
- opencode-agent container precedent (`docs/opencode-container.md`): `network_mode: host`, loopback-only binds, per-repo RW mounts (`~/projects/<repo>` → `/root/projects/<repo>`), rootless uid mapping, standing rule: agent never touches the container runtime — human applies/verifies.
- Ollama serves `OLLAMA_CONTEXT_LENGTH=96000` (compose). Context-window trap (recorded in `ia/AGENTS.md`): `ModelEntry.context_window` is the compaction (~¾) hook — declare the `num_ctx` Ollama actually serves, not the model's theoretical max.

## Decisions (grilling)

- **Q1 — deployment shape: APPROVED (user, 2026-12-09).** Daemon runs as a compose service mirroring the opencode-agent pattern: `network_mode: host`, loopback-only binds, per-repo RW mounts, state dir bind-mounted to a host path so the host TUI connects as a thin client over the shared `~/.infinity/daemon.sock`. Host TUI is the primary interface; bundled web UI optional on a non-colliding port (suggested 8081 via `INFINITY_WS_PORT`/`INFINITY_WS_BIND` — not yet fixed).
- **Q2 — provider home: DECIDED (user, 2026-12-09): (c) new workspace member in `ia`** (e.g. `crates/ia-provider-openai`, generic env-driven OpenAI-compatible). Fork ruled out — extension model is out-of-tree by design; `ia` consumes infinity crates from crates.io (0.2.0, zero path deps), decoupled from the local upstream clone. Reversible → standalone repo later if it grows. Costs accepted: `ia` role grows to "extensions + POCs"; workspace clippy guardrails apply to the new crate.

## Open branches (grilling queue)

1. **Provider registration + `ModelEntry` fields** (Q2 follow-on) — `infinity provider install --path` vs hand-written providers.json; `context_window` (= Ollama `num_ctx` trap), `max_output_tokens`, `supports_image_input`.
1. **Repo mount set** — which repos Infinity Code may edit. opencode mounts local-llm, infinity, critter, ia. Sandbox worktrees are created inside mounted repos → host-visible.
1. **Image strategy** — extend `agent-image/` or a new derived image. Needs: Rust toolchain (build CLI + provider from the local infinity checkout), ripgrep, jj (optional), bubblewrap (Linux sandbox), node (only if bundled web UI).
1. **Web UI** — include or skip; port; loopback-only per precedent.
1. **State persistence** — host path for `~/.infinity`; session durability; daemon.log location.
1. **Relation to opencode** — augmentation vs replacement; resource contention (two agent stacks against the same Ollama; KV-cache/context pressure).
1. **Ports/naming** — pick free ports; document in compose + README Testing/Verification.
1. **VCS sandbox** — jj vs git per repo; whether jj belongs in the image.

## Suggested skills

- **grill-me** — continue the one-question-at-a-time interview over the open branches.
- **handoff-lifecycle** — state management and digestion of this handoff.
- **sec-review** — digestion exit gate (default, waivable by user).
- **aws-posture** — only if AWS surface appears (ia README mentions future AWS integration; not part of the local-shape decisions so far).

## Key paths

- `/home/jeppson/projects/infinity` — framework; `docs/docs/infinity-code/model-providers.md`, `docs/docs/infinity-runtime/model-providers.md`, `crates/infinity-provider-{protocol,rig,bedrock}`, `crates/infinity-daemon`, `crates/infinity-agent-cli`.
- `/home/jeppson/projects/ia` — POC: provider wiring (`crates/ia-core/src/provider.rs`), env boundary (`config.rs`, `IA_*` vars), context-window trap notes in its AGENTS.md.
- `podman-compose.yml`, `docs/opencode-container.md`, `agent-image/` — live stack + container precedent.
