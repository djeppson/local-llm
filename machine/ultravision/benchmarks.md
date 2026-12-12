# ultravision benchmark results (2026-12-12)

**A/B test: MoE vs dense on the same hardware, same server method (Splash)**

## 37k context (canonical §3 workload)

| Metric | Qwen4-35B-A3B (MoE, 3B active) | Qwen3.8-27B (dense, hybrid) | Ratio |
| -- | -- | -- | -- |
| **Single decode** | 228.2 tok/s | 117.3 tok/s | **1.95×** |
| **3-way mean/stream** | 188.0 tok/s | 91.7 tok/s | **2.05×** |
| **3-way aggregate** | 564.1 tok/s | 275.2 tok/s | **2.05×** |

**TTFT (cache-confounded):**

- Qwen4 single: 3.945s (disk-cache hit from previous run)
- Qwen3.8 single: 14.94s (cold prefill — dense 27B reads ~13.5 GB)
- Qwen3.8 3-way: 0.047–0.176s (RAM-cache hit from single run)

## 64k context (pressure test)

| Metric | Qwen4-35B-A3B (MoE, 3B active) | Qwen3.8-27B (dense, hybrid) | Ratio |
| -- | -- | -- | -- |
| **Single decode** | 274.6 tok/s | 107.2 tok/s | **2.56×** |
| **3-way mean/stream** | 180.4 tok/s | 77.9 tok/s | **2.32×** |
| **3-way aggregate** | 541.2 tok/s | 233.6 tok/s | **2.32×** |

## Key observations

**At 64K context, the MoE advantage grows** (2.56× vs 1.95× at 37K). The dense model has to read more KV cache per token as context grows, while the MoE only reads the active 3B params + a smaller KV cache.

## Architecture-class difference

The measured numbers (228/564 tok/s for Qwen4, 117/275 tok/s for Qwen3.8) are **2–2.5× higher** than the §3 dense-27B estimates (~40–46 single, ~22–28 3-way). This is an **architecture-class difference**, not a server-method win:

- **Qwen4-35B-A3B:** MoE with 3B active params → ~1.5–2 GB read/token
- **Qwen3.8-27B:** Dense 27B with hybrid linear attention (48/64 layers) + MTP head → effectively lower per-token read than a pure dense model

A fair server-method comparison needs the **same model** on different servers.

## Tooling

**[`bench.py`](bench.py)** — the canonical workload for every server-method candidate: N concurrent streams × ~37k-token context (realistic prose, tokenizer-calibrated via a probe request), streaming measurement of TTFT + sustained decode rate, JSON output. Stdlib only; re-point `--base-url` per candidate (Splash / Ollama / oMLX) so every method is measured on the same workload.

### Running against Ollama

Ollama serves GGUF models on `:11434` with an OpenAI-compatible API. To benchmark a model served by Ollama:

```bash
# Pull the model first
ollama pull qwen3.8:27b

# Run the benchmark
python3 bench.py \
  --base-url http://localhost:11434/v1 \
  --model qwen3.8:27b \
  --scenarios single,3way \
  --context 37000 \
  --output 512 \
  --json results/qwen3.8-ollama.json
```

**Note:** Ollama uses the llama.cpp backend (not MLX like Splash), so the performance numbers will differ. This is a **server-method difference**, not an architecture-class difference.

Acceptance reference: [`llm-server/`](../llm-server/README.md) §3 (single ~40–46 tok/s; 3-way ~22–28 each / ~70–80 agg; cold 37k prefill ~25–30 s).
