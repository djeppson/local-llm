# Handoff: OpenCode `ultravision` provider — Qwen4 via Splash

**Goal:** Make Qwen4-35B-A3B available in OpenCode as the **`ultravision` provider** (live config `opencode/opencode.json`, which is `~/.config/opencode` via symlink — editing it hot-reloads into every session on this machine) with optimal settings, now that Splash serves the model on ultravision. Small, focused task — no server-side work.

**State: active 2026-12-12** — user overrode the dependency ("I want the OpenCode provider config"); digestion gate removed by user fiat, do not re-raise unless user does.

**Decisions locked 2026-12-12 (user-approved, config persisted):** context 131072 (conservative); vision declared (`capabilities.input: ["text","image"]`); baseURL hostname form `http://ultravision:8000/v1`; top-level default model stays `ollama/qwen4:35b-a3b` until ultravision stabilizes; key placed in `opencode/.env` (line present, value never displayed), provider declares `"env": ["SPLASH_API_KEY"]`.

**ultravision-side DONE 2026-12-12:** `--allowed-host ultravision` added to the LaunchAgent plist; bootstrap EIO saga was a truncated file on disk (a pasted command had clobbered it; restored via vi) — after restore, `launchctl bootstrap` succeeded. **Verified from the dj7900 container:** hostname-form `http://ultravision:8000/v1/models` → HTTP 200 with Bearer auth, and chat completion → `pong`. Hostname baseURL path is live end-to-end.

**Pending before this is done:** ~~nothing~~ — **ALL VERIFIED 2026-12-12.** Container recreated; `SPLASH_API_KEY` present in server process env (name-only check); hostname-form `/v1/models` → 200 with auth; chat completion → `pong`; model visible via OpenCode (`ultravision/mlx-community/Qwen4-35B-A3B-4bit`); real completion through the provider chain (`opencode run -m ultravision/...` → `pong`). Localhost check on ultravision green → `--allowed-host` is additive (localhost clients unbroken). **Task complete; commit pending user review.**

## Starting context (reference, don't re-derive)

- The `providers.ultravision` block in `opencode/opencode.json` already exists but is **stale**: it predates Splash — name says "ultravision (vllm-metal)", models are the two Qwen3.8-27B entries. The live server is now **Splash 1.8.0** serving `mlx-community/Qwen4-35B-A3B-4bit` (262144 ctx, `vision: true`, reasoning efforts low/high/xhigh, server default effort **high**). Server facts + serve flags: [`machine/ultravision/README.md`](../machine/ultravision/README.md); work record: the qwen4 handoff above.
- The provider uses `@opencode/ai/providers/openai-compatible` (same as the `ollama` provider block) — the OpenAI-compatible shape is proven in this file; mirror the existing entry style.
- Auth: the Splash endpoint requires the bearer key. **The key must not land in a git-tracked file.** `opencode/.env` exists (mode 600) and `opencode/.gitignore` exists — check what's ignored there before deciding where the key lives (env file vs shell env vs elsewhere). Raise the choice, don't assume.

## Decision points to grill (one at a time)

1. **API key placement** — git-tracked `opencode.json` is off the table for the secret; evaluate `.env` / env injection and pick deliberately.
1. **Model entry shape** — context limit to advertise (server supports 262144; the ollama entries cap at 64–96k — what's optimal for this provider?), `max_completion_tokens`, default `reasoningEffort` (server default is `high`; the deferred benchmark handoff's first baseline failed because reasoning ate the budget — consider a lower default), vision capability declaration.
1. **Provider identity** — rename "ultravision (vllm-metal)" → Splash-era name; baseURL currently `http://ultravision:8000/v1` (hostname form) vs the LAN IP form `http://192.168.7.11:8000/v1` used for verification.
1. **Top-level default model** — currently `ollama/qwen4:35b-a3b`. User may or may not want the session default switched to the ultravision model; ask, don't assume.

## Explicitly out of scope (user deferred 2026-12-12)

- Running **additional models** concurrently (Splash multi-model serving or an additional server) — user called the ask premature; revisit separately when wanted. Do not expand this handoff to cover it.

## Suggested skills

- `grill-me` — the decision points above are real forks; walk them one at a time before persisting the live config.
- `handoff-lifecycle` — digestion when done (sec-review exit gate on removal).

## Findings (2026-12-12, verified from this container)

- **Splash Host-header validation:** `http://ultravision:8000/...` (hostname form) is **rejected** — 403 "Host ultravision is not allowed; restart the server with --allowed-host ultravision". The **LAN IP form `http://192.168.7.11:8000/v1` passes** (reaches auth layer: 401 "invalid or missing API key" without key). So baseURL should be the IP form — zero server-side changes; the alternative (add `--allowed-host` to the LaunchAgent on ultravision) touches another machine's live stack.
- **API-key plumbing already exists:** compose `opencode` service has `env_file: ./opencode/.env` (gitignored via root `.gitignore` `.env` pattern; file mode 600, currently holds only `OPENCODE_PASSWORD`). Adding `SPLASH_API_KEY=` there lands it in the container env with zero new plumbing. Provider block can declare `"env": ["SPLASH_API_KEY"]` (schema-supported on both `provider`/`providers` shapes) so OpenCode resolves auth from env, keeping the secret out of the git-tracked `opencode.json`. The key value itself lives only on ultravision (plist) — user copies it in; no SSH path from this container.
- **Schema note:** the top-level singular `provider` key is marked deprecated in `https://opencode.ai/config.json` (successor: plural `providers`), but the current file's shape still validates and works; mirror the existing style rather than migrating mid-task.
- **Reasoning efforts on Splash:** low/high/xhigh — **no `medium`**. The stale ultravision block's `"reasoningEffort": "medium"` entries are invalid against this server.
