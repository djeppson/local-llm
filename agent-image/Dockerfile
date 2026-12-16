# Agent container image — derived from the official OpenCode image.
# Long-form rationale: docs/opencode-container.md § "Image build facts".
# Pinning policy: explicit base tag, never `latest` (tracks a stale V1).
# The version lives in exactly one place: agent-image/OPENCODE_VERSION.
# Bump = edit that file + ./build.sh + ./acceptance.sh. No inline default
# below: a bare `podman build` (no --build-arg) fails, forcing the pinned path.
ARG OPENCODE_VERSION
FROM ghcr.io/anomalyco/opencode:${OPENCODE_VERSION}

# grep: the base's /bin/grep is the BusyBox applet, which rejects GNU long
# options (--exclude-dir, --include) — such searches die before reading anything.
# py3-packaging: py3-virtualenv 21.3.3 imports `packaging` at load time but
# declares no dep on it (upstream Alpine bug) — without it `virtualenv` dies.
RUN apk add --no-cache bash curl git grep python3 py3-virtualenv py3-packaging build-base musl-dev file

# Rust bumps are deliberate: RUSTUP_VERSION keys the archive URL, RUST_VERSION
# pins the toolchain; RUSTUP_INIT_SHA256 must match the upstream sidecar:
# https://static.rust-lang.org/rustup/archive/${RUSTUP_VERSION}/x86_64-unknown-linux-musl/rustup-init.sha256
# Fetch from archive/ only — `dist/` tracks latest and drifts silently. Alpine's
# rustup triple is musl: plain `cargo build` yields statics (acceptance gate).
ARG RUST_VERSION=1.100.1
ARG RUSTUP_VERSION=1.29.3
ARG RUSTUP_INIT_SHA256=1552169aba2836777136ccff7a381e95c17233b5d8250cd5e10ae3cb971bfcfc
ENV RUSTUP_HOME=/root/.rustup CARGO_HOME=/root/.cargo
RUN curl --proto '=https' --tlsv1.2 -sSf \
      -o /tmp/rustup-init \
      "https://static.rust-lang.org/rustup/archive/${RUSTUP_VERSION}/x86_64-unknown-linux-musl/rustup-init" \
    && echo "${RUSTUP_INIT_SHA256}  /tmp/rustup-init" | sha256sum -c - \
    && chmod +x /tmp/rustup-init \
    && /tmp/rustup-init -y --default-toolchain ${RUST_VERSION} --profile minimal --no-modify-path \
    && rm /tmp/rustup-init \
    && /root/.cargo/bin/rustup component add clippy rustfmt
ENV PATH=/root/.cargo/bin:${PATH}

# No ensurepip in Alpine's python3: `python3 -m venv` can't work in-image; the
# venv comes from apk's py3-virtualenv. First on PATH; ad-hoc installs die on
# recreate.
RUN virtualenv /opt/venv
ENV PATH=/opt/venv/bin:${PATH}

# Host path bridge: the host names repos /home/jeppson/projects/..., compose
# mounts them at /root/projects/... — this symlink makes those strings resolve.
RUN mkdir -p /home && ln -s /root /home/jeppson

RUN apk add --no-cache aws-cli || pip install --no-cache-dir awscli

# mdformat-gfm is required: it provides --compact-tables the docs gate passes.
RUN pip install --no-cache-dir mdformat==1.0.0 mdformat-gfm==1.0.0 mdformat-frontmatter==2.2.0 yamllint==1.38.0
