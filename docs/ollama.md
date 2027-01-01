# Ollama on dj7900

How Ollama is set up on the LLM host. This guide describes current Compose-managed deployment; dated installation history appears below.

## TL;DR

- **What** — Ollama serving local models through its native API and an OpenAI-compatible API
- **How it runs** — the `ollama` sibling service defined by [`podman-compose.yml`](../podman-compose.yml), which is authoritative for the live image and service definition
- **Bind** — `127.0.0.1:11434` (loopback only; not reachable over the LAN)
- **GPU** — Radeon RX 7900 XTX (gfx1100) via ROCm, `HIP_VISIBLE_DEVICES=0`; gfx1100 is supported natively, no `HSA_OVERRIDE_GFX_VERSION` needed
- **Tuning** — `OLLAMA_KV_CACHE_TYPE=q4_0`, `OLLAMA_FLASH_ATTENTION=1`, `OLLAMA_CONTEXT_LENGTH=131072`, `OLLAMA_KEEP_ALIVE=30m` (set in the compose service)
- **Models** — stored in `/var/lib/ollama/.ollama/models`, bind-mounted into the container. Live list at `http://localhost:11434/api/tags`.
- **APIs** — Ollama `http://localhost:11434`; OpenAI-compatible `http://localhost:11434/v1`

## Runtime

[`podman-compose.yml`](../podman-compose.yml) defines the `ollama` sibling container and all of its runtime settings. It publishes only `127.0.0.1:11434:11434`, mounts `/var/lib/ollama/.ollama`, passes `/dev/kfd` and `/dev/dri` to the container, and sets the environment shown in its `environment:` block.

The compose service uses the image default user. Under rootless Podman that maps to host UID 1000, which owns the mounted model store. See the comments and values directly in the Compose file; this guide intentionally does not duplicate the image tag.

**Store-knob gotcha:** the image bakes in `ENV OLLAMA_MODELS=/root/.ollama/models`, which **wins over `OLLAMA_HOME`**. The compose service therefore sets `OLLAMA_MODELS=/var/lib/ollama/.ollama/models` explicitly. Verify against the startup env map in the container log, not the compose file — a first-cutover bug silently used an empty in-layer store (see Install history).

The legacy **system** unit `/etc/systemd/system/ollama.service` is **disabled** (2026-12-05); the unit file and host binary `/usr/local/bin/ollama` are kept for rollback. It is not part of the current deployment path described here.

## Muse Glimmer 1.5 (dj7900 variant)

The upstream `muse-glimmer-1.5:30b` (27.9B, Q4_K_S, 1M native context) is not used directly. It is wrapped in a host-tuned variant, `muse-glimmer-1.5:30b-dj7900`, created from it via `/api/create` with a `parameters` object (a `modelfile` string in that call is silently ignored — only the base sampling defaults survive):

```sh
curl -s -X POST http://localhost:11434/api/create -d '{
  "name": "muse-glimmer-1.5:30b-dj7900",
  "from": "muse-glimmer-1.5:30b",
  "parameters": {
    "num_ctx": 131072,
    "temperature": 1,
    "top_k": 64,
    "top_p": 0.95,
    "presence_penalty": 0,
    "repeat_penalty": 1,
    "draft_num_predict": 4
  },
  "stream": false
}'
```

Why a variant instead of client `body.options`: the OpenAI-compatible `/v1` endpoint honors only top-level OpenAI fields (`temperature`, `top_p`, `max_completion_tokens`, …). `num_ctx`, `top_k`, `repeat_penalty`, and `draft_num_predict` sent via `body.options` are ignored there (verified cold: `ps` stayed at the 131072 global default). The `OpenCode` ollama entry for this variant therefore carries no `body.options`; sampling and context are baked into the model.

Tuning basis (measured 2026-12-27, 7900 XTX 24 GB):

- **Sampling** is Meta's published guidance (temperature 1.0, top_p 0.95, top_k 64) — do not copy Qwen's low-temperature / high `presence_penalty` profile.
- **`num_ctx` 131072** vs 131072 / 524288: all decode at ~60–65 tok/s; 1048576 collapses to ~6.6 tok/s (layer offload), so 262k is the largest sane context on this GPU. The KV cache inherits the compose `q4_0` + flash-attention settings.
- **`draft_num_predict` 4** (bundled DFlash drafter): ~90 tok/s vs ~42 tok/s with drafting disabled; 15 gave no further gain.
- `reasoningEffort` is a client-side setting (default `high` in the OpenCode entry; model default is `xhigh`).

Verify after recreation:

```sh
curl -s -X POST http://localhost:11434/api/show -d '{"name":"muse-glimmer-1.5:30b-dj7900"}' | jq .parameters
curl -s http://localhost:11434/api/ps | jq '.models[] | {name, context_length, size_vram}'
```

## Day-2 operations

```sh
# Status / logs
podman compose ps
podman logs -f ollama

# Restart (no root needed; `local-llm` is a user unit)
systemctl --user restart local-llm
# — or just the Ollama service:
podman compose restart ollama

# Edit tuning: change the `ollama` service in podman-compose.yml, then
# NOTE: --force-recreate wipes the container's ephemeral in-layer state
# (~17.7 GB existed during the P1 cutover); the store is unaffected.
podman compose up -d --force-recreate ollama

# Loaded models / version
curl -s http://localhost:11434/api/tags | jq
curl -s http://localhost:11434/api/version
```

## Install history (Arch / EndeavourOS)

