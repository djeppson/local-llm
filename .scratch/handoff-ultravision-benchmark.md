# Handoff: ultravision Qwen4 benchmark & server-method decision

**State: new** (split out of [`handoff-qwen4-ultravision.md`](handoff-qwen4-ultravision.md) on 2026-12-12). **Not active** — the current focus is getting Qwen4 *running* on ultravision via Splash; this handoff is the **performance/benchmarking program for some other time**, per user direction ("I am not concerned about performance right now, just getting the model working"). Pick it up once Qwen4 is serving and the user wants measured multi-stream performance / a server-method decision.

**Goal (when activated):** measure Qwen4-35B-A3B serving on ultravision against the [`llm-server/`](../machine/llm-server/README.md) §3 acceptance scenario, and frame the five-way server-method decision (vllm-metal / mlx-lm / llama.cpp / Splash / oMLX).

## The workload tool (already built)

**[`machine/ultravision/bench.py`](../machine/ultravision/bench.py)** — the canonical workload for every server-method candidate: N concurrent streams × ~37k-token context (realistic prose, tokenizer-calibrated via a probe request), streaming measurement of TTFT + sustained decode rate, JSON output. Stdlib only; re-point `--base-url` per candidate (Splash / oMLX / vllm-metal) so every method is measured on the same workload. Acceptance reference: llm-server §3 (single ~40–46 tok/s; 3-way ~22–28 each / ~70–80 agg; cold 37k prefill ~25–30 s). Smoke-tested 2026-12-12 (SSE usage capture, TTFT, reasoning-delta plumbing verified).

**⚠️ API key requirement (sec-review 2026-12-12):** `bench.py` currently sends no `Authorization` header. It will 401 against the key-gated endpoint (`SPLASH_API_KEY`). Before running benchmarks on a key-gated server, extend `bench.py` to read the key (e.g. from an environment variable) and send it as a bearer token. This is tracked as NE-3 in the sec-review.

## Telemetry baseline (the R2 anchor) — first run INVALID

- **First full run (2026-12-12): INVALID — do not use.** single @37k: 5.7 tok/s (TTFT 28 s); 3-way @37k: 16.3 tok/s each / 48.9 agg (TTFT ~1.6 s each). Reason: the whole 512-token completion budget was consumed by **internal reasoning** (`reasoning_tokens` = 512, `finish_reason: length`) — a 37k filler doc plus a summarize instruction puts Qwen3.8 into extended thinking, and thinking-decode over a repetitive context is not the agent-decode workload §3 estimates. Inconclusive, not a verdict.
- Context facts from that run: tokenizer 0.2163 tok/char on the filler (170,887 chars → 36,455 prompt tokens); server `vllm-0.34.0-10559a9b`, `max_model_len 96000`. Raw JSON was in `/tmp/opencode/` (volatile, gone).
- **Re-run design (open decision):** how the measurement separates reasoning from content — (a) larger output budget so content follows the thinking phase, measuring the content-only window (extend bench.py to record per-token reasoning-vs-content timelines); (b) test whether the qwen3.8 chat template honors `chat_template_kwargs: {"enable_thinking": false}` (empirical probe); (c) if neither works, accept thinking-inclusive rates as a conservative anchor — document the choice, since every R2 candidate inherits it.
- **Prerequisite for R2:** a valid baseline of a live server on ultravision. Note the fallback provider relationship changed 2026-12-12 — this session no longer consumes the ultravision fallback as its provider; the baseline must be measured against whichever server is live on ultravision at the time (Splash Qwen4, or the vllm-metal fallback if it is still up).

## Research queue (residual — R1 partially done in the main handoff)

- **R1 landscape review (done 2026-12-12):** Splash and oMLX can serve Qwen4 today, both batch-capable → five server-method options total; Ollama / LM Studio recorded considered-excluded (see below). macOS 27.2.1 passes both version gates.
- **R1-b — oMLX (deferred backlog).** Brief (from the main handoff, preserved): (a) LAN serving + auth + 96 GB memory budget (model `mlx-community/Qwen4-35B-A3B-oQ4e-mtp`, 35.2 GB file, 22.4 GB resident with SSD offload); (b) **Trust Remote Code re-check against the current revision** — tokenizer ships as code; a third party statically reviewed the 4 files (no network/subprocess/eval); (c) trial recipe + verification. Entry points: jundot/omlx README + 0.8.5 / 0.8.6rc1 release notes (Qwen4, DFlash, batching, SSD KV). Caveats: young one-maintainer project; 0.8.6 is rc with fast-churning settings (documented key-loss bug on upgrade). oMLX serves GGUFs via Splash as an external engine — composable with Splash, not purely alternative.
- **R2 — measured multi-stream performance vs §3.** Acceptance scenario (llm-server §3): 3-way @37k on Ultra — est. ~22–28 tok/s each / agg ~70–80. Splash vendor numbers are all M5 Pro 48/64 GB, short prompts; third-party (note.com 2026-12-10, M2 Max 64 GB, both engines on DFlash2): Splash 1.8.0-m1 172 tok/s max decode, 66.7–82.8 at 50K agent context vs oMLX 0.8.6rc1 87.9 / 53.4–55.3. Candidate set: Splash + oMLX (both Qwen4-capable, both batch). Requires Mac-side action (install + trial); the same `bench.py` re-pointed verifies + measures.
- **R3 — decision framing:** today options (Splash / oMLX) vs vllm-metal when it lands. vllm-metal's Qwen4 lands first as text-only with a 2048-token cap (until the QSA indexer PR); Splash and oMLX both give full 1M context + vision + speculative decoding today. Judge both against the actual research workload (multi-stream agent decode @37k). Hold until R1+R2 have data.

## Considered, not candidates (recorded 2026-12-12)

Ollama (0.40.21+ — Qwen4 day-0, MLX default on Mac since 0.40.0; but no MTP switch exposed and parallel is slot-based, measured ≈ single-stream 4-way — same class as the llama.cpp stopgap); LM Studio (0.4.29+ — serves Qwen4 via MLX/GGUF/Splash engines, 4-slot batching, but proprietary desktop-app form factor — monitor); MTPLX 3.0 / uzu 0.7.10 / mlx-serve 26.12 (newer small engines, Qwen4 claimed, vendor-only numbers — watch, not yet credible); vLLM core / SGLang / TGI / TensorFold (day-0 but NVIDIA-only paths — out of scope on ultravision). llama.cpp — GGUFs exist and are popular (unsloth 24M downloads; ggml-org official repo), arch support merged (69 qwen4-mention PRs incl. PLE conv optimization); viable single-stream stopgap only; off-plan for multi-stream.

## Next steps (when activated)

1. Decide the telemetry-baseline re-run design (a/b/c above) → produce a valid baseline of the live ultravision server.
1. R2: Splash + oMLX measured vs §3 (Mac-side trials; `bench.py` re-pointed).
1. R3: five-way server-method decision framing; user decides.
