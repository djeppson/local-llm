# Splash research recipe — Qwen4-35B-A3B serving on ultravision (M5 Ultra, 96 GB)

> Research artifact produced 2026-12-12 per [`docs/splash-research-brief.md`](splash-research-brief.md). Web research only: no SSH to ultravision, no commands run there, no other files modified. Nothing here is verified on the target machine; the verification checklist is at the end. Flag names, defaults, and numbers are quoted from Splash docs fetched from `raw.githubusercontent.com/incoai/splash/main/docs/*` on 2026-12-12 (Splash **1.8.0**, GitHub release published 2026-12-09T07:53:58Z). Where the research brief asserted a number that could not be confirmed, it is flagged.

______________________________________________________________________

## TL;DR — copy-pasteable recipe

Assumes: Splash 1.8.0+ installed on ultravision, vllm-metal currently serving `mlx-community/Qwen3.8-27B-4bit` on :8000, user `inco` (or equivalent admin), model not yet on disk. First run downloads weights from Hugging Face (~24 GB GGUF) — expect egress.

**Shape:** MLX 4-bit main model (`mlx-community/Qwen4-35B-A3B-4bit`) + DFlash2 draft, SSD streaming on for experts and PLE, KV/context in unified memory, LAN bind with API key, disk SSD cache on (`--max-cache-disk`; auto caps at 32 GiB, 256G is an explicit override), vision on. Persistent prefix cache is off by default and not set here.

### 1. Prepare (one-time)

```bash
# Splash (pick one)
brew install incoai/tap/splash
splash --version        # expect 1.8.x; documented in Splash's own upgrade notes
```

Weights are fetched by the **first `splash serve`** — "The first run downloads the model and its matching draft. Later starts reuse both" (README). No `splash pull` subcommand appears in any fetched doc (README, server.md, models.md, api.md) — treat it as nonexistent/unverified and prefetch by serving once with `--max-context` small, or let the first serve pay the download.

### 2. Stop the incumbent so nothing competes for :8000 or RAM

The current :8000 occupant is vllm-metal 0.34.0 serving `mlx-community/Qwen3.8-27B-4bit` from a manual venv (`~/.venv-vllm-metal`), **not** a launchd/brew service — there is no `vllm-metal serve stop/start` command. Per `machine/ultravision/README.md` (2026-12-12), the stop step used there was:

```bash
pkill -f vllm    # on ultravision; frees :8000 and its RAM
```

### 3. Serve

**Environment (add to shell rc or wrap the command):**

```bash
export SPLASH_API_KEY='<long-random-string>'     # documented env (server.md §Network and authentication); mandatory once you bind 0.0.0.0
# Optional documented knobs: SPLASH_PORT (default 8000), SPLASH_DATA_DIR (moves models/ + thinking.key),
# SPLASH_THINKING_TOKEN_BUDGET / SPLASH_THINKING_END_TEXT / SPLASH_REASONING_EFFORT /
# SPLASH_DEFAULT_REASONING_EFFORT / SPLASH_STRICT_THINKING (server.md server-options table),
# SPLASH_WEIGHT_CACHE (weights cache dir), SPLASH_CRASH_TRACE=1 (crash traces).
# NOTE: no SPLASH_EXPERTS_SSD / SPLASH_PLE_SSD / SPLASH_DISABLE_ANE / SPLASH_CACHE_DIR env vars appear
# in any fetched doc — ANE control is the --disable-ane FLAG; expert/PLE streaming is the --expert-memory /
# --ple-memory flags. Disk cache location is $TMPDIR/splash-cache-* (server.md §Files Splash writes), not an env var.
```

**MLX route (recommended first):**

```bash
splash serve --model mlx-community/Qwen4-35B-A3B-4bit \
  --host 0.0.0.0 --port 8000 \
  --api-key "$SPLASH_API_KEY" \
  --max-memory 60G \
  --kv-format int8 \
  --max-cache-disk 256G \
  --expert-memory auto \
  --ple-memory auto \
  --state-format bf16 \
  --max-concurrent-requests 4 \
  --max-context 96000
```

**GGUF route (if MLX-4bit quality is insufficient):**

