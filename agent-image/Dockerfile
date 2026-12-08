# Agent container image — derived from the official OpenCode image.
#
# Why derive: the official image is minimal (opencode binary + rg, busybox sh
# only). The agent needs repo tooling (git), a real shell (bash), the quality
# gates (mdformat+gfm, yamllint), the AWS CLI (ai-agent credential channel),
# and a Rust/musl toolchain so `critter` and `ia` build in-image (the musl gate).
#
# Pinning policy: base tag explicit — never `latest` (it tracks a stale V1,
# 1.19.6). Bump = deliberate edit here + rebuild + acceptance.sh re-run.
ARG OPENCODE_VERSION=2.4.5
FROM ghcr.io/anomalyco/opencode:${OPENCODE_VERSION}

# Base entrypoint is `opencode`; the compose service passes `serve ...` as the
# command. Acceptance/one-off runs override with --entrypoint.
#
#   bash                 real shell (base has busybox sh only)
#   curl                 fetches the checksum-pinned rustup-init (Rust section)
#   git                  repo work (fetch/push deferred — no SSH in container)
#   python3 py3-virtualenv  venv-managed python tools (mdformat+gfm/yamllint +
#                            awscli fallback below); py3-pip dropped — the
#                            venv carries its own pip (see below)
#   py3-packaging          py3-virtualenv 21.3.3 imports `packaging` at load
#                            time but declares no dep on it (upstream Alpine
#                            packaging bug, same shape as the NixOS issue);
#                            without it `virtualenv /opt/venv` dies below
#   build-base musl-dev  C compiler for `ring` (ia) + musl linking
#   file                 musl-linkage check in acceptance.sh
RUN apk add --no-cache bash curl git python3 py3-virtualenv py3-packaging build-base musl-dev file

# Python hygiene: the base image's python3 enforces PEP 668 (externally-managed);
# the blessed isolation is a venv, not --break-system-packages. The venv travels
# with the image — portable (this Dockerfile reproduces it anywhere; host-level
# installs don't). /opt/venv/bin first on PATH: every python3/pip/tool the agent
# runs resolves through the venv (ad-hoc installs ephemeral across recreate).
# Alpine's python3 has no ensurepip and no package provides one, so `python3 -m
# venv` cannot work in-image; apk's py3-virtualenv builds the venv, seeding pip
# from bundled wheels — offline, no ensurepip needed.
RUN virtualenv /opt/venv
ENV PATH=/opt/venv/bin:${PATH}

# Host↔container path bridge: the host TUI is a
# thin client — the container server owns sessions and tool execution, so every
# path string resolves against THIS filesystem. The host shell names repos
# /home/jeppson/projects/<repo>; compose mounts them at /root/projects/<repo>
# (root's home). This symlink makes the host's path strings resolve as-is, so
# `cd ~/projects/foo && opencode` keeps working unchanged and opencode.json
# keeps portable `~` paths (expanded per side: /home/jeppson host, /root
# container). The image is the traveling artifact — the bridge moves with it.
RUN mkdir -p /home && ln -s /root /home/jeppson

# aws-cli: Alpine package (CLI v2); the pip fallback keeps the build green on
# older bases. Same CLI either way; the fallback resolves through the venv (no
# PEP 668 override needed).
RUN apk add --no-cache aws-cli || pip install --no-cache-dir awscli

# Repo quality gates (AGENTS.md): mdformat (+ gfm plugin), yamllint. None are
# packaged in Alpine; all install into the venv, version-pinned (2026-12-08
# verified set). mdformat-gfm provides the --compact-tables option the docs
# gate passes — without it the gate fails (unrecognized argument).
RUN pip install --no-cache-dir mdformat==1.0.0 mdformat-gfm==1.0.0 yamllint==1.38.0

# Rust — pinned 1.100.1; edition 2024 (critter) needs
# >= 1.85. On Alpine the rustup host triple is x86_64-unknown-linux-musl, so
# plain `cargo build` yields static musl binaries (what acceptance.sh checks).
# clippy/rustfmt added explicitly: the repo quality gates use them and the
# minimal profile omits them.
#
# Install: checksum-verified rustup-init — the same pattern rust-lang/docker-rust
# uses to build every official rust image (no `curl | sh`). Fetch the pinned
# installer from the immutable archive/<rustup-version>/ URL (`dist/` tracks
# latest and would silently drift), sha256-sum against the hash below
# (fail-closed), mark executable (curl -o writes 0644 — execve needs an x
# bit, even for root), then execute. Two independent version axes: rustup-init's
# version keys the archive path; RUST_VERSION pins the toolchain. Bump both
# deliberately; RUSTUP_INIT_SHA256 must match the upstream sidecar:
# https://static.rust-lang.org/rustup/archive/${RUSTUP_VERSION}/x86_64-unknown-linux-musl/rustup-init.sha256
ARG RUST_VERSION=1.100.1
ARG RUSTUP_VERSION=1.29.3
# rustup-init 1.29.3, x86_64-unknown-linux-musl (sidecar-verified 2026-12-08)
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