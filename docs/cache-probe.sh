#!/usr/bin/env bash
# cache-probe.sh — ground-truth probe for Bedrock prompt-cache behavior (GLM route).
# Sends the same large static prompt N times via Converse and reports per-request
# input / cacheRead / cacheWrite tokens. Findings: bedrock-glm-cache.md (same dir).
#
# Usage:
#   PROFILE=ai-agent REGION=us-west-2 MODEL=zai.glm-5 N=8 ./cache-probe.sh
#
# Notes:
# - Agent channel is the `ai-agent` profile only (aws-posture baseline). Inference
#   calls are read-only against boundaries; no approval needed beyond that posture.
# - Cost is negligible (~N × ~9K input tokens ≈ $0.01–0.09 at $1/1M).
# - Model IDs: the bundled bedrock-runtime service model in aws-cli 2.40.2 has no
#   ListFoundationModels operation, so they can't be enumerated from this CLI;
#   the real self-service GLM ID is `zai.glm-5` (see ../security/README.md).
set -euo pipefail
PROFILE=${PROFILE:-ai-agent}
REGION=${REGION:-us-west-2}
MODEL=${MODEL:-zai.glm-5}
N=${N:-8}
OUT=${OUT:-/tmp/opencode/cache-probe}
mkdir -p "$OUT"

# Build the request body: one static prompt repeated ~1000x (~9K tokens —
# well above any implicit-cache minimum prefix). Same bytes every request.
MODEL="$MODEL" python3 - "$OUT/req.json" <<'EOF'
import json, os, sys
prompt = "The quick brown fox jumps over the lazy dog. " * 1000
body = {
    "modelId": os.environ["MODEL"],
    "messages": [{"role": "user", "content": [{"text": prompt}]}],
    "inferenceConfig": {"maxTokens": 16, "temperature": 0},
}
json.dump(body, open(sys.argv[1], "w"))
EOF

: > "$OUT/results.jsonl"
for i in $(seq 1 "$N"); do
  aws bedrock-runtime converse \
    --profile "$PROFILE" --region "$REGION" \
    --cli-input-json "file://$OUT/req.json" \
    --query 'usage' --output json >> "$OUT/results.jsonl"
  echo "request $i done"
  sleep 2
done

python3 - "$OUT/results.jsonl" <<'EOF'
import json, sys
# aws cli --output json pretty-prints each record across lines; parse as
# a sequence of concatenated JSON objects rather than strict JSONL.
dec = json.JSONDecoder()
text = open(sys.argv[1]).read()
rows, pos = [], 0
while pos < len(text):
    while pos < len(text) and text[pos] in " \r\n\t":
        pos += 1
    if pos >= len(text):
        break
    obj, pos = dec.raw_decode(text, pos)
    rows.append(obj)
for i, u in enumerate(rows, 1):
    inp = u.get("inputTokens", 0)
    rd = u.get("cacheReadInputTokens") or 0
    wr = u.get("cacheWriteInputTokens")
    tot = inp + rd + (wr or 0)
    wr_s = f"{wr:>7}" if wr is not None else "      -"
    print(f"req {i:>2}: input={inp:>7} cacheRead={rd:>7} cacheWrite={wr_s} "
          f"hit={rd / tot * 100 if tot else 0:5.1f}%")
hits = sum(1 for u in rows if (u.get("cacheReadInputTokens") or 0) > 0)
print(f"\n{hits}/{len(rows)} requests hit cache")
EOF
