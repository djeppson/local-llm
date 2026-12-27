# ultravision — Apple Silicon Mac (LLM server)

User's Mac server for LLM inference. Runs **two serving methods** with dedicated memory budgets:

- **Splash (:8000):** Qwen4-35B-A3B (MoE, 3B active), 40G memory cap, 131072 context
- **Ollama (:11434):** experimental models, 20G memory budget, on-demand loading

## Hardware

- **Model:** Mac Studio — Mac17,15 (MHL74LL/A)
- **Chip:** Apple M5 Ultra — 30 CPU cores (10 Super + 20 Performance), 64-core GPU, ~140 TOPS, 1,200 GB/s bandwidth
- **Memory:** 96 GB unified
- **macOS:** 27.2.1 (build 26B131)
- **Access:** `ssh ultravision` alias (verified working 2026-12-12). The dj7900 container has no ssh client — ultravision-side changes are user-applied; this repo prepares recipes and verifies over the LAN.

## Live stack (as of 2026-12-27)

**Splash 1.8.0** (brew, `incoai/tap/splash`) serving Qwen4 on :8000:

**Ollama 0.40.26** (brew) as a system LaunchDaemon — `/Library/LaunchDaemons/com.ollama.server.plist`, running as `jeppson` in the `system` domain, verified 2026-12-27 (`state = running`, `curl localhost:11434/api/version` → `0.40.26`; an unpinned request loads at `context_length: 131072` per `/api/ps`).

### :8000 — Qwen4-35B-A3B (MoE, 3B active)

- **Model:** `mlx-community/Qwen4-35B-A3B-4bit`
- **Flags:** `--max-memory 40G --kv-format int8 --max-cache-disk 256G --expert-memory auto --ple-memory auto --state-format bf16 --max-concurrent-requests 6 --max-context 131072 --sampling-default presence_penalty=1.5 --allowed-host ultravision`
- **Architecture:** MoE with 3B active params (~1.5–2 GB read/token), 131072 context cap for 6-way concurrency

## Authentication

`SPLASH_API_KEY` set (user decision 2026-12-12, superseding the earlier no-key-on-LAN decision); unauthenticated requests get 401.

**Key persistence:** system LaunchDaemon — `/Library/LaunchDaemons/com.incoai.splash.plist` (`root:wheel`, chmod 600; key in `EnvironmentVariables`, not on the command line, so it stays out of `ps`). Converted from the per-user LaunchAgent (`~/Library/LaunchAgents/`, `gui/$(id -u)` domain) to the `system` domain so the server starts at boot without a login, running as `jeppson` via `UserName` (with explicit `HOME`). The old agent plist is kept as rollback until the daemon survives a reboot.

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

**Service:** system LaunchDaemon `/Library/LaunchDaemons/com.ollama.server.plist` (`system/com.ollama.server`). Starts at boot, independent of any GUI/login session. Migrated 2026-12-26 from a PoC per-user LaunchAgent (`~/Library/LaunchAgents/`, `gui/$(id -u)` domain) — the agent copy was removed after cutover. Runs as `jeppson` via `UserName` (with explicit `HOME=/Users/jeppson`) so the model store stays in the user's home instead of `/var/root/.ollama`.