```bash
splash serve --model unsloth/Qwen4-35B-A3B-GGUF:UD-Q4_K_M \
  --host 0.0.0.0 --port 8000 \
  --api-key "$SPLASH_API_KEY" \
  --max-memory 60G \
  --kv-format int8 \
  --max-cache-disk 256G \
  --expert-memory auto \
  --ple-memory auto \
  --state-format bf16 \
  --max-concurrent-requests 4 \
  --max-context 96000
```

**Flags deliberately not set (defaults are what you want):**

| Omitted | Default behavior (source) |
| -- | -- |
| `--draft-model` | README: each supported model family pairs "a matching DFlash2 draft selected automatically"; models.md §Drafts names `RadixArk/Qwen4-35B-A3B-Dflash2` as the Qwen4 family draft. 1.8.0 notes: an unpinned online CLI start also picks up Inco's 0.79 GB DFlash2 draft automatically. Leave unset. |
| `--default-reasoning-effort` / `--reasoning-effort` / `--thinking-token-budget` / `--thinking-end-text` / `--strict-thinking` | Reasoning follows the model's chat-template default (README §Use the API); server-side knobs exist (server.md server-options table) — tune later if unwanted thinking output appears. There is no bare `--thinking` flag in the fetched docs. |
| `--max-concurrent-requests` | Default **4** (range 1–8, server.md server options). The recipe sets `4` — the live tuning point is a 4-way batch; context is capped to feed it. (`--max-requests` and `--max-concurrent-inference` do not appear in any fetched doc.) |
| `--mmproj` (+`--model-dir`) | Not needed on the MLX route: the MLX checkpoint ships its vision tower (models.md: "An MLX target uses its own vision tower unless `--language-only` is set"). **GGUF route: without an mmproj projector "a GGUF serves text only"** (models.md) — supply one via `--mmproj` + `--model-dir` if you take the GGUF route and want vision. |
| `--idle-release` | Default `10m` (server.md): after 10 idle minutes the engine unwires memory and frees weights + prefix cache, writing the SSD cache first. Applies to hub-served models too — not a no-op. `off` keeps everything. |
| `--language-only` | Leave OFF — you want vision |
| Logging files | No `--log-file`/`serve.log` appears in the fetched docs. server.md §Files Splash writes lists: `~/Library/Application Support/Splash` (data dir: `models/`, `runtime/` locks + serve records, `thinking.key`), the HF cache (`~/.cache/huggingface/hub`), the persistent prefix cache (`~/Library/Caches/Splash/prefix-cache`, `--persistent-cache` only), `$TMPDIR/splash-cache-*` (SSD cache, unlinked files), and crash traces (`SPLASH_CRASH_TRACE=1` only). |

### 4. Verify

```bash
# health + auth
curl -sS -H "Authorization: Bearer $SPLASH_API_KEY" http://127.0.0.1:8000/health
curl -sS http://127.0.0.1:8000/v1/models -H "Authorization: Bearer $SPLASH_API_KEY"

# chat completion
curl -sS http://127.0.0.1:8000/v1/chat/completions \
  -H "Authorization: Bearer $SPLASH_API_KEY" -H "Content-Type: application/json" \
  -d '{"model":"Qwen4-35B-A3B","messages":[{"role":"user","content":"Say hi in one word."}],"stream":false}'

# speed sanity (expect tens of tok/s decode at moderate context; M5 Ultra should be well above the M3 Max 209 tok/s figure in README)
# ... use splash's own benchmark or a streaming request and time it
```

### 5. Rollback

Splash stop: **Ctrl+C in the server terminal** (README §Quick start). Model cache stays on disk; no `splash stop` subcommand appears in the fetched docs.

Restore the vllm-metal 0.34.0 incumbent on ultravision (exact command per `machine/ultravision/README.md`, the manual-venv install — there is no service/`serve stop-start` mechanism):

```bash
source ~/.venv-vllm-metal/bin/activate
vllm serve mlx-community/Qwen3.8-27B-4bit \
  --host 0.0.0.0 --port 8000 \
  --max-model-len 96000 \
  --max-num-batched-tokens 4096 \
  --enable-auto-tool-choice --tool-call-parser qwen3_coder \
  --reasoning-parser qwen3
```

