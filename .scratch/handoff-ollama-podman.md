# Handoff: Ollama → Podman Container

**Created:** 2026-12-04 · **State:** **P1 COMPLETE 2026-12-05 — battery fully green.** Cutover done: unit stopped (enabled until P2), store chowned to 1000, container serving 0.40.19 from the real store (8 models), GPU offload confirmed (gfx1100, 46.9 t/s), resilience restart verified. Next: **P2** — user runs `sudo systemctl disable ollama`; agent does doc fixes (`docs/ollama.md`, repo `AGENTS.md` redirect map, `README.md`).

## P1 — second root cause + fix (2026-12-05)

First successful-looking state was an **illusion**: the official image bakes in `ENV OLLAMA_MODELS=/root/.ollama/models`, which **wins over `OLLAMA_HOME`** (which never appeared in the server's env map). Symptoms: startup log `total blobs: 0`, fresh identity key at `/root/.ollama`, first ping 404, then a 17.7 GB **in-layer re-download** (~07:33) that the client served from — ephemeral, gone on container recreate. **Fix:** compose now sets `OLLAMA_MODELS=/var/lib/ollama/.ollama/models` (plus `OLLAMA_HOME`); after `--force-recreate`, startup log shows `total blobs: 46` and `/api/tags` lists all 8 store models. Lesson recorded: for this image line, `OLLAMA_MODELS` is the store knob; verify against the startup env map, not the compose file.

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

| #   | Decision                                                                                                                                                                                                                                                                                                                                                                   | Rationale                                                               |
| --- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ----------------------------------------------------------------------- |
| Q1  | **Bind-mount the existing store** — mount `/var/lib/ollama/.ollama` into the container. No re-download, the 64 GB store stays in place, single source of truth. Ownership/identity handled in Q2.                                                                                                                                                                          | User confirmed 2026-12-04 ("agree, bind-mount existing").               |
| Q2  | **SUPERSEDED 2026-12-05** — "Run the container as host uid 957" was invalid under rootless subuid mapping (container uid 957 = host uid 100956; store unowned ⇒ unwritable, proven by DAC test). See **Q2 revision** section: pick A (chown 1000 + image-default root) or B (chown 100957 + keep `user: "957:957"`).                                                       | Chose (a) 2026-12-04; design defect found in P1 2026-12-05.             |
| Q3  | **Pin `docker.io/ollama/ollama:0.40.19-rocm`** — one patch newer than the host binary (0.40.18). Cutover and the patch bump land together; the P1 verification battery covers the delta.                                                                                                                                                                                   | User chose 0.40.19 2026-12-04 (over the 0.40.18-parity recommendation). |
| Q4  | **Bridge network + `127.0.0.1:11434:11434` publish** (searxng pattern). Loopback-only posture preserved; open-webui (host-net) still reaches it via `localhost:11434`; future bridge containers (opencode service) get service-DNS `ollama:11434` — also resolves the opencode handoff's open network question in favor of bridge.                                         | User confirmed 2026-12-04.                                              |
| Q5  | **Standard ROCm container set:** `devices: [/dev/kfd, /dev/dri]`, `security_opt: seccomp=unconfined` (Ollama's documented requirement — amdgpu ioctls blocked by the default profile), `shm_size: 16g`. The **seccomp exception is a deliberate posture change** — recorded here for the sec-review gate; standard practice for ROCm containers.                           | User confirmed 2026-12-04.                                              |
| Q6  | **Cutover/rollback:** after P1 verification passes, `systemctl disable --now ollama` — unit file stays on disk, rollback = `sudo systemctl enable --now ollama` (store shared + ownership untouched). Keep `/usr/local/bin/ollama` as a thin API client. Repo `ollama.service` symlink stays valid; its AGENTS.md redirect-map entry gets a "retired/disabled" note in P2. | User confirmed 2026-12-04.                                              |
| Q7  | **All five live-unit env vars verbatim:** `HIP_VISIBLE_DEVICES=0`, `OLLAMA_KV_CACHE_TYPE=q4_0`, `OLLAMA_FLASH_ATTENTION=1`, `OLLAMA_CONTEXT_LENGTH=96000`, `OLLAMA_KEEP_ALIVE=30m`. User confirmed the doc's 64000 is stale — corrected in P2.                                                                                                                             | User confirmed 2026-12-04 ("yes all five and the readme is stale").     |
| Q8  | **Execute this handoff first**; resume `handoff-opencode-container.md` (pending at its Q5) afterwards. Ollama is the smaller, lower-risk change and stabilizes the inference endpoint the agent platform depends on.                                                                                                                                                       | User confirmed 2026-12-04.                                              |

## P1 failure — root cause (2026-12-05)

Container `Exited (1)` immediately on startup during the cutover attempt; logs were lost (user commented out the service → next `podman compose up -d` removed the now-unlisted container). Reproduced the DAC question directly with throwaway `podman run` against the same mount:

- `jeppson:100000:65536` (subuid table) ⇒ **container uid N ↔ host uid 99999+N**. Container uid 957 = host uid **100956**, not host 957.
- Store files (host uid 957) are **unmapped** in the rootless namespace ⇒ appear in-container as `65534:65534`.
- Proven: `--user 957:957` + store mount ⇒ `touch` on store dir → **Permission denied**. Running as **root** (uid 0) in the same setup ⇒ **also Permission denied** (rootless: capabilities are scoped to the file owner's init user namespace; no DAC_OVERRIDE across it).
- ⇒ Neither Q2-as-designed nor "just run as root" can write the store. The store must be owned by a uid **in the mapped range**, with the container process running as that same uid.

Also fixed while here: P1's unit is a **user** unit — `systemctl --user restart local-llm`, not `sudo systemctl`.

## Q2 revision (supersedes Q2, **resolved 2026-12-05: Option A**)

- ✅ **Option A (chosen):** `sudo chown -R 1000:1000 /var/lib/ollama/.ollama` (metadata-only) + **dropped `user: "957:957"`** (image default = root = host 1000 under rootless). Simple model: store belongs to the stack owner.
- Option B (not chosen): chown → 100957 + keep `user: "957:957"`.
- **Rollback change:** re-enabling the host unit first needs `sudo chown -R 957:957 /var/lib/ollama/.ollama` (seconds, metadata-only), then `sudo systemctl enable --now ollama` + `podman compose stop ollama` to free the port.

## Open questions

None — Q1, Q3–Q8 stand; Q2 superseded by the Option A revision above.

## Implementation phases (post-grill)

- **P0:** add an `ollama` service to `podman-compose.yml` (target, per Q1–Q7 — place alongside `searxng-core`/`open-webui`):

  ```yaml
    ollama:
      container_name: ollama
      # One patch ahead of the retiring host binary (0.40.18); P1 verification
      # battery covers the delta.
      image: docker.io/ollama/ollama:0.40.19-rocm
      restart: always
      # Runs as host `ollama` user (uid 957): the store stays owned by that user —
      # zero host mutation, trivial rollback (Q2).
      user: "957:957"
      # Loopback-only by design (docs/ollama.md gotcha: never expose to the LAN).
      ports:
        - "127.0.0.1:11434:11434"
      environment:
        - OLLAMA_HOME=/var/lib/ollama/.ollama
        - HIP_VISIBLE_DEVICES=0
        - OLLAMA_KV_CACHE_TYPE=q4_0
        - OLLAMA_FLASH_ATTENTION=1
        - OLLAMA_CONTEXT_LENGTH=96000
        - OLLAMA_KEEP_ALIVE=30m
      volumes:
        - /var/lib/ollama/.ollama:/var/lib/ollama/.ollama:z
      # GPU (ROCm, gfx1100): device nodes are world-writable on this host (verified
      # 2026-12-04). seccomp=unconfined is Ollama's documented ROCm requirement
      # (amdgpu ioctls blocked by the default profile) — deliberate posture change.
      devices:
        - /dev/kfd
        - /dev/dri
      security_opt:
        - seccomp=unconfined
      shm_size: 16g
  ```

  Gates before calling P0 done: `yamllint` (repo `.yamllint.yml`), `podman compose config` (validates the service definition without starting anything). The compose file is **live** — nothing changes until the user runs P1.

  ✅ **Done 2026-12-05:** service added (placed between `core` and `open-webui`), both gates pass. **Note:** the landed service differs from this target block — no `user:` line (Q2 revision → Option A) and an added `OLLAMA_MODELS` env (image knob wins over `OLLAMA_HOME`; see "P1 — second root cause"). `podman-compose.yml` on disk is the source of truth.

- **P1 (cutover, human-executed per the platform rule in `handoff-opencode-container.md` Q4):** stop system unit → `systemctl --user restart local-llm` (user unit — brings up the whole stack incl. ollama) → verification battery:

  - `podman compose ps` healthy; `curl localhost:11434/api/version` = **0.40.19** (bumped from the host binary's 0.40.18 per Q3)
  - `curl localhost:11434/api/tags` = full model list (64 GB store visible)
  - a generate round-trip with **GPU offload confirmed** (container logs show `inference compute … gfx1100`; `eval_count > 0`)
  - Open WebUI chat round-trip; stack resilience: restart the `local-llm` unit → ollama returns with models

- **P2:** disable the system unit (keep host binary), then doc updates: `docs/ollama.md` (what/how-it-runs, day-2 ops → podman commands, ctx 64000→96000 fix, install-history entry), repo `AGENTS.md` live-redirect map (the `ollama.service` entry → "retired/disabled unit; file kept for rollback"), `README.md` stack-overview line.

- **Rollback path:** per the Q2 revision — `sudo chown -R 957:957 /var/lib/ollama/.ollama` first, then `sudo systemctl enable --now ollama` + `podman compose stop ollama` to free the port.

## Suggested skills

- `handoff-lifecycle` — state/index bookkeeping (now `active`; implementation starts at P0).
- `sec-review` — digestion exit gate (this work produces live config: compose service + GPU device passthrough + a deliberate seccomp exception).
