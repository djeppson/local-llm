# Handoff: OpenCode in a Podman Container

**Created:** 2026-12-03 · **State:** **active — digestion paused at sec-review exit gate (1 open Critical).** Cutover COMPLETE and fully verified: single DB writer = container server; in-container smoke green; backup ✅, pairing redemption ✅, reboot durability ✅ (user rebooted 2026-12-06: all 4 compose containers up, host `opencode.service` inactive, no `service.json`, DB readable, 387 sessions); `external_directory` posture settled (\*=ask, user decision 2026-12-06). Durable record distilled into [`docs/opencode-container.md`](../docs/opencode-container.md). **Remaining:** complete the sec-review run (SE/NE areas outstanding; CP fired 1 Critical below) → resolve the Critical via the Rust-install research → terminal digestion.

## Remaining pieces

1. ~~**④ Backup confirmation**~~ — **done 2026-12-06** (host-side session; host sqlite 3.54.1 online backup → `~/backups/opencode-state-20261206/opencode.db`, 235M; `PRAGMA integrity_check` → ok).

1. ~~**Browser-pairing redemption test**~~ — **PASS 2026-12-06** (host-side session: `POST /api/pair` issued code, `GET /auth/connect/{code}` redeemed → 200 + token).

1. ~~**Reboot-durability check**~~ — **PASS 2026-12-06** (user rebooted: all 4 compose containers up, host `opencode.service` inactive, no `service.json`, DB readable, 387 sessions).

1. ~~**⑥ Settled `external_directory` posture**~~ — **settled 2026-12-06 by user decision: keep `*`=ask** (user-declinable TUI prompt; decline = hard abort).

1. **P4 (deferred, tracked):** Zed ACP integration or documented gap; SSH read-only deploy keys per repo; other credentials (`.hf-cli`, `.gnupg`, `.netrc`); egress proxy upgrade if the threat model hardens. Listed in the docs note's follow-ons.

1. **Complete the sec-review run** — the 2026-12-06 run was interrupted: CP fired 1 Critical (rustup `curl | sh`, recorded below), SO returned clean, but SE and NE never returned (subagent backend cancellations). Per the sec-review skill, an interrupted run is restarted completely from area 1 — the block below is a record, not a pass. Target = the handoff's remaining artifacts (what persists after handoff removal).

1. **Resolve the CP Critical (user decision pending):** safer Rust install alternative to `curl https://sh.rustup.rs | sh`. User direction: break the research into one subagent per option — (a) checksum-verified `rustup-init` (pinned SHA256, then execute verified binary), (b) multi-stage COPY of the toolchain from official `rust:1.100.1-alpine`, (c) vendored/hash-pinned installer in-repo, (d) Alpine packaged `rust` (+ `rust-clippy`, `rustfmt` apk packages), (e) any officially blessed pattern. Seeds already gathered 2026-12-06 (verify before relying): rustup book documents manual `rustup-init` download + `.sha256` files (`static.rust-lang.org/rustup/dist/{target}/rustup-init[.exe]`, appending `.sha256`; immutable per-version archive at `static.rust-lang.org/rustup/archive/{rustup-version}/{target}/rustup-init`; rustup issue #2819 notes `.sha256` files include a build-dir path, awkward for automated verification); Alpine edge ships `rust` 1.100.0-r0 (built 2026-11-13) with separate `rust-clippy`/`rustfmt` packages (v3.24 has 1.96.1, v3.23 1.91.1 — version tracks the base's Alpine branch, so pinning policy interacts with the base image); `rust:1.100.1-alpine` exists on Docker Hub (amd64 digest `sha256:1516edc7c08f794dd10cb88f2d23e07d1b95867cd381c1c2178030918166d391`, pushed 2026-11-30). Constraints any option must keep: musl-static gate (acceptance.sh), edition 2024 (≥1.85), clippy+rustfmt, RUST_VERSION pin, cache-hit reproducibility.

## Digestion record

- **2026-12-06:** durable record distilled → [`docs/opencode-container.md`](../docs/opencode-container.md); process-bound commentary de-referenced (handoff IDs/dates → self-contained prose) in `agent-image/{Dockerfile,build.sh,acceptance.sh}` and `podman-compose.yml` (opencode + ollama blocks); host-inventory note (nginx-local rootful) → `machine/dj7900/containers.md`; repo AGENTS.md live-map + docs/README.md component table updated. Full pre-digestion narrative remains in this file's git history.

## Security Review (sec-review · 2026-12-06)

Result: IN PROGRESS (2/4) — **run interrupted (session wrap-up); restart completely from area 1 per the sec-review skill; this block is a record, not a pass.**

- SE: pending
- NE: pending
- CP: complete
  - concern: "pipes from untrusted sources into a shell" — `RUN curl --proto '=https' --tlsv1.2 -sSf https://sh.rustup.rs | sh -s -- -y --default-toolchain ${RUST_VERSION} --profile minimal` pipes a remote-fetched script straight into a shell at build time | where: agent-image/Dockerfile, rustup install step (lines 63–65) | severity: Critical | CWE: CWE-78
- SO: complete — no findings
