# Splash server workflow — running and promoting on ultravision

> Practical guide for running Splash servers on ultravision (M5 Ultra, 96 GB), from command-line eval to launchd service promotion. Consolidates info from [`splash-recipe.md`](splash-recipe.md) and [`splash-research-brief.md`](splash-research-brief.md).

## Current setup (as of 2026-12-27)

**Two serving methods on ultravision:**

- **Splash (:8000):** Qwen4-35B-A3B (MoE, 3B active), 40G memory cap, 131072 context
- **Ollama (:11434):** experimental GGUF models, 20G budget, on-demand loading

**Why this architecture?** Splash is single-model per instance (no multi-model routing, no hot-swap). To experiment with different model architectures, you can either run multiple Splash instances (more memory overhead) or use Ollama as a multi-model server (convenient, on-demand loading, but loses Splash's optimizations).

## Running a new server (eval mode)

### 1. Install Splash (one-time)

```bash
brew install incoai/tap/splash
splash --version   # expect 1.8.x
```

### 2. Stop the incumbent server

Before starting a new server on the same port, stop the existing one:

```bash
# If running as the launchd service:
sudo launchctl bootout system/com.incoai.splash

# If running from command line:
pkill -f "splash serve"
```

### 3. Run the server (command line)

```bash
export SPLASH_API_KEY='<long-random-string>'

splash serve --model <model-name> \
  --host 0.0.0.0 --port <port> \
  --api-key "$SPLASH_API_KEY" \
  --allowed-host ultravision \
  --max-memory <memory> \
  --kv-format int8 \
  --max-cache-disk 256G \
  --max-concurrent-requests 6 \
  --max-context 131072
```

**Example: running a second Splash instance on a different port**

```bash
export SPLASH_API_KEY='<long-random-string>'

splash serve --model mlx-community/Qwen3.8-27B-4bit \
  --host 0.0.0.0 --port 8002 \
  --api-key "$SPLASH_API_KEY" \
  --allowed-host ultravision \
  --max-memory 35G \
  --kv-format int8 \
  --max-cache-disk 256G \
  --max-concurrent-requests 6 \
  --max-context 131072
```

**Note:** The current architecture uses Ollama (:11434) for multi-model serving instead of running multiple Splash instances. See [`machine/ultravision/README.md`](../machine/ultravision/README.md) for the Ollama setup.

### 4. Verify the server is running

```bash
# Health check (replace <port> with your actual port)
curl -sS -H "Authorization: Bearer $SPLASH_API_KEY" \
  http://ultravision:<port>/health

# List models
curl -sS -H "Authorization: Bearer $SPLASH_API_KEY" \
  http://ultravision:<port>/v1/models

# Test chat completion
curl -sS http://ultravision:<port>/v1/chat/completions \
  -H "Authorization: Bearer $SPLASH_API_KEY" \
  -H "Content-Type: application/json" \
  -d '{"model":"mlx-community/Qwen3.8-27B-4bit","messages":[{"role":"user","content":"Say hi in one word."}],"stream":false}'
```

## Promoting to a launchd service

Once you've verified the server works from the command line, you can promote it to a launchd service that starts on boot.

### 1. Create the plist file

System daemons live in `/Library/LaunchDaemons/` (root-owned), not `~/Library/LaunchAgents/` — the per-user agent form is the pre-migration legacy, kept on disk as rollback:

```bash
sudo nano /Library/LaunchDaemons/com.incoai.splash.plist
```

**Plist template:**

```xml
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
    <key>Label</key>
    <string>com.incoai.splash</string>
    <key>UserName</key>
    <string>jeppson</string>
    
    <key>ProgramArguments</key>
    <array>
        <string>/opt/homebrew/bin/splash</string>
        <string>serve</string>
        <string>--model</string>
        <string>mlx-community/Qwen4-35B-A3B-4bit</string>
        <string>--host</string>
        <string>0.0.0.0</string>
        <string>--port</string>
        <string>8000</string>
        <string>--max-memory</string>
        <string>40G</string>
        <string>--kv-format</string>
        <string>int8</string>
        <string>--max-cache-disk</string>
        <string>256G</string>
        <string>--expert-memory</string>
        <string>auto</string>
        <string>--ple-memory</string>
        <string>auto</string>
        <string>--state-format</string>
        <string>bf16</string>
        <string>--max-concurrent-requests</string>
        <string>6</string>
        <string>--max-context</string>
        <string>131072</string>
        <string>--sampling-default</string>
        <string>presence_penalty=1.5</string>
        <string>--allowed-host</string>
        <string>ultravision</string>
    </array>
    
    <key>EnvironmentVariables</key>
    <dict>
        <key>HOME</key>
        <string>/Users/jeppson</string>
        <key>SPLASH_API_KEY</key>
        <string>your-api-key-here</string>
    </dict>
    
    <key>RunAtLoad</key>
    <true/>
    
    <key>KeepAlive</key>
    <true/>
    
    <key>StandardOutPath</key>
    <string>/tmp/splash.log</string>
    
    <key>StandardErrorPath</key>
    <string>/tmp/splash.err</string>
</dict>
</plist>
```

**Important:** Daemons must be root-owned and not group/other-writable, and the file holds the API key — keep it at 600 so the key stays private:

```bash
sudo chown root:wheel /Library/LaunchDaemons/com.incoai.splash.plist
sudo chmod 600 /Library/LaunchDaemons/com.incoai.splash.plist
```

### 2. Load the service

```bash
# Register with the system domain (root required)
sudo launchctl bootstrap system /Library/LaunchDaemons/com.incoai.splash.plist
```

### 3. Verify the service is running

```bash
# Ground truth, not the bootstrap exit message
sudo launchctl print system/com.incoai.splash | grep -E 'state|pid'
ps -axo user,pid,command | grep '[s]plash serve'
curl -s http://127.0.0.1:8000/health
```

The first command should report `state = running` with a PID; the process runs as `jeppson`.

### 4. Test the service

```bash
curl -sS -H "Authorization: Bearer $SPLASH_API_KEY" \
  http://ultravision:8000/v1/models
```

## Managing multiple servers

To run multiple servers on different ports, you need multiple plist files:

- `com.incoai.splash.plist` (port 8000)
- `com.incoai.splash.2.plist` (port 8001)
- etc.

Each plist should have:

- Different `--port` argument
- Different `--model` argument (if serving different models)
- Different `Label` (e.g., `com.incoai.splash.2`)

## Stopping a server

```bash
sudo launchctl bootout system/com.incoai.splash
```

## Troubleshooting

### Server won't start

Check the logs:

```bash
cat /tmp/splash.log
cat /tmp/splash.err
```

Common issues:

- Port already in use (another server is running on that port)
- Model not downloaded yet (first run downloads from Hugging Face)
- Memory cap too low (model + KV cache exceeds the limit)

### Server starts but requests fail

Check the API key:

```bash
echo $SPLASH_API_KEY
```

Make sure the key matches what's in the plist file.

### Server stops unexpectedly

Check if the process is still running:

```bash
ps aux | grep splash
```

If it's not running, check the logs for errors.

## References

- [`splash-recipe.md`](splash-recipe.md) — detailed research on Splash flags, memory plans, and verification steps
- [`splash-research-brief.md`](splash-research-brief.md) — research brief for the Qwen4 serving recipe
- [`machine/ultravision/README.md`](../machine/ultravision/README.md) — hardware specs and live stack
