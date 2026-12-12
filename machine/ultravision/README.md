# ultravision — Apple Silicon Mac (LLM server)

User's Mac server for LLM inference. Runs **Splash** (incoai/splash) as the OpenAI-compatible API server since 2026-12-12, serving Qwen4-35B-A3B; vllm-metal 0.34.0 remains installed as the rollback path (manual venv; install verified end-to-end 2026-12-12).

## Hardware (summary)

- **Model:** Mac Studio — Mac17,15 (MHL74LL/A)
- **Chip:** Apple M5 Ultra — 30 CPU cores (10 Super + 20 Performance); per the [`llm-server/`](../llm-server/README.md) reference: 64-core GPU, ~140 TOPS, 1,200 GB/s bandwidth
- **Memory:** 96 GB unified — the "selected" machine from the llm-server plan
- **macOS:** 27.2.1 (build 26B131) — confirmed via `sw_vers` 2026-12-12 (was "15+ implied by the vllm-metal wheel tag").
- **Access:** the user's machine has an `ssh ultravision` alias (verified working 2026-12-12). The dj7900 container has no ssh client — ultravision-side changes are user-applied; this repo prepares recipes and verifies over the LAN.
- **Shell trap (ultravision zsh):** interactive comments are off by default there, so pasted multi-line blocks containing `#` annotation lines can die with parse errors (observed 2026-12-12 — a commented line containing the reserved word `else`). Paste comment-free blocks, or `setopt interactive_comments` first.

## Live stack (as of 2026-12-12)

- **Splash 1.8.0** (brew, `incoai/tap/splash`) serving **`mlx-community/Qwen4-35B-A3B-4bit`** on `:8000` — verified from the dj7900 container 2026-12-12: chat completion + vision, decode 290.9–321.7 tok/s, prefill 749–1418 tok/s, TTFT 38–68 ms, DFlash2 speculation active. Flags: `--max-memory 60G --kv-format int8 --max-cache-disk 256G --expert-memory auto --ple-memory auto --state-format bf16 --max-concurrent-requests 4 --max-context 96000 --allowed-host ultravision` (disk survey: 813 GiB free). Concurrency 4 × 96K context is the live tuning point — the 4-way batch is the goal, so context is capped at 96000 rather than the model's 1M native.
- **Auth:** `SPLASH_API_KEY` set (user decision 2026-12-12, superseding the earlier no-key-on-LAN decision); unauthenticated requests get 401 (negative test verified from the dj7900 container 2026-12-12); chat page/`/health`/`/ready` stay open by Splash design. **Key persistence: launchd LaunchAgent** — `~/Library/LaunchAgents/com.incoai.splash.plist` (chmod 600; key in `EnvironmentVariables`, not on the command line, so it stays out of `ps`; `RunAtLoad` + `KeepAlive` — Splash starts at GUI login and is restarted if it dies; applied + verified 2026-12-12).
  - **Note (for future ultravision work):** the current setup uses a static, long-lived API key with no expiration. This is a deliberate trade-off for a single-user LAN server, but it's worth reconsidering when you next work on ultravision — ephemeral, scoped credentials would be more aligned with modern guidance.
- **vllm-metal 0.34.0** (plugin) + **vllm 0.34.0+cpu** (core), installed in a manual venv at `~/.venv-vllm-metal` — **not** brew; see trap below. **Stopped 2026-12-12** (`pkill -f vllm`); kept as rollback (command in the section below).
- Torch stack: `torch 2.16.0.dev20261130` / `torchvision 0.30.0.dev20261130` / `torchaudio 2.11.0.dev20261130` — nightly override, deliberate (see trap).
- Note: Qwen3 models are hybrid-reasoning — with a small `max_tokens` the whole budget can be consumed by internal thinking (`finish_reason: "length"`). Expected behavior, not a bug. (Qwen4 is hybrid-reasoning too — `/v1/models` reports `reasoning.thinks: true`, default effort `high`.)

## Serving Qwen3.8-27B (retired fallback — stopped 2026-12-12)

**Status 2026-12-12:** Splash verified working from the dj7900 container (chat + vision); this vllm-metal serve was stopped (`pkill -f vllm`) and is kept only as a rollback path (command below). Benchmarking/telemetry work is a separate, deferred handoff.

