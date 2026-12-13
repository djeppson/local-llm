# ultravision — Apple Silicon Mac (LLM server)

User's Mac server for LLM inference. Runs **two serving methods** with dedicated memory budgets:

- **Splash (:8000):** Qwen4-35B-A3B (MoE, 3B active), 50G memory cap, 96K context
- **Ollama (:11434):** experimental GGUF models, 20G memory budget, on-demand loading

## Hardware

- **Model:** Mac Studio — Mac17,15 (MHL74LL/A)
- **Chip:** Apple M5 Ultra — 30 CPU cores (10 Super + 20 Performance), 64-core GPU, ~140 TOPS, 1,200 GB/s bandwidth
- **Memory:** 96 GB unified
- **macOS:** 27.2.1 (build 26B131)
- **Access:** `ssh ultravision` alias (verified working 2026-12-12). The dj7900 container has no ssh client — ultravision-side changes are user-applied; this repo prepares recipes and verifies over the LAN.

## Live stack (as of 2026-12-12)

**Splash 1.8.0** (brew, `incoai/tap/splash`) serving Qwen4 on :8000:

### :8000 — Qwen4-35B-A3B (MoE, 3B active)

- **Model:** `mlx-community/Qwen4-35B-A3B-4bit`
- **Flags:** `--max-memory 50G --kv-format int8 --max-cache-disk 256G --expert-memory auto --ple-memory auto --state-format bf16 --max-concurrent-requests 4 --max-context 96000 --allowed-host ultravision`
- **Architecture:** MoE with 3B active params (~1.5–2 GB read/token), 96K context cap for 4-way batching

## Authentication

`SPLASH_API_KEY` set (user decision 2026-12-12, superseding the earlier no-key-on-LAN decision); unauthenticated requests get 401.

**Key persistence:** launchd LaunchAgent — `~/Library/LaunchAgents/com.incoai.splash.plist` (chmod 600; key in `EnvironmentVariables`, not on the command line, so it stays out of `ps`).

## Ollama (experimental, GGUF models)

Ollama runs alongside Splash with a dedicated 20G memory budget. It uses the llama.cpp backend for GGUF models (not MLX like Splash), making it suitable for experimental model testing without touching the core Splash instance.

### Installation

```bash
# Install Ollama via brew
brew install ollama

# Verify installation
ollama --version
```

### Configuration

**Memory budget:** 20G dedicated to Ollama (configured via launchd plist, see below).

**Model storage:** `~/.ollama/models` (default location, user-writable).

**Bind:** LAN bind `0.0.0.0:11434` (unauthenticated endpoint on LAN, user accepted 2026-12-12).

**Concurrency:** `OLLAMA_NUM_PARALLEL=4` (set via launchd plist, see below). This gives a 4-way batch, matching the Splash side (`--max-concurrent-requests 4`). Ollama scales the context/memory allocation by the number of parallel requests, so a 4-way batch with `num_ctx: 96000` means ~4× the KV allocation.

### Setting up the launchd service

Create the plist file:

```bash
mkdir -p ~/Library/LaunchAgents
nano ~/Library/LaunchAgents/com.ollama.server.plist
```

**Plist template:**

```xml
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
    <key>Label</key>
    <string>com.ollama.server</string>
    <key>ProgramArguments</key>
    <array>
        <string>/opt/homebrew/bin/ollama</string>
        <string>serve</string>
    </array>

    <key>EnvironmentVariables</key>
    <dict>
        <key>OLLAMA_HOST</key>
        <string>0.0.0.0:11434</string>
        <key>OLLAMA_NUM_PARALLEL</key>
        <string>4</string>
    </dict>
    <key>RunAtLoad</key>
    <true/>
    <key>KeepAlive</key>
    <true/>
    <key>StandardOutPath</key>
    <string>/tmp/ollama.log</string>
    <key>StandardErrorPath</key>
    <string>/tmp/ollama.log</string>
</dict>
</plist>
```

**Important:** The plist above does **not** set a memory limit. Ollama uses on-demand loading and shares the system memory budget. To enforce the 20G cap, you'd need to wrap the `ollama` command in a memory-limited context (e.g., via `ulimit` or a cgroup), but this is not natively supported by Ollama's architecture.

**Alternative:** Accept that Ollama uses on-demand memory allocation and rely on the 20G budget as a guideline rather than a hard cap. This is the current approach (no hard limit, just budget allocation).

### Loading the service

```bash
# Load the service
launchctl bootstrap gui/$(id -u) ~/Library/LaunchAgents/com.ollama.server.plist

# Start the service
launchctl start com.ollama.server

# Check status
launchctl list | grep ollama
```

### Verification

```bash
# Health check
curl -s http://localhost:11434/api/tags | jq

# Version
curl -s http://localhost:11434/api/version | jq

# Pull a test model
ollama pull qwen3.5:7b

# Test completion
curl -s http://localhost:11434/api/generate \
  -d '{"model":"qwen3.5:7b","prompt":"Say hi in one word.","stream":false}' | jq
```

### Day-2 operations

```bash
# Stop the service
launchctl stop com.ollama.server
launchctl bootout gui/$(id -u)/com.ollama.server

# Restart
launchctl kickstart -k gui/$(id -u)/com.ollama.server

# View logs
tail -f /tmp/ollama.log
```

## Memory budget (96 GB total)

**Current split (2026-12-12):**

- **`:8000` (Splash Qwen4):** `--max-memory 50G`
- **Ollama (experimental):** 20G dedicated budget
- **Total:** 70 GB allocated, leaving 26 GB for macOS + headroom

The memory caps are limits, not reservations — actual usage depends on KV cache growth, batch size, and activations.

**Note:** The `:8001` instance mentioned in earlier docs was ephemeral (testing only), not a permanent server. The current live stack is `:8000` (Qwen4, 50G cap) with Ollama running alongside as a third method for experimental models.

## Detailed documentation

- **Setup and workflow:** [`docs/splash-server-workflow.md`](../../docs/splash-server-workflow.md) — running and promoting servers
- **Ollama (dj7900):** [`docs/ollama.md`](../../docs/ollama.md) — Ollama setup on Arch Linux (different platform, ROCm backend, podman compose)
- **Benchmark results:** [`machine/ultravision/benchmarks.md`](benchmarks.md) — A/B test data and analysis
- **Server-method decision research:** [`machine/ultravision/server-method-decision.md`](server-method-decision.md) — research queue (oMLX brief, multi-stream performance, decision framing)
- **Splash research:** [`docs/splash-recipe.md`](../../docs/splash-recipe.md) and [`docs/splash-research-brief.md`](../../docs/splash-research-brief.md)