**Tuning:** `OLLAMA_FLASH_ATTENTION=1`, `OLLAMA_KV_CACHE_TYPE=q4_0`, `OLLAMA_CONTEXT_LENGTH=131072`, `OLLAMA_KEEP_ALIVE=30m` (set in the daemon plist's `EnvironmentVariables`; parity with the dj7900 compose service).

**Memory budget:** 20G dedicated to Ollama (guideline only — see the no-hard-limit note below).

**Model storage:** `~/.ollama` / `~/.ollama/models` (default location, user-writable).

**Bind:** LAN bind `0.0.0.0:11434` (unauthenticated endpoint on LAN, user accepted 2026-12-12).

**Concurrency:** `OLLAMA_NUM_PARALLEL=1` (live value in the daemon plist). Ollama scales context/memory allocation by the number of parallel requests, so raising this multiplies KV allocation; the Splash side runs `--max-concurrent-requests 6`, but Ollama is kept single-request for now.

### Setting up the launchd service

Create the daemon plist:

```bash
sudo nano /Library/LaunchDaemons/com.ollama.server.plist
```

**Plist template:**

```xml
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
    <key>Label</key>
    <string>com.ollama.server</string>
    <key>UserName</key>
    <string>jeppson</string>
    <key>ProgramArguments</key>
    <array>
        <string>/opt/homebrew/bin/ollama</string>
        <string>serve</string>
    </array>

    <key>EnvironmentVariables</key>
    <dict>
        <key>HOME</key>
        <string>/Users/jeppson</string>
        <key>OLLAMA_HOST</key>
        <string>0.0.0.0:11434</string>
        <key>OLLAMA_NUM_PARALLEL</key>
        <string>1</string>
        <key>OLLAMA_FLASH_ATTENTION</key>
        <string>1</string>
        <key>OLLAMA_KV_CACHE_TYPE</key>
        <string>q4_0</string>
        <key>OLLAMA_CONTEXT_LENGTH</key>
        <string>131072</string>
        <key>OLLAMA_KEEP_ALIVE</key>
        <string>30m</string>
    </dict>
    <key>RunAtLoad</key>
    <true/>
    <key>KeepAlive</key>
    <true/>
    <key>StandardOutPath</key>
    <string>/Users/jeppson/Library/Logs/ollama.log</string>
    <key>StandardErrorPath</key>
    <string>/Users/jeppson/Library/Logs/ollama.log</string>
</dict>
</plist>
```

Daemons must be root-owned and not group/other-writable:

```bash
sudo chown root:wheel /Library/LaunchDaemons/com.ollama.server.plist
sudo chmod 644 /Library/LaunchDaemons/com.ollama.server.plist
```

**Important:** The plist does **not** set a memory limit. Ollama uses on-demand loading and shares the system memory budget. To enforce the 20G cap, you'd need to wrap the `ollama` command in a memory-limited context (e.g., via `ulimit`), but this is not natively supported by Ollama's architecture. The current approach accepts on-demand allocation and treats the 20G budget as a guideline rather than a hard cap.

### Loading the service

```bash
# Register with the system domain (root required)
sudo launchctl bootstrap system /Library/LaunchDaemons/com.ollama.server.plist

# Check status (ground truth, not the bootstrap exit message)
sudo launchctl print system/com.ollama.server | grep -E 'state|pid'
ps -axo user,pid,command | grep '[o]llama serve'
curl -s http://127.0.0.1:11434/api/version
```

**Gotcha — `Bootstrap failed: 5: Input/output error`:** a re-submit against an already-loaded job reports this even though the service is fine (seen on both the old GUI agent and the daemon, 2026-12-26), and a `bootout` leaves a tombstone launchd cleans up ~5s later. Verify with `sudo launchctl print system/com.ollama.server` and the `curl` check above before retrying; do not bootstrap twice. Metal works headless, so boot-time start needs no GUI session — but with FileVault on, the machine sits at the pre-boot unlock screen until someone enters the password, so no daemon can run until then.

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
# Restart (the normal way — do not re-bootstrap a loaded service)
sudo launchctl kickstart -k system/com.ollama.server

# Stop and unregister
sudo launchctl bootout system/com.ollama.server

# View logs
tail -f ~/Library/Logs/ollama.log

# Inspect launchd-side state / complaints
sudo launchctl print system/com.ollama.server
sudo log show --last 5m --predicate 'process == "launchd"' | grep -i ollama
```

## Memory budget (96 GB total)

**Current split (verified 2026-12-27):**

- **`:8000` (Splash Qwen4):** `--max-memory 40G`
- **Ollama (experimental):** 20G dedicated budget
- **Total:** 60 GB allocated, leaving 36 GB for macOS + headroom

The memory caps are limits, not reservations — actual usage depends on KV cache growth, batch size, and activations.

**Note:** The `:8001` instance mentioned in earlier docs was ephemeral (testing only), not a permanent server. The current live stack is `:8000` (Qwen4, 40G cap) with Ollama running alongside as a third method for experimental models.

## Detailed documentation

- **Setup and workflow:** [`docs/splash-server-workflow.md`](../../docs/splash-server-workflow.md) — running and promoting servers
- **Ollama (dj7900):** [`docs/ollama.md`](../../docs/ollama.md) — Ollama setup on Arch Linux (different platform, ROCm backend, podman compose)
- **Splash research:** [`docs/splash-recipe.md`](../../docs/splash-recipe.md) and [`docs/splash-research-brief.md`](../../docs/splash-research-brief.md)
