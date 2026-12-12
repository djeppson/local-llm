# ultravision server-method decision research

**Status:** research backlog (distilled from benchmark handoff, 2026-12-12)

This doc captures the server-method decision research that was tracked in the benchmark handoff. It complements [`benchmarks.md`](benchmarks.md) (A/B test data) and [`README.md`](README.md) (hardware + live stack).

## The architecture-class question

Qwen4-35B-A3B (MoE, 3B active) vs Qwen3.8-27B (dense, 27B params). The [`llm-server/`](../llm-server/README.md) §3 acceptance criteria were written for dense-27B (~40–46 tok/s single, ~22–28 each 3-way). Qwen4 measures 6–8× higher (289 tok/s single, 596 aggregate 3-way in the handoff's valid re-run) — but that's an **architecture-class difference**, not a server-method win. A fair comparison needs the **same model** on different servers.

**What this enables:** A/B testing between MoE and dense architectures on the same hardware, with the same server method (Splash). You can now measure "how does ultravision behave with these two model types?" directly.

## Research queue

### R1 landscape review (done 2026-12-12)

Splash and oMLX can serve Qwen4 today, both batch-capable → five server-method options total; Ollama / LM Studio recorded considered-excluded (see below). macOS 27.2.1 passes both version gates.

### R1-b — oMLX (deferred backlog)

**Brief:**

- **LAN serving + auth + 96 GB memory budget** (model `mlx-community/Qwen4-35B-A3B-oQ4e-mtp`, 35.2 GB file, 22.4 GB resident with SSD offload)
- **Trust Remote Code re-check against the current revision** — tokenizer ships as code; a third party statically reviewed the 4 files (no network/subprocess/eval)
- **Trial recipe + verification**

**Entry points:** jundot/omlx README + 0.8.5 / 0.8.6rc1 release notes (Qwen4, DFlash, batching, SSD KV).

**Caveats:** young one-maintainer project; 0.8.6 is rc with fast-churning settings (documented key-loss bug on upgrade). oMLX serves GGUFs via Splash as an external engine — composable with Splash, not purely alternative.

### R2 — measured multi-stream performance vs §3

**Acceptance scenario** (llm-server §3): 3-way @37k on Ultra — est. ~22–28 tok/s each / agg ~70–80.

**Splash vendor numbers** are all M5 Pro 48/64 GB, short prompts; third-party (note.com 2026-12-10, M2 Max 64 GB, both engines on DFlash2): Splash 1.8.0-m1 172 tok/s max decode, 66.7–82.8 at 50K agent context vs oMLX 0.8.6rc1 87.9 / 53.4–55.3.

**Candidate set:** Splash + oMLX (both Qwen4-capable, both batch). Requires Mac-side action (install + trial); the same [`bench.py`](bench.py) re-pointed verifies + measures.

### R3 — decision framing

**Future candidates:** when other servers land support for Qwen4, compare them against the existing options (Splash / oMLX). Judge each candidate against the actual research workload (multi-stream agent decode @37k). Hold until R1+R2 have data.

## Multi-model serving options

**The user's goal:** establish "feel" for how ultravision behaves with different model architectures, with the ability to experiment with new models and switch between them easily.

**Options considered:**

1. **Two Splash instances:** both models resident, switch by changing the port in client config. ✅ Consistent server method, ✅ both models available, ❌ more memory overhead (each instance loads weights independently).

1. **Ollama as multi-model server:** model library, on-demand loading, but GGUF/llama.cpp backend only (no MLX). ✅ Easy to switch models, ❌ no specialized optimizations (no DFlash2, no Splash's Metal kernels).

1. **LM Studio as multi-model server:** supports multiple models, has both MLX and llama.cpp backends, but proprietary desktop-app form factor.

**The tradeoff:** running two Splash instances preserves the performance you've already tuned (289 tok/s for Qwen4), but adds memory overhead. Running Ollama or LM Studio as the multi-model server is more convenient but loses Splash's optimizations.

**Current decision (2026-12-12):** two-method architecture — **Splash (:8000, Qwen4, 50G cap)** for core workloads + **Ollama (:11434, experimental, 20G budget)** for multi-model serving. The second Splash instance (:8001, Qwen3.8) was ephemeral (testing only), not a permanent server.

**Memory budget (96 GB total):**
- Splash Qwen4 (:8000): 50G
- Ollama (experimental): 20G
- macOS + headroom: 26G

**Rationale:** Ollama provides easy model switching without the memory overhead of running two Splash instances. The 20G budget is a guideline, not a hard cap (Ollama uses on-demand loading).

## Benchmark numbers note

The handoff's "valid re-run" (2026-12-12, thinking disabled) measured:

- **single @37k:** 289.1 tok/s (321 content tokens, 0 reasoning, `finish=stop`; TTFT 3.94 s)
- **3-way @37k:** 188.8 / 196.2 / 211.1 tok/s each (mean 198.7, **agg 596.1**; TTFT 0.03–0.06 s)

[`benchmarks.md`](benchmarks.md) records different numbers (228.2 single, 564.1 aggregate for 37k; 274.6 / 541.2 for 64k). These are from different runs or measurement windows. The discrepancy is noted here for transparency; [`benchmarks.md`](benchmarks.md) is the durable record of A/B test data.

## Next steps (when activated)

1. **A/B test MoE vs dense on the same hardware:** run [`bench.py`](bench.py) against `:8000` (Qwen4 MoE) and Ollama-served models to measure the architecture-class difference directly. Establish "feel" for how ultravision behaves with each model type.

1. **Cache-busted cold-prefill measurement:** the current TTFT numbers (3.94 s single, 0.03 s 3-way) are cache-confounded (disk/RAM KV-cache hits). To get a true cold 37k prefill (§3: ~25–30 s), bust the cache (vary the prompt, or clear the disk cache / restart the server — user action on ultravision).

1. **Ollama model library:** explore Ollama's model registry to find experimental models (GGUF format). Ollama provides easy model switching without the memory overhead of running two Splash instances.