**Gotchas in one breath:** auth is off by default and binds loopback-only unless told otherwise — and with auth on, the chat page, `/health` and `/ready` are exempt from the key (server.md server options); `--disable-ane` is a **flag** (prefill on the GPU alone), not an env var — by default a *dense* model's long prompts use the ANE when faster, and whether the ANE participates in Qwen4 (MoE) prefill is not documented in the fetched tables (**unverified**); the first request after start pays the full weight-load + PLE-table construction (do not benchmark cold); 1.8.0 is the version to run for Qwen4 (+16.5% agent decode, NVFP4 KV option, per its release notes); `--kv-format nvfp4` is unvalidated for Qwen4 quality — start with `int8`.

______________________________________________________________________

## Q1 — Install & update on macOS

**Install:** `brew install incoai/tap/splash` (Homebrew tap), or download `Splash.dmg` from GitHub releases. Requirements: Apple Silicon M3 or later (M5 Ultra qualifies), macOS 26.4+ (user runs 27.2.1 — fine).

**Update:** re-run `brew upgrade splash` / `brew install incoai/tap/splash` or swap the DMG. Version observed: **1.8.0**, published 2026-12-09. Prior: 1.7.8 (12-07), 1.7.7 (12-05), 1.7.6 (12-04 — the Qwen4-35B-A3B release).

- Sources: Splash README (`raw.githubusercontent.com/incoai/splash/main/README.md`), GitHub releases API, 2026-12-12.

## Q2 — Model format & quant for a 96 GB machine

**Two viable routes for Qwen4-35B-A3B:**

