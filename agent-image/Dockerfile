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
#   python3 py3-pip      mdformat/yamllint (+ awscli fallback below)
#   build-base musl-dev  C compiler for `ring` (ia) + musl linking
#   file                 musl-linkage check in acceptance.sh
RUN apk add --no-cache bash curl git python3 py3-pip build-base musl-dev file

# aws-cli is packaged from Alpine v3.22 (verified 2026-12-05: v2, 2.34.63);
# the pip fallback keeps the build green on older bases. Same CLI either way.
RUN apk add --no-cache aws-cli || pip install --no-cache-dir --break-system-packages awscli

# Repo quality gates (AGENTS.md): mdformat, yamllint. Neither is packaged in
# Alpine, and the base image's python3 enforces PEP 668 (externally-managed —
# caught by the first acceptance build, 2026-12-05). In a disposable image,
# --break-system-packages is the pragmatic override; pip itself is proven
# working (py3-pip), whereas the cleaner venv route would add an unverified
# ensurepip dependency on the base image.
RUN pip install --no-cache-dir --break-system-packages mdformat yamllint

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