Qwen4-35B-A3B is **not servable on vllm-metal today** — the paged hybrid runtime assumes one state kind per model and Qwen4 carries two (GDN + PLE). Tracked upstream: [vllm-project/vllm-metal#1485](https://github.com/vllm-project/vllm-metal/issues/1485) (dual-state-kind hybrid PR #1532 + Qwen4 text serving PR #1533, both open as of 2026-12-12) — an upgrade path to watch, not the current gate.

Qwen3.8-27B (arch `Qwen3_5ForConditionalGeneration` — the same family row vllm-metal already serves) is on the supported-models list and fits 96 GB with room to spare: the 4-bit MLX checkpoint is **16.1 GB** (HF-listed); the 8-bit variant (~29.5 GB) is also in the OpenCode provider config, but **4-bit is what's served**.

```bash
# stop the Qwen3-0.6B smoke-test server first (port 8000)
pkill -f vllm

source ~/.venv-vllm-metal/bin/activate
vllm serve mlx-community/Qwen3.8-27B-4bit \
  --host 0.0.0.0 --port 8000 \
  --max-model-len 96000 \
  --max-num-batched-tokens 4096 \
  --enable-auto-tool-choice --tool-call-parser qwen3_coder \
  --reasoning-parser qwen3
```

- First run downloads ~16.1 GB.
- Flags follow the official "Recipes by Mac Memory" pattern (16 GB tier) scaled up for 96 GB; `--max-model-len` is the knob if startup complains about memory.
- If `--tool-call-parser qwen3_coder` is rejected by this version, drop the tool/reasoning flags — plain chat works without them.
- Verify with `curl -s http://127.0.0.1:8000/v1/models`, then a chat completion; record measured throughput in `telemetry/` against the [`llm-server/`](../llm-server/README.md) §3 estimates.
- The standard 37k multi-stream measurement is automated by `bench.py` in this directory (run from the Linux box; re-point `--base-url` per candidate; JSON output for the record).

## Serving Qwen4-35B-A3B via Splash (live — verified 2026-12-12)

Splash ([incoai/splash](https://github.com/incoai/splash), Apache-2.0) serves Qwen4-35B-A3B today — 1.7.6 (2026-12-04) added it; **run 1.8.0+** (+16.5% agent decode, NVFP4 KV option). Recipe researched 2026-12-12 (full sourced version in [`docs/splash-recipe.md`](../../docs/splash-recipe.md), with the research brief alongside it).

```bash
brew install incoai/tap/splash   # or Splash.dmg from releases; splash --version → 1.8.x
pkill -f vllm                   # on ultravision: stop the retired fallback, free :8000 + RAM

export SPLASH_API_KEY='<long-random-string>'   # see auth note below
splash serve --model mlx-community/Qwen4-35B-A3B-4bit \
  --host 0.0.0.0 --port 8000 \
  --api-key "$SPLASH_API_KEY" \
  --allowed-host ultravision \
  --max-memory 60G \
  --kv-format int8 \
  --max-cache-disk 256G \
  --expert-memory auto \
  --ple-memory auto \
  --state-format bf16 \
  --max-concurrent-requests 4 \
  --max-context 96000
```

- **Artifact:** start with `mlx-community/Qwen4-35B-A3B-4bit` (vision tower included; **not** Unsloth's MLX 4-bit — those uploads are text-only). Fallback if quality is marginal: `unsloth/Qwen4-35B-A3B-GGUF:UD-Q4_K_M` (23.66 GB shards; ~33.5 GiB resident with the PLE table; needs `--mmproj` for vision).
- **First serve downloads** weights + the DFlash2 draft (~0.79 GB, `RadixArk/Qwen4-35B-A3B-Dflash2`, auto-selected — leave `--draft-model` unset). First *request* pays weight-load + PLE-table construction (~10.7 GiB) — never benchmark cold.
- **Auth:** off by default; with a key set, the chat page, `/health`, `/ready` stay open. `--host` takes a bare address — no `host:port` form. **Resolved 2026-12-12: the key is set** (user decision, superseding the earlier no-key-on-LAN decision).
- **Host-header validation:** Splash checks the `Host` header against an allowlist. The bare-IP form (`http://192.168.7.11:8000/v1`) passes by default; a **hostname** form (`http://ultravision:8000/v1`) 403s ("Host ultravision is not allowed") unless `--allowed-host ultravision` is in the serve args. The flag is **additive** — verified 2026-12-12 that localhost clients on ultravision itself are unbroken with it set. The live LaunchAgent plist carries it; any client using the hostname form depends on it.
- **`--max-cache-disk 256G`** overrides the documented 32 GiB auto cap — disk survey done 2026-12-12: 813 GiB free, value confirmed.
- **Stop/rollback:** Splash is launchd-managed — stop with `launchctl bootout gui/$(id -u)/com.incoai.splash` (Ctrl+C no longer applies); restore the fallback with the `vllm serve` command in the section above.
- **Verified from the dj7900 container 2026-12-12:** `/v1/models` (with bearer) lists `mlx-community/Qwen4-35B-A3B-4bit` (96000 ctx, `vision: true`); chat completion + vision probe passed (decode 290.9–321.7 tok/s; DFlash2 active).

## Trap: vllm-metal 0.34.0 Homebrew install is broken

`brew install vllm-project/vllm-metal/vllm-metal` fails with:

```
ERROR: No matching distribution found for torchvision==0.30.0.dev20261013
```

**Root cause:** the 0.34.0 formula pins the torch/torchvision/torchaudio nightly dev snapshots at exact dates (`dev20261013`). PyTorch's nightly index keeps a rolling window (~60 days) and pruned those snapshots around early December 2026. `torch` may still resolve from a local pip cache; `torchvision` has no source left.

**Upstream status:** [vllm-project/vllm-metal#1546](https://github.com/vllm-project/vllm-metal/pull/1546) (opened 2026-12-11) re-pins all three to `dev20261130` — "the last 2.16 nightly" (later snapshots are the 2.17 line; don't drift past it). **Merged 2026-12-12** — the fix lands in the next vllm-metal release; until then the venv workaround stands. The official `install.sh` path hits the same wall on 0.34.0 — don't bother with it.

## Workaround (manual venv — what actually worked)

Replicates the formula's steps with surviving pins:

```bash
python3.12 -m venv ~/.venv-vllm-metal

# vLLM core + Metal plugin — same wheel URLs the brew formula uses
~/.venv-vllm-metal/bin/pip install \
  "https://github.com/vllm-project/vllm/releases/download/v0.34.0/vllm-0.34.0%2Bcpu-cp38-abi3-macosx_11_0_arm64.whl" \
  "https://github.com/vllm-project/vllm-metal/releases/download/v0.34.0/vllm_metal-0.34.0-cp312-cp312-macosx_15_0_arm64.whl"

# torch stack at the pins upstream is moving to (20261130, not the pruned 20261013)
~/.venv-vllm-metal/bin/pip install \
  "torch==2.16.0.dev20261130" "torchvision==0.30.0.dev20261130" "torchaudio==2.11.0.dev20261130" \
  --extra-index-url https://download.pytorch.org/whl/nightly/cpu

# optional: mirror what brew would have linked
ln -s ~/.venv-vllm-metal/bin/vllm /opt/homebrew/bin/vllm
```

pip prints a resolver-conflict warning (`vllm 0.34.0+cpu requires torch==2.14.0 ... but you have torch 2.16.0.dev...`). **Expected and harmless** — the brew formula produces this same "inconsistent" state by design, overriding vLLM's declared torch pin. The nightly override only affects the experimental MPS backend (~15% throughput per PR #1546's table); the primary MLX path is identical either way.

## Treadmill — what breaks next

- Nightly dev wheels are pruned ~60 days after build: `dev20261130` vanishes around late January 2027 and this exact failure recurs on any reinstall.
- Durable fix: the upstream release carrying PR #1546 — when it ships, `brew install vllm-project/vllm-metal/vllm-metal` should work and `rm -rf ~/.venv-vllm-metal` cleans up. Check that PR's status before re-deriving any of this from scratch.