- **Original (2025–2026):** AUR `ollama` + `ollama-rocm`, running as a user unit (`~/.config/systemd/user/ollama.service`, since removed).
- **2026-11-26:** consolidated to the official host binary and system unit, then moved that configuration toward the current Compose-managed deployment; `HSA_OVERRIDE_GFX_VERSION` was dropped because the selected ROCm build supports gfx1100 natively.
- **2026-12-05:** began the move into the `local-llm` Podman Compose stack. The 64 GB model store `/var/lib/ollama/.ollama` was chowned from `ollama` (957) to `jeppson` (1000) and bind-mounted. The system unit was disabled, but its unit file and host binary were retained for rollback. A first-cutover bug was caught and fixed: the image’s baked-in `ENV OLLAMA_MODELS` won over `OLLAMA_HOME`, so Compose now sets `OLLAMA_MODELS` explicitly.

References:

- [Arch wiki — Ollama](https://wiki.archlinux.org/title/Ollama)

### Troubleshooting

1. **API unreachable** — `podman compose ps`: is the `ollama` container up? Real restart: `podman compose restart ollama`. (`systemctl --user restart local-llm` re-runs `podman compose up -d` — idempotent: unchanged running containers are left alone.)
1. **API up but inference 100% CPU / slow** — GPU fallback or wrong GPU. Identity over indices; full triage in § Gotchas below. Quick check: `podman logs ollama 2>&1 | grep -iE 'discover|offload|vram' | tail -20` — expect `offloaded 42/42 layers to GPU` and `using device ROCm0 (AMD Radeon RX 7900 XTX) (0000:03:00.0)`; then `curl -s localhost:11434/api/ps | jq '.models[] | {name,size_vram}'` — `size_vram: 0` = CPU fallback (idle models unload after `OLLAMA_KEEP_ALIVE=30m`, so force a small generation first).
1. **GPU absent after a kernel upgrade** — DRI renumbering is expected (`card0` may vanish; 2026-12-07 incident). The whole-directory `/dev/dri` bind is numbering-agnostic by design — never pin `cardN`/`renderD128` in config. If the GPU does not come back after a reboot: host-side `ls -l /dev/dri /dev/kfd` (the container's GPU access rides on the world bits `666` of `/dev/kfd` + `renderD*`), then `journalctl -k -b0 | grep -iE 'amdgpu|simpledrm'`. Never retry `amdgpu runpm=0`/`dpm=0` — it froze the system at boot.

## Gotchas

- **Do not** bind to `0.0.0.0` or open firewalld ports for Ollama on this host. An earlier notes guide documented that layout (`/etc/systemd/system/...`, `0.0.0.0:11434`, firewalld `11434/tcp`) — it is **stale and reverted**. The service is loopback-only by design. LAN access for Open WebUI is handled by Open WebUI's host networking + nginx, not by Ollama's bind.
- **Do not attempt to disable amdgpu power management** (`runpm=0`/`dpm=0`) — it froze the system at boot on this board. See [`machine/dj7900/system-summary.md`](../machine/dj7900/system-summary.md).
- **Kernel upgrades can renumber DRI cards; never pin `cardN`/`renderD128` in config.** On 2026-12-07 the `6.18.25-1-lts` → `7.3.6-arch1-1` kernel upgrade brought the amdgpu cards up as `card1` (03:00.0, XTX) / `card2` (12:00.0, iGPU) with no `card0` node present (kernel log: `simpledrm` claims DRM minor 0). The failing morning config and the working config were byte-identical (git-verified): the failure was state-dependent, not config-dependent. The whole-directory `/dev/dri` bind in compose is numbering-agnostic by design — keep it; a specific-device bind experiment during the incident (`card1`+`renderD128`) did not restore the GPU and was reverted.
- **Triage for "inference suddenly 100% CPU": identity over indices.** `podman logs ollama 2>&1 | grep -iE 'discover|offload|vram' | tail -20` — look for `found N ROCm devices`, `offloaded X/X layers to GPU`, and the runner line `using device ROCm0 (AMD Radeon RX 7900 XTX) (0000:03:00.0)`; then `curl -s localhost:11434/api/ps | jq '.models[] | {name,size_vram}'` (`size_vram: 0` = CPU fallback); then host-side `ls -l /dev/dri /dev/kfd` + `journalctl -k -b0 | grep -iE 'amdgpu|simpledrm'`. The Raphael iGPU is HSA/KFD-visible, so "a GPU is in use" ≠ "the XTX is in use" — confirm identity (name/PCI address), never card numbers.
- **The container's GPU access rides on world-writable device nodes.** `/dev/kfd` + `/dev/dri/renderD*` are `666 root:render` on this host (verified 2026-12-04, re-verified 2026-12-07); `jeppson` is in neither `video` nor `render`, and `card1/card2` are `660 root:video` — irrelevant to Ollama, which needs `/dev/kfd` (+ render nodes), not the primary card nodes. If the world bits on kfd/renderD ever disappear, Ollama silently falls back to CPU.
- The `llama-server` process Ollama spawns (on an ephemeral port, e.g. `:39299` at the time of observation) is the bundled runner, not a standalone server. (A standalone `llama-server.service` unit was trialed 2026-11-17 and removed 2026-11-21 when the standalone llama.cpp track was abandoned; Ollama is the sole GGUF runner on this host.)
- **Store ownership is `jeppson` (uid 1000) by design — do not chown it back to `ollama` (957).** Rootless podman on this host cannot write files owned by host uids outside the mapped range (`/etc/subuid`: `jeppson:100000:65536` ⇒ container uid N ↔ host uid 99999+N; even container root lacks the DAC override across that owner's user-namespace boundary — proven by direct test 2026-12-05). Reverting the ownership breaks the container's writes; only the § Runtime rollback procedure does it first, deliberately, to hand the store back to the host unit.
