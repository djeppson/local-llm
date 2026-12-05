# Handoff: Ollama → Podman Container

**Created:** 2026-12-04 · **State:** grilling started — **Q1 resolved** (store = bind-mount existing); **Q2–Q8 open** (recommendations on the table). Next session: resume grill at Q2, then implement P0–P2.

## Goal

Move the Ollama server from its systemd **system** unit (native binary) into the existing `local-llm` compose stack (rootless podman), keeping: loopback-only `127.0.0.1:11434` bind, GPU offload on the RX 7900 XTX (gfx1100 / ROCm), the full model store, and Open WebUI working unchanged. Part of the "a real platform, not a collection of tools" direction — see sibling [`handoff-opencode-container.md`](handoff-opencode-container.md) (whose containerized OpenCode must reach Ollama, and whose open network-mode question this work partly resolves).

## Environment map (all verified live 2026-12-04)

- **Server:** Ollama **0.40.18** — official binary at `/usr/local/bin/ollama` (ships ROCm 7.2), systemd **system** unit `ollama` (`/etc/systemd/system/ollama.service`; repo symlink `ollama.service` → that file, an audit artifact), runs as user `ollama` (uid/gid **957**), enabled + active.
- **Bind:** `127.0.0.1:11434` loopback-only by design — LAN exposure is a documented anti-pattern (see `docs/ollama.md` Gotchas).
- **Env (live unit = source of truth):** `HIP_VISIBLE_DEVICES=0`, `OLLAMA_KV_CACHE_TYPE=q4_0`, `OLLAMA_FLASH_ATTENTION=1`, `OLLAMA_CONTEXT_LENGTH=96000`, `OLLAMA_KEEP_ALIVE=30m`. ⚠️ `docs/ollama.md` says 64000 — **stale**, fix during doc updates.
- **GPU:** Radeon RX 7900 XTX, gfx1100 (native support, no `HSA_OVERRIDE_GFX_VERSION` — verified 100% GPU on 2026-11-26). **Two render nodes exist:** `/dev/dri/renderD128` + `renderD129` (both `root:render(989)`, **mode 666 world-writable**); `/dev/kfd` also `root:render(989)` mode 666; `/dev/dri/card0` = `root:video(985)` 660 (display card, not needed for compute). `HIP_VISIBLE_DEVICES=0` pins one of the two. World-writable nodes ⇒ **rootless container GPU access needs no group mapping**.
- **Model store:** `/var/lib/ollama/.ollama/models` = **64 GB** (2026-12-04; the doc's 91 GB from 2026-11-26 is stale), owned by `ollama:957`.
- **Compose stack:** `local-llm` project, **rootless podman 6.2.1** (built-in compose v2), host user `jeppson` uid **1000** — member of group `ollama`(957) but **not** `render`(989)/`video`(985) (irrelevant: nodes are world-writable). Services: `searxng-core` (bridge, `127.0.0.1:8411:8411`, named volume, `:z` SELinux labels) + `open-webui` (**host networking**, points at `OLLAMA_BASE_URL=http://localhost:11434` — keeps working under either network option).
- **Lifecycle:** user unit `local-llm.service` runs `podman compose up -d` from this repo — cutover merges Ollama into this single platform unit.
- **Image:** `docker.io/ollama/ollama` — **`0.40.18-rocm` exists** (exact parity with the host binary), `0.40.19-rocm` latest. Repo convention is explicit pinning (see the searxng pin comment in `podman-compose.yml`).
- **Host binary** `/usr/local/bin/ollama` stays installed post-cutover; usable as a thin API client (`ollama list/pull` against the container) if we keep it.
- **SELinux** is in play (compose volumes use `:z`).

## Decisions

| #   | Decision                                                                                                                                                                                          | Rationale                                                 |
| --- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | --------------------------------------------------------- |
| Q1  | **Bind-mount the existing store** — mount `/var/lib/ollama/.ollama` into the container. No re-download, the 64 GB store stays in place, single source of truth. Ownership/identity handled in Q2. | User confirmed 2026-12-04 ("agree, bind-mount existing"). |

## Open questions (grill paused at Q2)

- **Q2 — Container identity (next question):** (a) run the container as host **uid 957** (`user: "957:957"`; store ownership untouched; zero host churn; rollback = re-enable the system unit) vs (b) `chown -R` the store to 1000 + run as container root (idiomatic container practice; rollback needs a chown-back). **Recommendation: (a)** — symmetric with today ("ollama user is the identity"), and with (a) + same-path mount (`OLLAMA_HOME=/var/lib/ollama/.ollama`) everything is writable by the owner with no host mutation.
- **Q3 — Image pin:** `0.40.18-rocm` (exact parity, zero behavioral delta) vs `0.40.19-rocm` (one patch newer). **Recommendation: `0.40.18-rocm`**; bump later as a deliberate, verified change.
- **Q4 — Network mode:** (a) bridge + `127.0.0.1:11434:11434` (searxng pattern; loopback posture preserved; gives **service DNS** `ollama:11434` to future bridge containers — directly answers the opencode-container handoff's open network question) vs (b) `network_mode: host` (open-webui pattern; literally today's bind; simplest). **Recommendation: (a)** — keeps the stack composed; open-webui (host-net) still reaches it via `localhost:11434`.
- **Q5 — GPU passthrough posture:** compose `devices: [/dev/kfd, /dev/dri]`, `security_opt: seccomp=unconfined` (Ollama's documented ROCm requirement — amdgpu ioctl syscalls), shm sizing (`shm_size: 16g` or `ipc: host`). **Recommendation: accept all** — standard for ROCm containers; record the seccomp exception as a deliberate posture note.
- **Q6 — Host cutover/rollback:** after verification: stop + **disable** the system unit `ollama` (unit file stays on disk for instant rollback: `sudo systemctl enable --now ollama`); keep `/usr/local/bin/ollama` as a thin client. Cutover window: the host unit must be stopped before the container binds 11434 (same socket). **Recommendation: as stated.**
- **Q7 — Env carryover:** all five live-unit env vars verbatim (including `OLLAMA_CONTEXT_LENGTH=96000`, **not** the stale 64000 from the doc). **Recommendation: as stated** — low-stakes confirm.
- **Q8 — Ordering vs `handoff-opencode-container.md`:** do this Ollama migration **first** (smaller, lower-risk; it also resolves that handoff's open "how does the opencode container reach Ollama" question). **Recommendation: Ollama first.**

## Implementation phases (post-grill)

- **P0:** add `ollama` service to `podman-compose.yml` — pinned image, 5 env vars, `devices`, `seccomp=unconfined`, shm, store volume with `:z`, `restart: always`, loopback port (per Q4), `user` (per Q2).
- **P1 (cutover, human-executed per the platform rule in `handoff-opencode-container.md` Q4):** stop system unit → `sudo systemctl restart local-llm` (brings up the whole stack incl. ollama) → verification battery:
  - `podman compose ps` healthy; `curl localhost:11434/api/version` = 0.40.18
  - `curl localhost:11434/api/tags` = full model list (64 GB store visible)
  - a generate round-trip with **GPU offload confirmed** (container logs show `inference compute … gfx1100`; `eval_count > 0`)
  - Open WebUI chat round-trip; stack resilience: restart the `local-llm` unit → ollama returns with models
- **P2:** disable the system unit (keep host binary), then doc updates: `docs/ollama.md` (what/how-it-runs, day-2 ops → podman commands, ctx 64000→96000 fix, install-history entry), repo `AGENTS.md` live-redirect map (the `ollama.service` entry → "retired/disabled unit; file kept for rollback"), `README.md` stack-overview line.
- **Rollback path:** re-enable the system unit (store shared and untouched if Q2=(a)).

## Suggested skills

- `grill-me` — resume at Q2 (one question: run as uid 957 vs chown+root).
- `handoff-lifecycle` — state/index bookkeeping.
- `sec-review` — digestion exit gate (this work produces live config: compose service + GPU device passthrough + a seccomp exception).
