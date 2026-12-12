# ultravision — Apple Silicon Mac (LLM server)

User's Mac server for LLM inference. Runs **two concurrent Splash instances** serving different model architectures on separate ports for A/B testing:

- **`:8000`** — Qwen4-35B-A3B (MoE, 3B active), 50G memory cap, 96K context
- **`:8001`** — Qwen3.8-27B (dense, hybrid linear attention + MTP), 35G memory cap, 96K context

## Hardware

- **Model:** Mac Studio — Mac17,15 (MHL74LL/A)
- **Chip:** Apple M5 Ultra — 30 CPU cores (10 Super + 20 Performance), 64-core GPU, ~140 TOPS, 1,200 GB/s bandwidth
- **Memory:** 96 GB unified
- **macOS:** 27.2.1 (build 26B131)
- **Access:** `ssh ultravision` alias (verified working 2026-12-12). The dj7900 container has no ssh client — ultravision-side changes are user-applied; this repo prepares recipes and verifies over the LAN.

## Live stack (as of 2026-12-12)

**Splash 1.8.0** (brew, `incoai/tap/splash`) serving two models concurrently:

### :8000 — Qwen4-35B-A3B (MoE, 3B active)

- **Model:** `mlx-community/Qwen4-35B-A3B-4bit`
- **Flags:** `--max-memory 50G --kv-format int8 --max-cache-disk 256G --expert-memory auto --ple-memory auto --state-format bf16 --max-concurrent-requests 4 --max-context 96000 --allowed-host ultravision`
- **Architecture:** MoE with 3B active params (~1.5–2 GB read/token), 96K context cap for 4-way batching

### :8001 — Qwen3.8-27B (dense, hybrid linear attention + MTP)

- **Model:** `mlx-community/Qwen3.8-27B-4bit`
- **Flags:** `--max-memory 35G --kv-format int8 --max-cache-disk 256G --max-concurrent-requests 4 --max-context 96000 --allowed-host ultravision`
- **Architecture:** 27B dense model with hybrid linear attention (48/64 layers linear, 16/64 full attention) and built-in MTP head

## Authentication

`SPLASH_API_KEY` set (user decision 2026-12-12, superseding the earlier no-key-on-LAN decision); unauthenticated requests get 401.

**Key persistence:** launchd LaunchAgent — `~/Library/LaunchAgents/com.incoai.splash.plist` (chmod 600; key in `EnvironmentVariables`, not on the command line, so it stays out of `ps`).

## Memory budget (96 GB total)

**Two-server split:**

- **`:8000` (Qwen4):** `--max-memory 50G`
- **`:8001` (Qwen3.8):** `--max-memory 35G`
- **Total:** 85 GB, leaving ~11 GB for macOS + headroom

Both models can run at full 96K context concurrently. The memory caps are limits, not reservations — actual usage depends on KV cache growth, batch size, and activations.

## Detailed documentation

- **Setup and workflow:** [`docs/splash-server-workflow.md`](../../docs/splash-server-workflow.md) — running and promoting servers
- **Benchmark results:** [`machine/ultravision/benchmarks.md`](benchmarks.md) — A/B test data and analysis
- **Server-method decision research:** [`machine/ultravision/server-method-decision.md`](server-method-decision.md) — research queue (oMLX brief, multi-stream performance, decision framing)
- **Splash research:** [`docs/splash-recipe.md`](../../docs/splash-recipe.md) and [`docs/splash-research-brief.md`](../../docs/splash-research-brief.md)
