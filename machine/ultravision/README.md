# ultravision — Apple Silicon Mac (LLM server)

User's Mac server for LLM inference. Runs **two serving methods across three endpoints** with dedicated memory budgets:

- **Splash (:8000):** Muse-Glimmer-1.5-30B MLX 4bit, 24G memory cap, 131072 context
- **Splash (:8002):** NemoChonk-Nano-95B-A7B (orchestrator/long-context), 52G memory cap, 131072 context
- **Ollama (:11434):** experimental MLX models, 20G memory guideline, on-demand loading

## Hardware

- **Model:** Mac Studio — Mac17,15 (MHL74LL/A)
- **Chip:** Apple M5 Ultra — 30 CPU cores (10 Super + 20 Performance), 64-core GPU, ~140 TOPS, 1,200 GB/s bandwidth
- **Memory:** 96 GB unified
- **macOS:** 27.3.1 (verified through Splash status on 2026-12-30)
- **Access:** `ssh ultravision` alias (verified working 2026-12-12). The dj7900 container has no ssh client — ultravision-side changes are user-applied; this repo prepares recipes and verifies over the LAN.

## Live stack (as of 2026-12-30)

**Splash** (brew, `incoai/tap/splash`; last recorded version 1.8.0) serves Muse-Glimmer on `:8000` and NemoChonk on `:8002`.

**Ollama 0.40.26** (brew) remains available for experimental MLX models. On 2026-12-30 its plist was moved into `~/` and the system service was booted out so it does not reload on reboot; use the command line for quick tests. Earlier verification showed `/api/version` returning `0.40.26` and Muse loaded with `context_length: 131072`. Available models include `muse-glimmer-1.5:30b`, `qwen4:35b-a3b`, and `qwen3.8:27b`; their Ollama metadata reports the MLX runner.

### :8000 — Muse-Glimmer-1.5-30B-MLX-4bit

- **Model:** `mlx-community/Muse-Glimmer-1.5-30B-MLX-4bit`
- **Observed limits:** `--max-memory 24G`, `--max-concurrent-requests 6`, `--max-context 131072`, `--kv-format int8`, `--state-format bf16`
- **Served context:** `/v1/models` reports `max_model_len: 131072` and `context_length: 131072`
- **Status at verification:** weights were idle-released (`weights.released: true`, `idle_release_seconds: 600`); the next request reloads them. Peak Metal memory was approximately 21.96 GiB, with approximately 0.32 GiB current while released.

### :8002 — NemoChonk-Nano-95B-A7B (MoE, large-context orchestrator) [evaluating]

- **Model:** `mlx-community/NemoChonk-Nano-95B-A7B-Preview-oQ3e-mtp`
- **Observed limits:** `--max-memory 52G`, `--max-concurrent-requests 2`, `--max-context 131072`, `--kv-format int8`, `--state-format bf16`; the concurrency limit was tuned down after observing cache pressure during massive multi-turn conversations
- **Served context:** `/v1/models` reports `max_model_len: 131072` and `context_length: 131072`
- **Status at verification:** weights were released through `/v1/memory/release`; the next request reloads them. Peak Metal memory before release was approximately 49.36 GiB.
- **Workload characteristics:** Long-context orchestration workloads make cache hit rate and memory pressure important. Fully cached prompts can have low TTFT, while cache misses or eviction/reload cycles can increase latency.

## Authentication

`SPLASH_API_KEY` set (user decision 2026-12-12, superseding the earlier no-key-on-LAN decision); unauthenticated requests get 401.

**Key persistence:** system LaunchDaemon — `/Library/LaunchDaemons/com.incoai.splash.muse.plist` (`root:wheel`, chmod 600; key in `EnvironmentVariables`, not on the command line, so it stays out of `ps`). Converted from the per-user LaunchAgent (`~/Library/LaunchAgents/`, `gui/$(id -u)` domain) to the `system` domain so the server starts at boot without a login, running as `jeppson` via `UserName` (with explicit `HOME`). The old agent plist is kept as rollback until the daemon survives a reboot.

## Ollama (experimental MLX models)

Ollama remains available for experimentation with new models, with a dedicated 20G memory guideline rather than a hard limit. Quick tests should run from the command line; the plist was moved into `~/` and the system service was booted out on 2026-12-30 so it does not reload on reboot. Splash remains plist-managed.

Start a quick local server with:

```bash
ollama serve
```

When it is running, verify the available models and loaded context with:

```bash
curl -sS http://127.0.0.1:11434/api/tags
curl -sS http://127.0.0.1:11434/api/ps
```

For LAN benchmark access, set `OLLAMA_HOST=0.0.0.0:11434` when starting it manually; otherwise the default loopback bind is sufficient for local tests. If you later use the plist, verify its `OLLAMA_NUM_PARALLEL` value before changing it; command-line launches do not inherit plist environment variables. `1` can serialize server-side inference, and raising it multiplies KV allocation.

## Memory budget (96 GB total)

