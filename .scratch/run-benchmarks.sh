#!/usr/bin/env bash
# Run the two benchmark comparisons the user asked for, both treatments, 64k context.
# Each run persists to telemetry/<provider>-<model>-<treatment>.json
set -u
cd /home/jeppson/projects/local-llm

CTX=64000
OUT=512

run() {
  local provider="$1" model="$2" treat="$3"
  local extra=()
  if [ "$provider" = "ultravision" ]; then
    extra+=(--api-key-env SPLASH_API_KEY)
  fi
  echo "=========================================================================="
  echo ">>> $provider / $model  [$treat]"
  echo "=========================================================================="
  python3 bin/llm-bench.py --"$treat" --provider "$provider" --model "$model" \
    --context "$CTX" --output "$OUT" "${extra[@]}"
  echo
}

# ---- Comparison 1: Qwen3.8 27B — ollama-dj7900 vs ollama-ultravision ----
run ollama-dj7900     "qwen3.8:27b" no-cache
run ollama-dj7900     "qwen3.8:27b" cache
run ollama-ultravision "qwen3.8:27b" no-cache
run ollama-ultravision "qwen3.8:27b" cache

# ---- Comparison 2: Qwen4 35B-A3B — ultravision Splash vs Ollama ----
run ultravision          "mlx-community/Qwen4-35B-A3B-4bit" no-cache
run ultravision          "mlx-community/Qwen4-35B-A3B-4bit" cache
run ollama-ultravision   "qwen4:35b-a3b" no-cache
run ollama-ultravision   "qwen4:35b-a3b" cache

echo "ALL BENCHMARKS COMPLETE"