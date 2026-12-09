#!/usr/bin/env bash
# Build the agent container image.
#
# Single source of truth for the base pin: agent-image/OPENCODE_VERSION (env
# override still works for testing). Pinned base tag — never `latest` (stale
# V1). Human-executed per the standing rule: the agent prepares, the user
# applies runtime changes.
set -euo pipefail
cd "$(dirname "$0")"

OPENCODE_VERSION="${OPENCODE_VERSION:-$(cat OPENCODE_VERSION)}"
[ -n "${OPENCODE_VERSION}" ] || {
  echo "OPENCODE_VERSION is empty — fill in agent-image/OPENCODE_VERSION" >&2
  exit 1
}
IMAGE="localhost/opencode-agent:${OPENCODE_VERSION}"

podman build \
  --build-arg "OPENCODE_VERSION=${OPENCODE_VERSION}" \
  --tag "${IMAGE}" \
  .

echo "built: ${IMAGE} — next: ./acceptance.sh"

# Sync the compose image tag to this build (the compose file keeps a literal
# tag so `podman ps` / git stay self-documenting).
sed -i -E "s|(image: localhost/opencode-agent:).*|\1${OPENCODE_VERSION}|" \
  ../podman-compose.yml
grep -qxF "    image: localhost/opencode-agent:${OPENCODE_VERSION}" \
  ../podman-compose.yml || {
  echo "compose tag sync failed — inspect podman-compose.yml" >&2
  exit 1
}
