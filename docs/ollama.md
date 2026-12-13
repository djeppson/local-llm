# Ollama on dj7900

How Ollama is set up on the LLM host. Verified live 2026-12-05; DRI/GPU facts re-verified 2026-12-07.

## TL;DR

- **What** — Ollama serving local GGUF models (official image, ROCm build)
- **How it runs** — `ollama` service in the `local-llm` podman compose stack (`docker.io/ollama/ollama:0.40.22-rc0-rocm`), started by the user unit `local-llm`; the legacy system unit is **disabled**
- **Bind** — `127.0.0.1:11434` (loopback only; not reachable over the LAN)
- **GPU** — Radeon RX 7900 XTX (gfx1100) via ROCm, `HIP_VISIBLE_DEVICES=0`; gfx1100 is supported natively, no `HSA_OVERRIDE_GFX_VERSION` needed
- **Tuning** — `OLLAMA_KV_CACHE_TYPE=q4_0`, `OLLAMA_FLASH_ATTENTION=1`, `OLLAMA_CONTEXT_LENGTH=96000`, `OLLAMA_KEEP_ALIVE=30m` (set in the compose service)
- **Models** — stored in `/var/lib/ollama/.ollama/models` (~64 GB on 2026-12-05, owned by `jeppson`), bind-mounted into the container. Live list at `http://localhost:11434/api/tags`.
- **APIs** — Ollama `http://localhost:11434`; OpenAI-compatible `http://localhost:11434/v1`

## Runtime

The `ollama` service in [`podman-compose.yml`](../podman-compose.yml) (project `local-llm`, started by the user unit `local-llm`): pinned image `docker.io/ollama/ollama:0.40.22-rc0-rocm`, bridge network publishing `127.0.0.1:11434:11434`, GPU device nodes `/dev/kfd` + `/dev/dri`, `seccomp=unconfined` (documented ROCm requirement), `shm_size: 16g`.

**Store-knob gotcha:** the image bakes in `ENV OLLAMA_MODELS=/root/.ollama/models`, which **wins over `OLLAMA_HOME`**. The compose service therefore sets `OLLAMA_MODELS=/var/lib/ollama/.ollama/models` explicitly. Verify against the startup env map in the container log, not the compose file — a first-cutover bug silently used an empty in-layer store (see Install history).

The legacy **system** unit `/etc/systemd/system/ollama.service` is **disabled** (2026-12-05); the unit file and host binary `/usr/local/bin/ollama` are kept for rollback. Rollback: `sudo chown -R 957:957 /var/lib/ollama/.ollama && sudo systemctl enable --now ollama`, then `podman compose stop ollama` to free the port.

The repo ships an `ollama.service` symlink to that (now disabled) unit, for audit.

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
- **2026-11-26:** consolidated to the **official binary** at `/usr/local/bin/ollama` under a **system** unit; AUR packages removed; tuning folded into the main unit file (drop-in retired); `HSA_OVERRIDE_GFX_VERSION` dropped (binary 0.40.18 / bundled ROCm 7.2 supports gfx1100 natively — verified `100% GPU` without it); leftover `~/ollama` store (incl. the only qwen3.5 27b copy — re-pull from the registry if ever needed) deleted.
- **2026-12-05:** containerized into the `local-llm` podman compose stack as `docker.io/ollama/ollama:0.40.19-rocm`; the 64 GB store `/var/lib/ollama/.ollama` was chowned from `ollama`(957) to `jeppson`(1000) and bind-mounted; the **system** unit was **disabled** (unit file + host binary kept for rollback). Caught and fixed a first-cutover bug: the image's baked-in `ENV OLLAMA_MODELS` won over `OLLAMA_HOME` and an ephemeral in-layer store was silently used — compose now sets `OLLAMA_MODELS` explicitly. Verified: GPU offload `gfx1100` (RX 7900 XTX), ~47 t/s on `qwen3.8:27b`, all 8 store models listed.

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
