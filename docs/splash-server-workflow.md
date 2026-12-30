# Splash server workflow — running and promoting on ultravision

> Practical guide for running Splash servers on ultravision (M5 Ultra, 96 GB) through launchd services. Consolidates info from [`splash-recipe.md`](splash-recipe.md) and [`splash-research-brief.md`](splash-research-brief.md).

## Live stack (last verified 2026-12-30)

**Three serving endpoints on ultravision:**

- **Splash (:8000):** Muse-Glimmer-1.5-30B MLX 4bit, 24G memory cap, six lanes
- **Splash (:8002):** NemoChonk-Nano-95B-A7B (orchestrator/long-context), 52G memory cap, two lanes
- **Ollama (:11434):** experimental MLX models for command-line quick tests; not boot-loaded

**Why this architecture?** Splash is single-model per instance (no multi-model routing, no hot-swap). Running multiple instances lets you dedicate separate memory budgets and concurrency limits to different workloads without contention.

## Service plists

The live system plists are:

- `/Library/LaunchDaemons/com.incoai.splash.muse.plist` — Muse-Glimmer on `:8000`
- `/Library/LaunchDaemons/com.incoai.splash.nemochonk.plist` — NemoChonk on `:8002`

Inspect them with:

```bash
plutil -p /Library/LaunchDaemons/com.incoai.splash.muse.plist
plutil -p /Library/LaunchDaemons/com.incoai.splash.nemochonk.plist
```

The plists hold API keys; keep them root-owned and mode `600`.

## Loading and verifying the services

```bash
sudo launchctl bootstrap system /Library/LaunchDaemons/com.incoai.splash.muse.plist
sudo launchctl bootstrap system /Library/LaunchDaemons/com.incoai.splash.nemochonk.plist
sudo launchctl print system/com.incoai.splash.muse | grep -E 'state|pid'
sudo launchctl print system/com.incoai.splash.nemochonk | grep -E 'state|pid'
curl -sS http://127.0.0.1:8000/health
curl -sS http://127.0.0.1:8002/health
curl -sS -H "Authorization: Bearer $SPLASH_API_KEY" http://127.0.0.1:8000/v1/models
curl -sS -H "Authorization: Bearer $SPLASH_API_KEY" http://127.0.0.1:8002/v1/models
```

If a service was already loaded, verify its state before retrying bootstrap. A re-submit against an already-loaded job can report `Bootstrap failed: 5: Input/output error` even when the service is fine.

## Restarting after plist edits

An edited plist needs `bootout` + `bootstrap`; `launchctl kickstart` re-runs the registered job without picking up the change:

```bash
sudo launchctl bootout system/com.incoai.splash.muse
sudo launchctl bootstrap system /Library/LaunchDaemons/com.incoai.splash.muse.plist
sudo launchctl bootout system/com.incoai.splash.nemochonk
sudo launchctl bootstrap system /Library/LaunchDaemons/com.incoai.splash.nemochonk.plist
```

## Stopping a server

```bash
sudo launchctl bootout system/com.incoai.splash.muse
sudo launchctl bootout system/com.incoai.splash.nemochonk
```

## Troubleshooting

### Server won't start

Check the logs:

```bash
cat /tmp/splash-8000.log
cat /tmp/splash-8000.err
cat /tmp/splash-8002.log
cat /tmp/splash-8002.err
```

Common issues:

- Port already in use (another server is running on that port)
- Model not downloaded yet (first run downloads from Hugging Face)
- Memory cap too low (model + KV cache exceeds the limit)

### Server starts but requests fail

Check that the shell variable is set without printing the key:

```bash
test -n "$SPLASH_API_KEY"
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
