# Agent container image — derived from the official OpenCode image.
#
# Why derive (handoff Q5): the official image is minimal (opencode binary + rg,
# busybox sh only). The agent needs repo tooling (git), a real shell (bash), the
# quality gates (mdformat/yamllint), the AWS CLI (ai-agent credential channel),
# and a Rust/musl toolchain so `critter` and `ia` build in-image (the musl gate).
#
# Pinning policy: base tag explicit — never `latest` (it tracks a stale V1,
# 1.19.6). Bump = deliberate edit here + rebuild + acceptance.sh re-run.
ARG OPENCODE_VERSION=2.4.4
FROM ghcr.io/anomalyco/opencode:${OPENCODE_VERSION}

# Base entrypoint is `opencode`; the compose service passes `serve ...` as the
# command. Acceptance/one-off runs override with --entrypoint.
#
#   bash                 real shell (base has busybox sh only)
#   curl                 rustup bootstrap
#   git                  repo work (fetch/push deferred to SSH deploy keys, P4)
#   python3 py3-virtualenv  venv-managed python tools (mdformat/yamllint +
#                            awscli fallback below); py3-pip dropped — the
#                            venv carries its own pip (see below)
#   build-base musl-dev  C compiler for `ring` (ia) + musl linking
#   file                 musl-linkage check in acceptance.sh
RUN apk add --no-cache bash curl git python3 py3-virtualenv build-base musl-dev file

# Python hygiene — "do it the right way" (user decision 2026-12-05, Q9): the
# base image's python3 enforces PEP 668 (externally-managed); PEP 668's blessed
# isolation is a venv, not --break-system-packages. The venv travels with the
# image — portable (this Dockerfile reproduces it anywhere; host-level installs
# don't, and the stack may move systems). With /opt/venv/bin first on PATH,
# every python3/pip/tool the agent runs in-container resolves through the venv
# (ad-hoc installs ephemeral across recreate — consistent with Q7).
# Alpine's python3 has NO ensurepip (verified 2026-12-05: no package provides
# it), so `python3 -m venv` cannot work in-image. The venv is built by apk's
# py3-virtualenv (21.3.3, community v3.24), which seeds pip from bundled
# wheels — offline, no ensurepip needed. Remaining verification point: gate 0's
# `aws --version` catches an env-shebang aws-cli broken by the PATH shadow.
RUN virtualenv /opt/venv
ENV PATH=/opt/venv/bin:${PATH}

# Host↔container path bridge (user decision 2026-12-05, S1): the host TUI is a
# thin client — the container server owns sessions and tool execution, so every
# path string resolves against THIS filesystem. The host shell names repos
# /home/jeppson/projects/<repo>; compose mounts them at /root/projects/<repo>
# (root's home). This symlink makes the host's path strings resolve as-is, so
# `cd ~/projects/foo && opencode` keeps working unchanged and opencode.json
# keeps portable `~` paths (expanded per side: /home/jeppson host, /root
# container). The image is the traveling artifact — the bridge moves with it.
RUN mkdir -p /home && ln -s /root /home/jeppson

# aws-cli is packaged from Alpine v3.22 (verified 2026-12-05: v2, 2.34.63);
# the pip fallback keeps the build green on older bases. Same CLI either way.
# The fallback pip resolves through the venv (no PEP 668 override needed).
RUN apk add --no-cache aws-cli || pip install --no-cache-dir awscli

# Repo quality gates (AGENTS.md): mdformat, yamllint. Neither is packaged in
# Alpine; both install into the venv.
RUN pip install --no-cache-dir mdformat yamllint

# Rust — pinned 1.100.1 (stable 2026-11-25); edition 2024 (critter) needs
# >= 1.85. On Alpine the rustup host triple is x86_64-unknown-linux-musl, so
# plain `cargo build` yields static musl binaries (what acceptance.sh checks).
# clippy/rustfmt added explicitly: the repo quality gates use them and the
# minimal profile omits them.
ARG RUST_VERSION=1.100.1
ENV RUSTUP_HOME=/root/.rustup CARGO_HOME=/root/.cargo
RUN curl --proto '=https' --tlsv1.2 -sSf https://sh.rustup.rs \
      | sh -s -- -y --default-toolchain ${RUST_VERSION} --profile minimal \
    && /root/.cargo/bin/rustup component add clippy rustfmt
ENV PATH=/root/.cargo/bin:${PATH}