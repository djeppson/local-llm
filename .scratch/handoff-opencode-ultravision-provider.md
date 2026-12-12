# Handoff: OpenCode `ultravision` provider — Qwen4 via Splash

**Goal:** Make Qwen4-35B-A3B available in OpenCode as the **`ultravision` provider** (live config `opencode/opencode.json`, which is `~/.config/opencode` via symlink — editing it hot-reloads into every session on this machine) with optimal settings, now that Splash serves the model on ultravision. Small, focused task — no server-side work.

**State: new — dependent, not active.** Per user decision 2026-12-12, this starts **after [`handoff-qwen4-ultravision.md`](handoff-qwen4-ultravision.md) is complete** (checkpoint commit → key persistence across reboots → digestion). Do not begin until that handoff is digested.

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
