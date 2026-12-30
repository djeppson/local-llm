#!/bin/bash
# Start Muse-Glimmer server on ultravision

: "${SPLASH_API_KEY:?Set SPLASH_API_KEY before starting Splash}"
MODEL="mlx-community/Muse-Glimmer-1.5-30B-MLX-4bit"

echo "Starting Muse-Glimmer on port 8000..."
echo "═══════════════════════════════════════════"
echo ""

/opt/homebrew/bin/splash serve \
    --model "$MODEL" \
    --host 0.0.0.0 \
    --port 8000 \
    --allowed-host ultravision \
    --max-memory 24G \
    --kv-format int8 \
    --state-format bf16 \
    --expert-memory auto \
    --ple-memory auto \
    --max-cache-disk 256G \
    --max-concurrent-requests 6 \
    --max-context 131072
