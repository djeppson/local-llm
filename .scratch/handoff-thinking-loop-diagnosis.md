# Handoff — "thinking loop" agent behaviour: diagnosis

**Goal:** Diagnose why the agent gets stuck in a meta-reasoning loop (re-deliberating without committing to an action, burning the output-token limit) and whether it is caused by serving/sampling settings. **State:** diagnosis in progress; one config edit landed (default model line, see below). The qwen-replacement work is paused at the user's direction. **2026-12-13 (evening):** the repetition-loop incident was captured verbatim from the session log (see symptom section), and Splash's penalty mechanism + recommended values were confirmed from its API docs — the fix is now a testable one-flag experiment on ultravision (see "Pending experiment"). User will resume tomorrow.

## The symptom (what the user observed)

- The agent produces a large amount of internal deliberation without landing on a concrete next step, repeating the same decision points, and hitting the output-token limit ("stop reason: length").
- The user's hypothesis: this may be caused by **model/serving settings** — specifically temperature and a "reasoning/thinking penalty" (presence/repetition penalty).
- Key data point from the user: this was **not** noticed when running `qwen4:35b-a3b` on **dj7900 via Ollama**. So the user suspects a **Splash-specific** (serving-method) setting, rather than the model itself.
- **Repetition-loop incident (2026-12-13, verified from the session log):** on **`ultravision/mlx-community/Qwen4-35B-A3B-4bit` (Splash, variant `low`)**, answering the warm-up/concurrency question (session `ses_d91dd43b0ffeagfU8QVZq6CGb6`), the agent looped **13 consecutive turns (~84 s)**: the identical 309-char answer prefix was regenerated **verbatim 11×**, and every turn ended in a re-`read` of the same file region with a *shrinking* window (offset 163, limit 100→45→30→12→10→8→6→5) instead of a complete answer. It broke when a tool call failed with `stop reason: length` (output-token limit mid-arguments), then compaction fired; two further turns ran **still on Splash Qwen4**, until the user switched to `ollama-dj7900/qwen3.8:27b`, after which the session ran cleanly. Second independent confirmation the failure is **Splash-specific** (same model, Ollama: clean). Matches Qwen's "endless repetitions" warning — and pairs with the earlier finding that the OpenCode request body carries **no penalties at all** (no `presence_penalty`/`repetition_penalty`), only `temperature`/`top_p`/`reasoning_effort`.
- Note: the user's framing treats "Ollama vs Splash" as the variable, not the host. Capture this distinction — it matters for the hypothesis.

## Current config state (what is actually set)

`opencode/opencode.json` (live global config, hot-reloads into every session):

- **No explicit sampling parameters anywhere.** There is no `temperature`, `top_p`, `top_k`, `min_p`, `presence_penalty`, or `repetition_penalty` set in the provider or model blocks. Sampling is left entirely to the **server-side defaults** (Ollama/llama.cpp on dj7900; Splash on ultravision).
- What *is* set per model: `max_completion_tokens: 16384`, `reasoningEffort` (`medium` for `ollama-dj7900/qwen3.8:27b`, `low` for the ultravision providers), and `num_ctx: 96000` (Ollama providers only; the Splash block has no `num_ctx`).
- Three providers: `ollama-dj7900` (baseURL `http://127.0.0.1:11434/v1`), `ollama-ultravision` (`http://ultravision:11434/v1`), `ultravision`/Splash (`http://ultravision:8000/v1`, `env: SPLASH_API_KEY`).

### Default-model line (fixed this session)

- The default model line previously pointed at `ollama-dj7900/qwen4:35b-a3b`, but **`qwen4:35b-a3b` is not configured under the `ollama-dj7900` provider** (that provider only defines `qwen3.8:27b`, `deepseek-r1:8b`, `granite4.1:3b`, `gemma4:26b`), so the id did not resolve.
- **Fix applied (2026-12-13):** line 4 now reads `"model": "ultravision/mlx-community/Qwen4-35B-A3B-4bit"`, i.e. the default now targets the **Splash** provider. `mlx-community/Qwen4-35B-A3B-4bit` is the only model configured under `ultravision`, so the id resolves. The user chose Splash over Ollama for the default.

## Live server state (verified 2026-12-13)

- **dj7900 Ollama** (`127.0.0.1:11434`, v0.40.22-rc0): currently serving `qwen3.8:27b` (Q4_K_M, 96K ctx, ~17.5 GB). No `qwen4:35b-a3b` present.
- **ultravision Splash** (`:8000`): `/health` returns ok; `/v1/models` requires the API key (cannot list anonymously).

## What Qwen recommends (official, from the model cards)

- **Qwen3.8-27B** — thinking mode: `temperature=1.0`, `top_p=0.95`, `top_k=20`, `min_p=0.0`, `presence_penalty=0.0`, `repetition_penalty=1.0`. Instruct/non-thinking: `temperature=0.7`, `top_p=0.80`, `top_k=20`, `min_p=0.0`, `presence_penalty=1.5`, `repetition_penalty=1.0`.
- Qwen3.8 supports `reasoning_effort` (`xhigh` default, `medium`, `low`) and enables `preserve_thinking` by default.
- **Explicit Qwen warning:** "DO NOT use greedy decoding, as it can lead to performance degradation and **endless repetitions**." And: `presence_penalty` can be raised 0–2 to reduce endless repetitions (but too high causes language mixing).
- Implication for the diagnosis: a server defaulting to **greedy / low-temperature / no repetition penalty** is exactly the regime Qwen warns produces loops. Whether Ollama and Splash default differently is the open question.

## Splash penalty mechanics (confirmed 2026-12-13 from its API docs)