**Current split (verified 2026-12-30):**

| Port | Model | Engine memory cap | Observed Metal footprint | Notes |
| -- | -- | -: | -: | -- |
| **:8000** | Muse-Glimmer-1.5-30B-MLX-4bit | **24 GiB** | Weights released; peak ~21.96 GiB, current ~0.32 GiB | 6 concurrent requests; 131072 context |
| **:8002** | NemoChonk-Nano-95B-A7B | **52 GiB** | Weights released; peak before release ~49.36 GiB | 2 concurrent requests; 131072 context |
| **:11434** | Ollama MLX models | 20 GiB guideline | Muse loaded during earlier verification; approximately 19.3 GB `size_vram` | No hard limit; command-line quick tests, not boot-loaded |

**Total declared Splash budgets:** 76 GiB, leaving approximately 20 GiB for macOS, file cache, and other workloads. The Ollama guideline is not a hard allocation.

The engine cap is a serving budget, not a reservation for weights or KV cache. Observed Metal footprint includes weights, KV cache, recurrent states, and runtime allocations; report those components separately when diagnosing pressure. Guardian HAP classifiers, if present in another part of the stack, are separate from generative Guardian LLMs and are not included in these generative serving budgets.

### Performance notes

- **:8000:** idle weight release saves memory but makes the next request pay reload latency.
- **:8002:** cache hit rate and memory pressure can cause substantial TTFT and decode variance; use the benchmark script to measure queueing and throughput rather than relying on word-count-only prototypes.

## Concurrency benchmark

`benchmark.py` is the maintained replacement for the prototype `test-*` scripts and `simple-test.sh`. It uses one client worker per lane, runs each lane's rounds sequentially, sends streaming requests through curl, and reports request errors rather than hiding them. `start-muse.sh` remains a separate launcher. Set `SPLASH_API_KEY` in the host shell for authenticated Splash requests; Ollama's endpoint is normally unauthenticated, so `OLLAMA_API_KEY` is optional. Reported words include streamed reasoning and content; aggregate throughput uses the total benchmark wall time.

A single-request smoke test:

```bash
python3 machine/ultravision/benchmark.py \
  --endpoint http://192.168.7.11:8000/v1/chat/completions \
  --model mlx-community/Muse-Glimmer-1.5-30B-MLX-4bit \
  --lanes 1 --rounds 1 \
  --prompt 'Say hello in one word.' \
  --output-tokens 50 --timeout 120 \
  --api-key-env SPLASH_API_KEY
```

Splash Muse with six concurrent lanes and large generated prompts:

```bash
python3 machine/ultravision/benchmark.py \
  --endpoint http://192.168.7.11:8000/v1/chat/completions \
  --model mlx-community/Muse-Glimmer-1.5-30B-MLX-4bit \
  --lanes 6 --rounds 1 --context-size 65536 \
  --output-tokens 8192 --timeout 1800 \
  --api-key-env SPLASH_API_KEY
```

Splash NemoChonk with two concurrent lanes:

```bash
python3 machine/ultravision/benchmark.py \
  --endpoint http://192.168.7.11:8002/v1/chat/completions \
  --model mlx-community/NemoChonk-Nano-95B-A7B-Preview-oQ3e-mtp \
  --lanes 2 --rounds 1 --context-size 65536 \
  --output-tokens 8192 --timeout 1800 \
  --api-key-env SPLASH_API_KEY
```

Ollama Muse with six client workers:

```bash
python3 machine/ultravision/benchmark.py \
  --endpoint http://192.168.7.11:11434/v1/chat/completions \
  --model muse-glimmer-1.5:30b \
  --lanes 6 --rounds 1 --context-size 65536 \
  --output-tokens 8192 --timeout 1800 \
  --api-key-env OLLAMA_API_KEY
```

Use `--prompt-file PATH` instead of `--prompt` for a custom prompt file. `{lane}` and `{round}` placeholders are replaced in either form. `--context-size` controls only the generated built-in prompt; Ollama's server context is set by its launch configuration or a Modelfile, not by a per-request field. Command-line launches do not inherit plist environment variables. `OLLAMA_NUM_PARALLEL=1` can serialize server-side inference, so client concurrency and server queueing are reported separately. The benchmark prints client TTFT and decode latency, server timings when supplied, decode throughput, aggregate throughput, and queueing. Server TTFT, decode latency, and queueing are `n/a` when the backend does not expose those fields; client-observed timings remain available.

## Detailed documentation

- **Setup and workflow:** [`docs/splash-server-workflow.md`](../../docs/splash-server-workflow.md) — running and promoting servers
- **Ollama (dj7900):** [`docs/ollama.md`](../../docs/ollama.md) — Ollama setup on Arch Linux (different platform, ROCm backend, podman compose)
- **Splash research:** [`docs/splash-recipe.md`](../../docs/splash-recipe.md) and [`docs/splash-research-brief.md`](../../docs/splash-research-brief.md)
