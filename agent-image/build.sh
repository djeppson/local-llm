#!/usr/bin/env bash
# Build the agent container image (handoff: opencode-container, P0).
#
# Pinned base tag — never `latest` (stale V1). Human-executed per the Q4
# standing rule: the agent prepares, the user applies runtime changes.
set -euo pipefail
cd "$(dirname "$0")"

OPENCODE_VERSION="${OPENCODE_VERSION:-2.4.4}"
IMAGE="localhost/opencode-agent:${OPENCODE_VERSION}"

podman build \
  --build-arg "OPENCODE_VERSION=${OPENCODE_VERSION}" \
  --tag "${IMAGE}" \
  .

echo "built: ${IMAGE} — next: ./acceptance.sh"