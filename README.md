# Local LLM Stack

This repo is the working surface for the local IT landscape - host hardware inventory, agent tooling, and ancillary services live here too.

## Project Overview

These services provide a complete self-hosted local AI productivity solution

- **Ollama** as a local inference provider for LLM hosting (see: [`ollama.md`](./docs/ollama.md))
- **Open WebUI** provides chat interface and collaboration (see: [`openwebui.md`](./docs/openwebui.md))
- **SearXNG** as privacy-respecting search backend
- **OpenCode** for AI coding assistance
- **Nginx** and **AWS Route 53** for access by other systems on the local network

## Directory map

- [`machine/`](./machine/) — per-host hardware information
  - [`ultravision`](./machine/ultravision/): LLM inferencing server (Mac Studio, M5 Ultra 96GB)
  - [`dj7900`](./machine/dj7900/): linux workstation running LLM/AI stack (GPU: AMD 7900 XTX 24GB)
  - [`jeppair`](./machine/jeppair/): laptop/remote terminal (Macbook Air)
  - [`jeppmini`](./machine/jeppmini/): small utility server, lightly used (Mac Mini)
  - [`raspberry-pi`](./machine/raspberry-pi/): dashboard display server (Raspberry Pi)
- [`docs/`](./docs/) — stack setup guides + experiment notes
- [`telemetry/`](./telemetry/) — point-in-time stack baselines
- [`core-config/`](./core-config/) — SearXNG config
- [`opencode/`](./opencode/) — OpenCode agent config
- [`.scratch/`](./.scratch/) — agent handoffs (disposable; see `INDEX.md`)

## Service Management

Two systemd units own the stack — one hosts the applications, the other is a TLS front door.

- User Service: `local-llm` (podman compose stack) — hosts the applications
- System Service: [`nginx-local/README.md`](./nginx-local/README.md) — Not internet-reachable; remote access via WireGuard — see § Trust boundary
- TLS cert renewal: [`nginx-local/README.md`](./nginx-local/README.md) § TLS Certificate Renewal.

## Commit gates

Skill markdown is gated by mdformat: the pre-commit hook in `.githooks/` fails on any flag **or warning**, since mdformat can exit 0 while printing an invalid-YAML warning.

The hook script is tracked, but activation is per-clone local config — run once per clone:

```
git config core.hooksPath .githooks
```

## Resources

- [SearXNG Documentation](https://docs.searxng.org/)
- [Open WebUI Documentation](https://docs.openwebui.com/)
- [Podman Compose Documentation](https://podman-desktop.io/docs/podman-compose)
- [Ollama Documentation](https://ollama.com/)
- [Qwen Model Hub](https://huggingface.co/Qwen)
