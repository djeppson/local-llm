# Local LLM Stack

This repo is the working surface for the local IT landscape — the LLM stack is its largest tenant, but host hardware inventory, agent tooling, and ancillary services live here too. Naming is deferred until usage patterns settle; for now it stays `local-llm`.

## Project Overview

These services provide a complete self-hosted local AI productivity solution

- **Ollama** as a local inference provider for LLM hosting
- **Open WebUI** provides chat interface and collaboration
- **SearXNG** as privacy-respecting search backend
- **OpenCode** for AI coding assistance
- **Nginx** and **AWS Route 53** for access by other systems on the local network

## Directory map

- [`machine/`](./machine/) — per-host hardware inventory + live diagnostics ([`dj7900/`](./machine/dj7900/), [\`jeppmini/](./machine/jeppmini/))
- [`docs/`](./docs/) — stack setup guides + experiment notes ([`ollama.md`](./docs/ollama.md), [`openwebui.md`](./docs/openwebui.md), [`vllm.md`](./docs/vllm.md), [`prompts/`](./docs/prompts/))
- [`telemetry/`](./telemetry/) — point-in-time stack baselines
- [`core-config/`](./core-config/) — SearXNG config
- [`opencode/`](./opencode/) — OpenCode agent config
- [`.scratch/`](./.scratch/) — agent handoffs (disposable; see `INDEX.md`)

## Tech Stack

- **Arch Linux** host OS
- **Systemd** for service management
  - Uses standard systemd command format `systemctl [--user] <command> <service_name>`
  - For user service management the `--user` flag is required
  - Symbolic links to service configurations provided in this repo `*.service`
- **Podman** and **Podman Compose** (not Docker) for container management
  - Check status: `podman-compose ps`
  - View logs: `podman-compose logs`
  - Note: Service status may not always reflect the latest file configurations

## Service Management

Two systemd units own the stack — one hosts the applications, the other is a TLS front door. Open WebUI is hosted **once**: the `nginx-local` entry below is a reverse proxy for the `local-llm` instance, not a second deployment.

```text
     host-local client                      remote client (WireGuard)
            │                                      │
            │  http://localhost:8080               │  https://dj7900-local.darrenjeppson.com
            │                                      │  (:443, TLS)
            │                                      ▼
            │                         nginx-local (system unit)
            │                         TLS termination + reverse proxy
            │                         (no app logic of its own)
            │                                      │
            │                                      │  proxy_pass → 127.0.0.1:8080
            └────────────────────┬─────────────────┘
                                 ▼
                      open-webui (:8080)  ← the single instance
                      host network; user unit local-llm
                                 │
               ┌─────────────────┼─────────────────┐
               ▼                 ▼                 ▼
           Ollama             SearXNG          HF router
           (:11434)           (:8411)          (external)
```

- User Service: `local-llm` (podman compose stack) — hosts the applications
  - Open WebUI: http://localhost:8080 — **the single instance** (container `open-webui`, host network)
  - SearXNG: http://localhost:8411 — loopback only; consumed by Open WebUI for RAG web search
  - Ollama: http://localhost:11434 — loopback only, GPU acceleration via ROCm (legacy `ollama` system unit disabled 2026-12-05; see [`docs/ollama.md`](./docs/ollama.md))
  - OpenAI-compatible API: http://localhost:11434/v1
  - Available models can be fetched from these endpoints:
    - Ollama tags endpoint: http://localhost:11434/api/tags
    - OpenAI models endpoint: http://localhost:11434/v1/models
- System Service: `nginx-local` — TLS-terminating reverse proxy for Open WebUI only; no app logic of its own. Not internet-reachable (no port forwards); remote access via WireGuard — see [`nginx-local/README.md`](./nginx-local/README.md) § Trust boundary
  - Open WebUI: https://dj7900-local.darrenjeppson.com/ — proxies `:443` → `127.0.0.1:8080` (the instance above)

> ℹ️ The TLS cert for `dj7900-local.darrenjeppson.com` was expired from 2026-08-02 until renewed on 2026-11-30; the live cert (Let's Encrypt) is valid to **2026-12-16**. History: [`telemetry/baseline-2026-11-17.md`](./telemetry/baseline-2026-11-17.md); renewal process: [`nginx-local/README.md`](./nginx-local/README.md) § TLS Certificate Renewal.

## Testing/Verification

- Test configuration by checking that services/containers are up and healthy
- Fetch service endpoints to confirm availability and expected responses
- Note: Endpoints are static and should remain consistent unless configuration changes
- Test endpoints in any order - clearly identify which ones fail to quickly diagnose service issues

## Troubleshooting

This is a primary workstation: failures are noticed immediately by the user, who is the first-line monitor. When the LLM is unavailable, triage in this order; deep dives live in the per-service docs.

### LLM unavailable (Ollama `:11434`)

1. **API unreachable** — `podman compose ps`: is the `ollama` container up? Real restart: `podman compose restart ollama`. (`systemctl --user restart local-llm` re-runs `podman compose up -d` — idempotent: unchanged running containers are left alone.)
1. **API up but inference 100% CPU / slow** — GPU fallback or wrong GPU. Identity over indices; full triage in [`docs/ollama.md`](./docs/ollama.md) § Gotchas. Quick check: `podman logs ollama 2>&1 | grep -iE 'discover|offload|vram' | tail -20` — expect `offloaded 42/42 layers to GPU` and `using device ROCm0 (AMD Radeon RX 7900 XTX) (0000:03:00.0)`; then `curl -s localhost:11434/api/ps | jq '.models[] | {name,size_vram}'` — `size_vram: 0` = CPU fallback (idle models unload after `OLLAMA_KEEP_ALIVE=30m`, so force a small generation first).
1. **GPU absent after a kernel upgrade** — DRI renumbering is expected (`card0` may vanish; 2026-12-07 incident). The whole-directory `/dev/dri` bind is numbering-agnostic by design — never pin `cardN`/`renderD128` in config. If the GPU does not come back after a reboot: host-side `ls -l /dev/dri /dev/kfd` (the container's GPU access rides on the world bits `666` of `/dev/kfd` + `renderD*`), then `journalctl -k -b0 | grep -iE 'amdgpu|simpledrm'`. Never retry `amdgpu runpm=0`/`dpm=0` — it froze the system at boot.

### Other services

- **Open WebUI** (`:8080`) and **SearXNG** (`:8411`) — same `local-llm` stack: `podman compose ps` → `podman compose restart open-webui` / `podman compose restart core` (SearXNG's compose service name is `core`). SearXNG's live config is [`core-config/settings.yml`](./core-config/settings.yml), bind-mounted into the container.
- **nginx/TLS** (`:443` → Open WebUI) — system unit: `sudo systemctl restart nginx-local`; TLS renewal is manual — [`nginx-local/README.md`](./nginx-local/README.md).

## Resources

- [SearXNG Documentation](https://docs.searxng.org/)
- [Open WebUI Documentation](https://docs.openwebui.com/)
- [Podman Compose Documentation](https://podman-desktop.io/docs/podman-compose)
- [Ollama Documentation](https://ollama.com/)
- [Qwen Model Hub](https://huggingface.co/Qwen)
