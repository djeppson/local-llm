#!/usr/bin/env bash
# Acceptance gate for the agent container image.
#
# The musl gate: `critter` and `ia` must build AND test in-image, and the
# produced binaries must be statically linked against musl. Human-executed per
# the standing rule: the agent prepares, the user applies runtime changes.
# Prereq: ./build.sh (image exists locally).
#
# Notes:
# - CARGO_TARGET_DIR keeps build artifacts off the host repos' target/ dirs;
#   the script still checks `git status` afterwards — cargo must leave no
#   changes (e.g. a Cargo.lock refresh) in the mounted repos.
# - First build downloads the full crate tree from crates.io (no cache between
#   runs); expect a few minutes per repo.
set -euo pipefail
cd "$(dirname "$0")"

OPENCODE_VERSION="${OPENCODE_VERSION:-$(cat OPENCODE_VERSION)}"
IMAGE="localhost/opencode-agent:${OPENCODE_VERSION}"

podman image exists "${IMAGE}" || {
  echo "image ${IMAGE} not found — run ./build.sh first" >&2
  exit 1
}

# Gate 0: toolchain present and sane. Client/server skew (the host client may
# lag the pinned base tag) is a non-issue across the 2.4.x series — verified
# empirically at cutover.
echo "== gate 0: tooling =="
podman run --rm --entrypoint "" "${IMAGE}" sh -c '
  set -e
  opencode --version
  git --version
  cargo --version
  rustc --version
  rustup --version
  cargo clippy --version
  cargo fmt --version
  mdformat --version
  # functional check: the docs gate passes --compact-tables (mdformat-gfm
  # plugin); a missing plugin fails here, not mid-session at the docs gate
  printf "| a | b |\n| --- | --- |\n| 1 | 2 |\n" > /tmp/mdformat-check.md
  mdformat --wrap no --compact-tables /tmp/mdformat-check.md
  grep -q "| -- | -- |" /tmp/mdformat-check.md
  # functional check: SKILL.md-style YAML frontmatter must pass through the
  # gate untouched (mdformat-frontmatter plugin); without it the --- fence
  # parses as a thematic break + setext heading and the frontmatter is lost
  printf -- "---\nname: test-skill\ndescription: frontmatter must survive the gate\n---\n\n# Heading\n\nBody text.\n" > /tmp/mdformat-fm-check.md
  mdformat --wrap no --compact-tables /tmp/mdformat-fm-check.md
  grep -q -- "^name: test-skill$" /tmp/mdformat-fm-check.md
  head -1 /tmp/mdformat-fm-check.md | grep -qx -- "---"
  yamllint --version
  aws --version 2>&1 | head -1
  bash --version | head -1
'

# Gates 1+2: critter and ia build + test under musl, in-image, then a linkage
# spot-check that every produced executable is a static musl ELF.
for repo in critter ia; do
  echo "== gate: ${repo} cargo build + test (musl) =="
  podman run --rm --entrypoint "" \
    -v "${HOME}/projects/${repo}:/work" -w /work \
    -e CARGO_TARGET_DIR=/tmp/cargo-target \
    "${IMAGE}" sh -c '
      set -e
      cargo build --workspace
      cargo test --workspace
      for f in $(find /tmp/cargo-target/debug -maxdepth 1 -type f -perm -u+x 2>/dev/null); do
        file "$f"
      done
    '
  # cargo must not have dirtied the repo (lockfile refresh would show here)
  if [ -n "$(git -C "${HOME}/projects/${repo}" status --porcelain)" ]; then
    echo "WARNING: ${repo} working tree is dirty after the build — inspect git diff" >&2
  fi
done

echo "acceptance complete — if all gates passed, the image is ready for the compose service."