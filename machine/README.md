# Machine inventory

Per-host hardware inventory and live-captured diagnostics. One directory per host; each host directory has a `README.md` for context and an index of its files.

## Hosts

- [`dj7900/`](./dj7900/) — primary LLM host (AMD Ryzen 9 7900, Radeon RX 7900 XTX 24GB, 32GB DDR5). Runs the local LLM stack (Ollama, Open WebUI, SearXNG).
- [`jepppair/`](./jepppair/) — MacBook Air (M1, 2020).
- [`jeppmini/`](./jeppmini/) — Apple Mac mini (M2 Pro, 16GB). Future-workload candidate; no stack currently.
- [`raspberry-pi/`](./raspberry-pi/) — Raspberry Pi kiosk (Wayland/Debian Trixie). Chromium dashboard + autostart setup.
- [`ultravision/`](./ultravision/) — Mac Studio (M5 Ultra, 96GB) LLM server. vllm-metal 0.34.0 via manual venv (Homebrew formula broken — trap + workaround recorded). Serving Qwen3.8-27B as immediate fallback; Qwen4-35B-A3B blocked upstream (handoff).
