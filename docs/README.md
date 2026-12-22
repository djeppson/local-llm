# Stack docs

Setup guides and experiment notes for the local LLM stack on [`machine/dj7900/`](../machine/dj7900/). Each guide is a self-contained page; the host inventory and live diagnostics live under `machine/`, point-in-time measurements live under [`telemetry/`](../telemetry/).

## Stack components

| Component | Port | Guide |
| -- | -- | -- |
| Ollama (ROCm, GGUF) | `127.0.0.1:11434` | [`ollama.md`](./ollama.md) |
| Open WebUI | `:8080` (host net) | [`openwebui.md`](./openwebui.md) |
| SearXNG | `:8411` | `core-config/` (config) |
| Infinity daemon (HTTP+WS UI) | `127.0.0.1:8081` loopback | [`infinity-agent-user.md`](./infinity-agent-user.md) |
| nginx (TLS `:443` → Open WebUI; HTTP `:8082` → Infinity) | `:443`, `:8082` | [`nginx-local/README.md`](../nginx-local/README.md) |
| OpenCode agent | `127.0.0.1:4096` | [`opencode-container.md`](./opencode-container.md) |

## Experiment notes

- [`bedrock-glm-cache.md`](./bedrock-glm-cache.md) — why the AWS Bedrock bill for GLM 5 has no cache lines (no cache usage types for this model version; caching implicit/best-effort, visible only on the chat-completions surface, unbilled). Probe script: [`cache-probe.sh`](./cache-probe.sh).

## Prompts

[`prompts/`](./prompts/) — prompt-engineering notes (context skeletons, story/dev prompt patterns).
