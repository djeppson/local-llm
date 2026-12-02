# M5 Ultra 96GB — Theoretical Performance Reference

Distilled from shared workstation research (2026-11-19 through 2026-11-30). Decision context removed — this document focuses on theoretical performance characteristics.

**Hardware in scope:**

- **7900 XTX 24GB** — current baseline (dj7900)
- **M5 Max 128GB** — unchosen alternative
- **M5 Ultra 96GB** — selected

______________________________________________________________________

## 1. Memory bandwidth physics

**For autoregressive generation, each output token requires reading the entire model from DRAM.** Generation is memory-bandwidth-bound, not compute-bound.

Per-token cost on a 27B model at 4-bit, 37k context: **~23.5 GB read** (18 GB model + 5.5 GB KV) vs **~54 GFLOP of compute**:

|                                  | Compute time | Memory read |    Bottleneck     |
| :------------------------------- | :----------: | :---------: | :---------------: |
| M5 Max (~70 TOPS, 614 GB/s)      |   ~0.8 ms    |   ~38 ms    | **Memory** (~45×) |
| M5 Ultra (~140 TOPS, 1,200 GB/s) |   ~0.4 ms    |   ~20 ms    | **Memory** (~50×) |

On both tiers the math finishes before the read does — extra compute is wasted for generation.

### The bandwidth ceiling

```
tok/s ≈ bandwidth ÷ (model_bytes + KV_cache_bytes)
```

27B 4-bit @ 37k: ~23.5 GB/token

- 7900 XTX (960 GB/s): ~41 tok/s ceiling
- M5 Max (614 GB/s): ~26 tok/s ceiling
- M5 Ultra (1,200 GB/s): ~51 tok/s ceiling

**X% more bandwidth ≈ X% more throughput for a 27B-class model.** Real-world numbers land at ~70% of the raw ceiling (overheads, scheduling) — see §3.

### Where FLOPS *do* matter (the bound shifts)

| Workload                        |             Bound by             |
| :------------------------------ | :------------------------------: |
| 27B generation (4-bit)          |              Memory              |
| 27B **prefill** (long contexts) |             Compute              |
| 7B/14B generation               |              Mixed               |
| Fine-tuning / training          | Compute (and total memory first) |

### Longevity: what would shift the bottleneck

Over a 3-year horizon the bottleneck does **not** fully migrate to compute (65–70% confidence), but the composition shifts from bandwidth toward **capacity**:

- **MoE:** active params per token drop to ~3B (e.g. GLM-4.7-Flash, Qwen3.6 35B-A3B, gpt-oss-120b is 117B/5.1B) — only ~1.5–2 GB read per token. A 273 GB/s DGX Spark decodes gpt-oss-120b at 41 tok/s vs the 1,200 GB/s Mac's 34. **Bandwidth stops differentiating; the full expert set must still sit in RAM**, so unified *capacity* is what makes 100B+ MoE feasible desk-side.
- **Extreme quant:** post-training 2-bit still collapses; native ternary works but tops out at ~2B params. 4-bit remains the practical floor.
- **NCM/diffusion LLMs:** real (Mercury 2.5 in production at 1,100+ tok/s; Google's DiffusionGemma shipped June 2026) but API-locked and Haiku/Flash-class. A 27B-class open-weight diffusion coding model by ~2028 is what would break the moat.
- **KV compression (MLA/GQA):** shrinks KV everywhere equally — neutral, helps both branches.

**Synthesis:** underwrite capacity, not bandwidth. The Mac's known weak flank is compute (gpt-oss-120b decode falls to ~6 tok/s at long context where prefill/attention dominate).

______________________________________________________________________

## 2. Hardware specs

|               |    7900 XTX    |      M5 Max 128 GB      | M5 Ultra 96 GB |
| :------------ | :------------: | :---------------------: | :------------: |
| Memory        | 24 GB VRAM[^1] |     128 GB unified      | 96 GB unified  |
| Bandwidth     |    960 GB/s    |        614 GB/s         |   1,200 GB/s   |
| Neural Engine |       —        |         16-core         |    32-core     |
| GPU cores     |      6144      |         40-core         |    64-core     |
| Form factor   | Discrete card  | MacBook Pro, Mac Studio |   Mac Studio   |

\[^1\]: Discrete VRAM cannot spill to system RAM. Once the model + KV exceeds 24 GB, the workload fails. Unified memory (Apple Silicon) can address the full pool.

> **M5 Max 128 GB** exists only on the 40-core GPU tier at 614 GB/s — no bandwidth gain over the 64 GB Max, only capacity. Apple specs: [M5 Max / M5 Ultra](https://support.apple.com/en-us/128107) · [MacBook Pro M5 Max](https://support.apple.com/en-us/126318)

______________________________________________________________________

## 3. Real-world benchmarks

Measured anchors (27B-class 4-bit, ~16 GB):

| Setup                            |   tok/s   | Notes                            |
| :------------------------------- | :-------: | :------------------------------- |
| M5 Ultra MLX single @512 ctx     |   54.7    | 73% of bandwidth ceiling         |
| M5 Ultra MLX single @32k prompt  |   42.6    | prefill 1,526 t/s (NetworkChuck) |
| M5 Ultra llama.cpp `-np 8`       | 10.9 each | Metal dense batching is bad      |
| M5 Max oMLX single               |   32.1    | 84% of ceiling                   |
| M3 Ultra llama.cpp 4-way batched | 9.0 each  | Ultra-class calibration          |

Real efficiency fraction is **~66–84% of the bandwidth ceiling (center ~70%)**.

Prefill, dense 27B: Ultra ~1,300–1,500 t/s @15–60k; Max ~950 t/s @4k.

### Corrected numbers for the target workload

Batching stack: **oMLX / Splash / vLLM-metal / TensorFold — avoid llama.cpp for multi-stream.**

| Scenario                    |            tok/s (est.)             |
| :-------------------------- | :---------------------------------: |
| Ultra single @37k           |             **~40–46**              |
| Max single @37k             |    **~26–32** (~22–24 llama.cpp)    |
| Ultra 2-way @37k            |             ~28–32 each             |
| Ultra 3-way @37k            |    **~22–28 each** (agg ~70–80)     |
| Max 3-way @37k              |      ~13–16 each (agg ~40–48)       |
| Max 128 gpt-oss-120b single | **~60–90** (MoE decode; Ultra ~104) |
| **Cold 37k prefill**        |    Ultra ~25–30 s / Max ~45–55 s    |

Caveat: no direct 3-concurrent dense-27B @37k measurement on Ultra exists — interpolated from M3 Ultra batch shape + physics. Qwen3.8's hybrid attention (16/64 layers keep KV) may make the 5.5 GB/stream KV assumption ~4× too big, which would favor 3-way throughput.

______________________________________________________________________

## 4. Model fit by memory tier

What fits where, grounded in llmcheck's open dataset (v2026-11-28, 136 models):

| Tier                 | What fits                                                     | Key constraint                                            |
| :------------------- | :------------------------------------------------------------ | :-------------------------------------------------------- |
| **24 GB** (7900 XTX) | Up to ~30B 4-bit, tight KV at 37k                             | Single subagent maximum; no 70B+ models                   |
| **96 GB** (M5 Ultra) | Up to ~120B 4-bit + KV; gpt-oss-120b, Inkling-Small 276B      | Cannot run the 280–320B "Flash" tier at usable context    |
| **128 GB** (M5 Max)  | Up to ~160B 4-bit; GLM-5.3-Flash, DeepSeek V4 Flash at 1M ctx | Half the decode speed of Ultra for bandwidth-bound models |

### The 7 models that fit 128 GB but not 96 GB

These are the current-generation differentiators — all in the 280–320B "Flash" agentic tier:

| Model (2026 gen)                            | Total / active | Min. usable quant | Fit verdict                                            |
| :------------------------------------------ | :------------- | :---------------: | :----------------------------------------------------- |
| **GLM-5.3-Flash** (MIT)                     | 320B / 18B     |     93–128 GB     | 128 GB: loads with headroom · 96 GB: no KV headroom ❌ |
| **DeepSeek V4 Flash** (MIT)                 | 284B / 13B     |      120 GB       | 128 GB: loads, tight headroom at long ctx · 96 GB: ❌  |
| **DeepSeek V4 Flash Vision-Exp** (MIT)      | 305B / 13B     |      120 GB       | same as above                                          |
| **Step-3.5-Flash** (Apache 2.0)             | 196B / 11B     |      120 GB       | 128 GB: fits to ~200K ctx ✅ · 96 GB: ❌               |
| **Qwen3.8-Flash-Next** (Qwen Custom)        | 125B / 6B      |      120 GB       | 128 GB: fits ✅ · 96 GB: ❌                            |
| **dots3-note** preview (Apache 2.0)         | 280B / 16B     |      120 GB       | 128 GB: fits to 512K ctx ✅ · 96 GB: ❌                |
| **Qwen3-235B-A22B** (Apache 2.0, prior gen) | 235B / 22B     |      128 GB       | 128 GB: tight, short ctx · 96 GB: ❌                   |

### What 96 GB Ultra still gets

- **Inkling-Small** (Thinking Machines, Apache 2.0): 276B / 12B active — listed at 96 GB, likely too tight in practice. **Upper bound of the 96 GB range, marginal.**
- MiniMax-M2.7 (228.7B, 82 GB), Ling-3.0 Flash (124B, 96 GB), Mixtral 8x22B (88 GB), Laguna S 2.1 (118B, 96 GB) — all listed at or near 96 GB, similar caveat applies

### Speed trade-off for the 128 GB tier

All 11–18B-active MoEs, so decode is active-weight-bound — on 614 GB/s Max expect roughly **half the tok/s** of the same model on 1,200 GB/s Ultra (~13–18 vs ~26–40 tok/s class).

**Bottom line:** 128 GB loads the 280–320B Flash tier (GLM-5.3-Flash, DeepSeek V4 Flash) that 96 GB cannot. 96 GB covers the 120–235B class (gpt-oss-120b, MiniMax-M2.7, Inkling-Small) with faster decode.

______________________________________________________________________

## 5. Usage tracking with `opencode stats`

The ground-truth source for token usage and cost is **OpenCode V2's native `opencode stats` command** — no API calls, no credentials, reads the local session DB.

### Where the knowledge lives

- **`opencode/skills/usage-stats/SKILL.md`** — repo-local skill, progressive disclosure. Documents the flags, derived metrics, and calibration workflow. **Read this first if re-pulling or re-calibrating.**
- **`machine/llm-server/token-burn-calculator.py`** — pure-Python synthetic CPT renderer. Defaults calibrated 2026-11-20 (`--input 0.90`, `--cache 0.85`).

### Flags worth knowing

`--days N` / `--year` / `--all` (window) · `--models` (per-model breakdown) · `--cost` (recorded spend) · `--json` (machine-readable). Combine as `opencode stats --days 30 --cost --models --json`.

### Derived metrics

- `input fraction = input / (input + output)` — the calculator's `--input` denominator
- `cached input % = cache.read / (cache.read + input)`
- `billable IF = input / (input + output + reasoning)` — for reasoning billed at output rate
- Compare against defaults (97% input / 85% cache); flag **>10pp drift as MATERIAL**

### Calibration workflow

Pull `--all`, `--days 90`, `--days 30`, each with `--cost --models --json`. Compute derived metrics for each window. Update `--input` / `--cache` only when a window shows MATERIAL drift that is **forward-looking**.

### Caveats

- **Usage is irregular and history is short** — treat numbers as ballpark, not a clean signal.
- **Cache-read is cumulative** — look at ratios over windows, not raw cumulative numbers.
- **`cost: 0` rows on local providers** — confirm whether truly free or a recording gap.
- **HF provider pricing drifts frequently** — the load-bearing output is the *directional* ranking and factor values, not precise absolute spend.