- Splash accepts `presence_penalty` and `frequency_penalty` (both in [-2, 2]) and `repetition_penalty` (positive), plus `min_p`, on **all** OpenAI-compatible routes (Chat Completions, text completions, Responses, Messages).
- **Server default (the gap):** the Qwen family publishes **no penalties** in its `generation_config.json`, so current defaults are neutral (`presence` 0 / `frequency` 0 / `repetition` 1) + the family's published temp/top_p/top_k (1.0 / 0.95 / 20). Confirms our traffic receives **zero** server-side penalty — consistent with the verbatim-loop incident.
- **How to set:**
  - **Per request:** send the field in the OpenAI body; request values win over server defaults. No server change — ideal for A/B testing.
  - **Server-wide:** `--sampling-default NAME=VALUE` (repeatable) sets the value requests that omit the field take. OpenCode sends **no** penalties at all (verified from its request body), so for agent traffic this flag is the only lever. `splash serve` refuses invalid values at startup (fail-fast on typos).
  - **On ultravision:** Splash runs under launchd (`~/Library/LaunchAgents/com.incoai.splash.plist`, API key in `EnvironmentVariables`). Add the flag to `ProgramArguments`, then `launchctl bootout gui/$(id -u)/com.incoai.splash && launchctl bootstrap gui/$(id -u) ~/Library/LaunchAgents/com.incoai.splash.plist`.
- **Semantics that matter for agents:**
  - Penalties rewrite raw logits **before** temperature and apply to greedy requests too.
  - `repetition_penalty` is multiplicative and counts **every prompt token** — tool-call syntax, prior tool calls, `think` markers. Splash's own docs warn `repetition_penalty > 1` **can delay tool calls, delay the end of reasoning, and change names copied from context** → **avoid for OpenCode agent traffic**.
  - `presence_penalty` lowers the logit of every token already in the output → attacks verbatim repetition directly, lower risk for agents.
- **Recommended value:** start `presence_penalty=1.0` (conservative for thinking+tools agent traffic; Qwen's own card recommends 1.5 for *non-thinking* chat — see section above). Sweep 1.0 → 1.5 if the loop persists. Keep `frequency_penalty=0` and `repetition_penalty` at its neutral 1.
- **Doc source:** `/tmp/opencode/splash-api.md` + `/tmp/opencode/splash-server.md` (fetched 2026-12-12 from `raw.githubusercontent.com/incoai/splash/main/docs/*`, Splash 1.8.0). `/tmp` is ephemeral — re-fetch from the same URL if gone; the `--sampling-default` line is in the server-options table.

## Pending experiment (for the user, on ultravision)

Answers open question #1 (does the server's penalty regime cause the loop?) with a binary test:

1. **A/B, no restart:** re-run the loop-trigger question (the warm-up/concurrency question from session `ses_d91dd43b0ffeagfU8QVZq6CGb6`) twice against `ultravision:8000` via `curl` — once plain, once with `"presence_penalty": 1.0` in the body — compare verbatim repetition.
1. **If it kills the loop:** bake `--sampling-default presence_penalty=1.0` into `com.incoai.splash.plist` and restart (launchctl bootout/bootstrap, see above); re-run the same question **through OpenCode** to confirm the agent path is clean.
1. If it does *not* help, the cause is less likely pure sampling (or the 4-bit MoE itself) — fall back to open question #2 (harness-side).

## Open questions / next steps

1. **What sampling does each server actually apply?** **Splash: answered** (defaults = no penalties, temp 1.0 / top_p 0.95 / top_k 20 — see "Splash penalty mechanics"). Ollama/llama.cpp still unconfirmed. The question is now sharpened to: **does a server-side `presence_penalty` stop the verbatim loop on the 4-bit MoE?** — that is exactly the Pending experiment above.
1. **Is the loop model-side or harness-side?** The "thinking loop" is an agent-behaviour symptom; a sampling config can influence it but is not the only cause. Decide whether the fix is a config change (e.g. set an explicit `temperature`/`presence_penalty`/`repetition_penalty` in `opencode.json`) or a harness/prompt change.
1. **Default-model line** — resolved this session (see "Default-model line" above); no further action.
1. **Do not resume the qwen-replacement work** (removing `qwen4:35b-a3b` refs, pointing at `qwen3.8:27b` / the Splash path) until the user says so — that was explicitly paused.

## Suggested skills

- **grill-me** — the user wants the diagnosis pressure-tested before any change; use one-question-at-a-time to pin down whether the cause is sampling, harness, or both.
- **handoff** (this skill) — update this doc as the diagnosis progresses; keep it the same size, compress completed phases.

## Pointers (do not duplicate; read by path)

- `opencode/opencode.json` — live provider/model config (the surface under investigation).
- `docs/ollama.md` — Ollama tuning on dj7900 (`OLLAMA_*` env, KV cache, context).
- `docs/splash-recipe.md`, `docs/splash-server-workflow.md`, `docs/splash-research-brief.md` — Splash serving docs (reasoning-effort / thinking knobs; server-options table).
- `/tmp/opencode/splash-api.md`, `/tmp/opencode/splash-server.md` — full fetched Splash API/server docs (sampling section, `--sampling-default` flag, penalty semantics); re-fetch from `raw.githubusercontent.com/incoai/splash/main/docs/` if gone.
- `~/.local/share/opencode/opencode.db` — session log DB; the verbatim loop is in session `ses_d91dd43b0ffeagfU8QVZq6CGb6` (seq 148–294, assistant turns on `ultravision/mlx-community/Qwen4-35B-A3B-4bit`).
- `machine/ultravision/README.md`, `machine/ultravision/server-method-decision.md` — ultravision hardware + server-method decision.
- Qwen model cards (Hugging Face): `Qwen/Qwen3.8-27B`, `Qwen/Qwen3-8B` — authoritative sampling recommendations.