1. **MLX 4-bit:** `mlx-community/Qwen4-35B-A3B-4bit` — vision included in the checkpoint (models.md: MLX vision variants ship the vision tower; only `-text` variants and Unsloth's MLX 4-bit omit it). Recommended starting point: best-supported path, no extra mmproj file needed.
1. **GGUF:** `unsloth/Qwen4-35B-A3B-GGUF:UD-Q4_K_M` — all 22 Unsloth quants IQ1_S→Q8_K_XL are vision-capable per the 1.7.6 release notes. Unsloth publishes 23.66 GB shards for this model (release 1.8.0 notes).

**Size reconciliation (brief claimed ~23.7 GB):** the 23.66 GB figure is the Unsloth GGUF shard set (Q4-class, split-file format). Splash's `validate` output for `UD-Q4_K_M` shows a **33,555 MiB** loaded footprint (PLE table 10,986 MiB + routed experts 19,233 MiB + other weights ~3,336 MiB). These are consistent: ~23.7 GB of on-disk quantized weights expand to ~32.8 GiB resident once the PLE table is materialized in memory. **Both numbers are real; they measure different things.** (validate.md, fetched 2026-12-12.)

**Recommendation:** start MLX 4-bit. If quality is marginal, try `UD-Q4_K_M` GGUF (largest resident footprint of the two, ~33.5 GiB, still comfortable on 96 GB). Do not go Q8_0/Q6_K without a measured reason — memory headroom is the scarce resource once PLE + KV + context grow.

- Sources: README, models.md, release 1.7.6/1.8.0 notes, validate.md; all 2026-12-12.

## Q3 — Memory plan for 96 GB unified memory

**Budget math (96 GB machine):**

- Splash's automatic Metal budget is documented as "up to the GPU's recommended working set less a margin" (server.md server options) — the *recommended working set* value for a 96 GB M5 Ultra is **not documented** (**unverified**). What is documented: on Macs larger than the measured ones the planner's behavior "were not measured" (server.md §Memory and context) — i.e. the automatic planner at 96 GB is out of its measurement range.
- Explicit `--max-memory 60G` is the recommended starting point: leaves ~36 GB for macOS, the browser/TUI, the PLE SSD working set, and headroom. server.md explicitly notes that on a Mac that also runs other applications, `--max-memory` is the mechanism that leaves them room.
- Weights resident: ~23.7 GB (GGUF Q4 route) or comparable for MLX 4-bit. PLE table: ~10.7 GiB (validate.md). KV cache: INT8 quantized by default for Qwen4; at 1M context this dominates — see context sizing below.

**Concrete flag set (the copy-pasteable block above is this):** `--max-memory 60G --kv-format int8 --expert-memory auto --ple-memory auto --state-format bf16 --max-concurrent-requests 4 --max-cache-disk 256G --max-context 96000`.

**Rationale per flag:**

- `--expert-memory auto` / `--ple-memory auto`: server.md server-options table — `--expert-memory` streams routed experts through an exactly-sized SSD-backed store ("Auto loads them all where memory holds them, else gives them what the context leaves"); `--ple-memory` reads the PLE n-gram table from the SSD through a host row cache ("Auto streams it through a cache of at most the rows of a 128K-token prompt, less where memory is short"). This is the single biggest lever — it converts ~30 GB of resident weights into SSD-backed streaming stores.
- `--kv-format int8`: Qwen4 KV default per README; halves KV footprint vs FP16. `nvfp4` exists for Qwen4 (README) but is **unvalidated for this model in this stack** — do not enable without a quality eval.
- `--state-format bf16`: recurrent-state storage; server.md documents exactly two values, `fp32` (default) or `bf16` — **there is no `q8` value**. `bf16` halves state size vs FP32 (README settings table). The separate `--cached-states` knob (default `int8`, or `exact`) governs cached recurrent states.
- `--max-cache-disk 256G`: SSD cache on by default; the `auto` default "follows the volume, a quarter of its free space beyond a floor of 10 GiB (5% of a volume under 200 GiB), **at most 32 GiB**" (server.md server options) — so `256G` is an explicit override of that cap, not a default. Confirm actual free disk on ultravision before committing to this number — **unverified** (no disk survey done).
- `--max-context 96000`: caps KV growth at a sane level for a multi-stream coding session. The model supports 1,048,576 tokens natively (release 1.7.6), but at 1M context the KV cache will exceed any sane unified-memory budget with INT8 KV. 96K is the live tuning point — large enough for realistic agent context while leaving room for a 4-way batch. If longer contexts are needed, raise this and watch `--kv-format int8` + SSD KV ("KV on the SSD", server.md §KV on the SSD).

**Unresolved:** exact automatic-budget behavior at 96 GB is documented as unmeasured ("larger Macs were not measured"). The explicit `--max-memory` sidesteps this — which is why it's in the recipe.

- Sources: server.md §Memory and context, §PLE table streaming, §Streamed experts, §KV cache precision, §State precision, §SSD cache; performance.md; validate.md; README; all fetched 2026-12-12.

## Q4 — Serve flags: 0.0.0.0:8000, auth, vision, tools, DFlash2, logging

| Concern | Flag / mechanism | Notes |
| -- | -- | -- |
| LAN bind | `--host 0.0.0.0 --port 8000` | server.md server options: `--host` default `127.0.0.1` ("HTTP bind address, or `unix:PATH` for a UNIX socket"); `--port`/`SPLASH_PORT` default `8000`. server.md's own LAN example: `splash serve --model … --host 0.0.0.0 --api-key YOUR_KEY`. A `host:port` form of `--host` is **not documented** — pass the port separately. |
| Auth | `--api-key KEY` or `SPLASH_API_KEY` env | **Auth is off by default** (server.md §Network and authentication). When auth is on the key is required "on every route but the chat page, `/health` and `/ready`" (server.md server options) — those three stay open even with a key set. **Setting an API key is mandatory once you bind 0.0.0.0** — otherwise the OpenAI-compatible endpoint is unauthenticated on the LAN. |
| Vision | MLX route: nothing extra (vision tower ships in the MLX checkpoint). GGUF route: `--mmproj` (requires `--model-dir`) | models.md §Vision; server.md server options table. 1.7.6 release notes confirm vision for both MLX and GGUF Qwen4-35B-A3B variants. |
| Tools / function calling | OpenAI Chat Completions API with `tools` parameter works out of the box; `--sampling-default NAME=VALUE` (repeatable) overrides sampling fields per api.md §Sampling | api.md. No special flag needed for tools. Whether Qwen-family sampling defaults are applied automatically is **unverified** in the fetched docs. |
| DFlash2 draft | `--draft-model` — **default is the family's released DFlash2 draft**, auto-selected for Qwen4-35B-A3B (`RadixArk/Qwen4-35B-A3B-Dflash2`, named in models.md §Drafts; 1.7.6 release notes). 1.8.0 notes: an unpinned online CLI start also picks up Inco's 0.79 GB DFlash2 draft automatically; offline starts keep the cached RadixArk draft. Switching drafts starts a fresh persistent prefix cache. | server.md server options; models.md §Drafts. Leave unset; the auto-selection is the documented default. |
| Logging | No `--log-file` flag in the fetched docs | server.md §Files Splash writes: data dir `~/Library/Application Support/Splash`, HF cache, `$TMPDIR/splash-cache-*` (SSD cache), crash traces only with `SPLASH_CRASH_TRACE=1`. Console output is the human-readable surface. |
| Concurrency | `--max-concurrent-requests` (default **4**, range 1–8) | The recipe sets `4` for a 4-way batch. (`--max-requests`/`--max-concurrent-inference` appear in no fetched doc.) |
| Request size | 128 MiB default limit (`--max-request-size`) | api.md. Only relevant for huge multimodal payloads. |
| WebUI | `--no-webui` available to disable | server.md. Not needed unless the WebUI is unwanted. |

**Thinking/reasoning:** Qwen4-35B-A3B is a hybrid-reasoning model; reasoning is controlled per-request (OpenAI `reasoning` fields / Anthropic thinking) and server-side via the documented knobs `--reasoning-effort` / `--default-reasoning-effort` / `--thinking-token-budget` / `--thinking-end-text` (server.md server-options table; env equivalents `SPLASH_REASONING_EFFORT` etc.). There is **no bare `--thinking` flag** in the fetched docs. No flag required for basic use; tune later if reasoning output is unwanted.

- Sources: server.md §Server options, §Network and authentication, §Console, §Files Splash writes; api.md; models.md §Drafts, §Vision; README; all 2026-12-12.

## Q5 — Verification steps (curl)

All from the research container's perspective against `http://<ultravision-ip>:8000` (or localhost on the Mac):

1. **Health/models:** `curl -sS -H "Authorization: Bearer $SPLASH_API_KEY" http://127.0.0.1:8000/health` and `/v1/models`. Expect the model id to appear (e.g. `Qwen4-35B-A3B` or the repo name).
1. **Non-stream chat:** POST `/v1/chat/completions` with `"stream": false` (block in TL;DR). Expect a completion.
1. **Streaming:** same request with `"stream": true`; watch for steady token flow.
1. **Vision:** send an image (base64 data-URI or URL in `content` array) — confirms the vision tower loaded. (Only meaningful on the MLX route or GGUF+mmproj.)
1. **Tools:** send a `tools` array with a trivial function schema; expect a tool_call response.
1. **Speed:** time a long streaming generation; compare against README's published figures — **verified against the README's "GGUF against llama.cpp" table (fetched 2026-12-12):** Qwen4-35B-A3B 175 tok/s decode on a 20-core M5 Pro and 209 on a 40-core M3 Max under Splash, vs 69/66 under llama.cpp ("2.5–3.2× as fast on the 35B"). An M5 Ultra should exceed the M5 Pro figure at moderate context; expect degradation at very long context. (The widely-circulated "172.1 tok/s" figure belongs to **oMLX** (jundot/omlx release notes, M3 Ultra, 2 concurrent requests at 64K) — a different engine; do not attribute it to Splash.)
1. **Auth negative test:** request without the API key → expect 401.
1. **Memory sanity:** after first request, check macOS memory pressure / `splash` logs for the reported budget; confirm the SSD stores are active (log lines about streamed experts/PLE).

## Q6 — Traps & gotchas

1. **Auth off by default.** Binding `0.0.0.0:8000` without `--api-key`/`SPLASH_API_KEY` exposes an unauthenticated OpenAI-compatible endpoint to the LAN. Always set the key when binding non-loopback.
1. **ANE control is the `--disable-ane` flag, not an env var.** No `SPLASH_DISABLE_ANE` appears in any fetched doc. Documented behavior: for a *dense* model, long prompts use the Neural Engine when faster (server.md §Neural Engine prefill); whether the ANE participates in Qwen4 (MoE) prefill is **not documented** (**unverified**). Set `--disable-ane` only if measurement shows ANE involvement hurts.
1. **Use 1.8.0+, not 1.7.6.** Qwen4-35B-A3B support arrived in 1.7.6 (2026-12-04), but 1.8.0 (2026-12-09) adds +16.5% agent decode, the NVFP4 KV option, `--ple-file-cache on`, and the split-GGUF `-ngram-Q8_0` variant suffix (release notes). 1.7.7 added community GGUF support and Looped Qwen4 (178 tok/s 2-pass on a 32-core M5 Max).
1. **First request is slow** — full weight load + PLE table construction (~10.7 GiB table) happens on first use. Do not benchmark cold; warm up first.
1. **KV is the context ceiling.** INT8 KV at 1M context will blow the memory budget; cap `--max-context` and use SSD KV if longer contexts are required.
1. **`--idle-release` defaults to `10m` and applies to hub-served models** (server.md server options) — after 10 idle minutes the engine unwires memory and frees weights + prefix cache, writing the SSD cache first. The earlier claim that it is "a no-op without `--model-dir`" has no basis in the fetched docs; treat the default as active. `off` keeps everything resident.
1. **Unsloth MLX 4-bit checkpoint is text-only** (models.md: "Unsloth's MLX 4-bit checkpoint serves text only because those uploads omit the vision tower"). Use **mlx-community**'s 4-bit for vision.
1. **Split GGUF files:** Unsloth publishes this model as 23.66 GB shards; Splash handles split GGUF natively (`upstream.root_targets`) — no manual merging needed, but disk space for the full shard set must exist.
1. **note.com benchmark discrepancy — RESOLVED as misattribution:** the "172.1 tok/s" figure comes from **oMLX** (jundot/omlx release notes: "Qwen4-35B-A3B, 2 requests at 64K | M3 Ultra | 144.5 → 172.1 tok/s (+19%)"), not Splash. The note.com article at the briefed URL (ai_driven/n/nca9a2e866982) is a **2026-09-22** piece about Splash **1.0** (Qwen3.8-27B/Qwen3.6-35B-A3B era), not a 2026-12-10 benchmark. The brief's data point does not describe Splash 1.8.0 on an M5-class machine; discard it.
1. **`--max-memory` above the automatic recommendation is capped** at "the GPU's recommended working set less a margin" (server.md server options). The recommended working set for a 96 GB M5 Ultra is not documented (**unverified**); setting `--max-memory 60G` is a conservative explicit choice inside any plausible cap.

## Q7 — Trust, network, egress

- **Weights:** pulled from Hugging Face on first serve (no `splash pull` subcommand appears in the fetched docs). HF egress required at least once per model+variant. Subsequent runs use the local cache: Splash's data dir `~/Library/Application Support/Splash` (model links) + the Hugging Face cache (`~/.cache/huggingface/hub` by default; `HF_HOME` relocates it — server.md §Files Splash writes). No `SPLASH_CACHE_DIR` env var appears in any fetched doc.
- **Tokenizer-as-code risk:** GGUF/MLX tokenizers are data, but the chat template and any custom tokenizer code execute in-process. Splash applies Qwen-family chat templates automatically (models.md §Tokenizer and chat templates, §Custom chat templates). Treat the model source (unsloth/mlx-community/RadixArk repos) as trusted-or-vetted; a malicious tokenizer is a code-execution vector in the Splash process. This is standard for any local-LLM stack; note it for the trust model.
- **Network surface when bound to 0.0.0.0:8000:** the OpenAI-compatible API + Anthropic Messages API + WebUI are exposed to the LAN. With `--api-key` set, requests require the bearer token. The 128 MiB request limit (`--max-request-size`) bounds payload abuse. No other inbound surface documented.
- **Outbound at runtime:** after prefetch, serving is offline-capable. Hugging Face Hub is contacted for model metadata/updates on serve unless the cache is warm; `--revision` can pin. No telemetry endpoint documented in the fetched docs ( absence of evidence, not evidence of absence).
- **DFlash2 draft:** RadixArk/Qwen4-35B-A3B-Dflash2 is auto-pulled alongside the main model; ~0.79 GB (1.8.0 notes). Same HF-trust consideration applies.
- **SearXNG/container context:** this research container reaches ultravision at 192.168.7.11 but per the brief no SSH was performed; all facts are from public docs.

## Open questions & risks

1. ~~**note.com 2026-12-10 benchmark (172 tok/s "m1 max", 66.7–82.8 tok/s @50K)**~~ — **resolved 2026-12-12: misattribution.** 172.1 tok/s is oMLX's figure (jundot/omlx release notes, M3 Ultra, 2 requests at 64K); the note.com URL hosts a 2026-09-22 article about Splash 1.0. Neither describes Splash 1.8.0 on ultravision. Discarded.
1. **Automatic memory budget at 96 GB is documented as unmeasured** ("larger Macs were not measured", server.md). The explicit `--max-memory 60G` is the mitigation; validate empirically on first boot.
1. **Disk free on ultravision unknown** — `--max-cache-disk 256G` assumes ≥256 GB free beyond weights + model cache. Verify before setting.
1. **nvfp4 KV for Qwen4** — README lists it as a Qwen4 KV option; quality impact unvalidated for this model. Start with INT8.
1. ~~**vllm-metal rollback command**~~ — **resolved 2026-12-12:** no `vllm-metal serve stop/start` mechanism exists; the incumbent runs from a manual venv (`~/.venv-vllm-metal`). Stop = `pkill -f vllm`; restore = re-run the `vllm serve mlx-community/Qwen3.8-27B-4bit …` command in §5 (per `machine/ultravision/README.md`). Note that README also records the live server reporting `max_model_len 65536`, not the requested 96000.
1. ~~**Whether `mlx-community/Qwen4-35B-A3B-4bit` includes the vision tower**~~ — **resolved at docs level 2026-12-12:** the HF model card lists text+image input and a ~33 GB peak on M3 Ultra (HF lists 32.2 GB); the text-only variant is separately named `mlx-community/Qwen4-35B-A3B-4bit-text`; router and vision encoder stay bf16. Still worth one image request on first boot to confirm in practice.
1. **Splash WebUI exposure** — if `--no-webui` is not passed, the WebUI is served on the same port; with auth on it should be gated, but confirm the auth applies to the WebUI routes too.

## Source log

| Source | URL / location | Fetched |
| -- | -- | -- |
| Splash README | `raw.githubusercontent.com/incoai/splash/main/README.md` | 2026-12-12 |
| server.md | `raw.githubusercontent.com/incoai/splash/main/docs/server.md` (1776 lines) | 2026-12-12 |
| models.md | `raw.githubusercontent.com/incoai/splash/main/docs/models.md` | 2026-12-12 |
| api.md | `raw.githubusercontent.com/incoai/splash/main/docs/api.md` (1110 lines) | 2026-12-12 |
| performance.md | `raw.githubusercontent.com/incoai/splash/main/docs/performance.md` | 2026-12-12 |
| validate.md | `raw.githubusercontent.com/incoai/splash/main/docs/validate.md` | 2026-12-12 |
| GitHub releases API (1.7.6–1.8.0 bodies) | `api.github.com/repos/incoai/splash/releases?per_page=10` | 2026-12-12 |
| HF model card: mlx-community/Qwen4-35B-A3B-4bit | huggingface.co (vision confirmed, 32.2 GB listing) | 2026-12-12 |
| oMLX release notes (172.1 tok/s figure) | github.com/jundot/omlx releases | 2026-12-12 |
| note.com article (Splash 1.0, 2026-09-22) | note.com/ai_driven/n/nca9a2e866982 | 2026-12-12 |
| machine/ultravision/README.md (vllm-metal venv install + serve/rollback) | local repo | 2026-12-12 |
| Research brief | [`docs/splash-research-brief.md`](splash-research-brief.md) | 2026-12-12 |

Saved tool-output copies (large fetches): server.md → `/root/.local/share/opencode/tool-output/tool_268cf2f93001kpnl1tiiBzf85p`; models.md → `tool_268d1096d001VwMALQYqPx2LbU`; api.md → `tool_268d14a72001PKNcL5QNA8Bb7I`.

______________________________________________________________________

*End of recipe. Next step per the brief: human reviews, then executes on ultravision. This file is the sole deliverable; no other files were modified.*
