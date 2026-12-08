# Handoff: Ollama GPU Detection Failure

**Goal:** On 2026-12-07 a kernel 7.x upgrade renumbered DRI (card0 vanished) and the Ollama container ran inference 100% CPU. RESOLVED-FOR-NOW — user reverted experimental compose changes + rebooted; GPU verified via API. Remaining work: document the environmental nondeterminism and add detection so a silent CPU fallback is never a mystery again.

**State:** P0 ✅ 2026-12-07 (host facts gathered; open risks answered/sharpened below). P1 ✅ — `docs/ollama.md` edited (gotchas + image-tag sync). P2 ✅ 2026-12-08 — README.md "Troubleshooting" ladder (LLM-first, stack-aware; diagnosis + standard fix; no automation per user decision). All four touched files pending user review/commit. **Next: user commits → digestion (sec-review exit gate at handoff removal).**

---

## What happened (compressed)

Kernel upgraded `6.18.25-1-lts` → `7.3.6-arch1-1`; DRI numbering shifted — `card0` vanished; `card1` = RX 7900 XTX (`03:00.0`), `card2` = Raphael iGPU (`12:00.0`). Container failed with "cannot stat `/dev/dri/card0`"; `ollama ps` showed 100% CPU. Experimental fixes (specific-device bind `card1`+`renderD128`, `LD_LIBRARY_PATH` override) did not restore the GPU; the user reverted `podman-compose.yml` to its committed state, rebooted multiple times, and the GPU came back.

**Decisive fact:** the failing config and the working config are byte-identical — git-verified: the ollama service's GPU surface (`devices: [/dev/kfd, /dev/dri]` whole-dir bind, `HIP_VISIBLE_DEVICES=0`, `seccomp=unconfined`) is unchanged since the 2026-12-05 cutover. The failure was state-dependent, not config-dependent. Consequence: don't trust any single healthy state, and never pin anything to card numbers.

## P0 findings (2026-12-07)

User ran the grouped host-facts block; KFD/PCI mapping independently confirmed from the agent container (`/sys` is visible there; the agent container is `network_mode: host` → Ollama API reachable from it, but no podman CLI and no `/dev` access).

- **DRI mapping this boot:** `card1` = 0000:03:00.0 (XTX), `card2` = 0000:12:00.0 (iGPU); **no `card0` node exists** (absent from both `/dev/dri` and `/sys/class/drm`). Kernel log: `simpledrm` claims DRM minor 0 — consistent with the cards sitting one slot above the pre-upgrade layout; the mechanism for card0's absence is unexplained, but the numbering fact is solid.
- **KFD topology = 3 nodes:** 0 = CPU (location_id 0), 1 = XTX (768), 2 = iGPU (4608). location_id = (bus<<8)|(dev<<3)|func → 768 = 0x0300 = `03:00.0`, 4608 = 0x1200 = `12:00.0`. **The iGPU is HSA-visible** → `HIP_VISIBLE_DEVICES=0` selects by enumeration index; index 0 could in principle be the iGPU. Ollama currently: found 1 ROCm device (XTX, 24560 MiB), 42/42 layers offloaded — healthy.
- **Permissions:** `card1/card2` = 660 root:video; `renderD128/129` + `/dev/kfd` = 666 root:render (world). `jeppson` is in neither `video` nor `render`. **The container's GPU access rides entirely on the world bits of kfd/renderD** — ROCm needs `/dev/kfd` (+ render nodes), not the primary card nodes; proof: the card nodes are unopenable from the container (660 root:video, no video membership) yet GPU inference works. The compose comment "world-writable (verified 2026-12-04)" re-confirmed this boot.
- **Git:** tree clean; committed compose pins `0.40.22-rc0-rocm` = live API version; `docs/ollama.md` was stale on the tag (0.40.19) → synced in P1.

## Settled decisions

- **GPU switching mechanism (user):** physically replugging the DP cable between iGPU and 7900 XTX. Invisible to the OS — both cards always bind amdgpu and always get `/dev/dri` nodes; the cable only picks display output. Cannot cause renumbering. Cleared as a suspect.
- **Bind shape:** keep the whole-directory `/dev/dri` bind (numbering-agnostic at the bind layer). Never pin `cardN`/`renderD128` in config — that was the fragile pattern; do not reintroduce.
- **Real nondeterminism sources:** (a) kernel upgrades renumber DRI — proven; (b) amdgpu async probe order may vary across reboots — unproven; (c) device-node permissions across reboots — this boot's modes recorded above; persistence still unverified.
- **Detection must be identity-based, not presence-based** (P0): the iGPU is an HSA agent, so "a GPU is in use" ≠ "the XTX is in use". A check that only tests `size_vram > 0` would pass if enumeration ever swapped and Ollama landed on the Raphael iGPU.
- **World bits on kfd/renderD are a load-bearing dependency** — documented in `docs/ollama.md` gotchas; drift there means silent CPU fallback.
- **P2 execution model (user decision 2026-12-08):** no timer/automation — the user monitors their primary workstation and notices failures immediately. P2 deliverable = documented basic troubleshooting steps (README.md) for when the LLM is unavailable, not an automated detector. P0 requirements (CPU fallback, wrong-GPU identity, permission drift) become runbook content, not detector logic.

## Open risks

- **Wrong-GPU selection:** confirmed possible (iGPU is HSA-visible). Whether enumeration order can swap across reboots remains unproven; detection covers it either way.
- **Permission persistence:** if kfd/renderD ever lose their world bits, the container silently falls back to CPU. P2 should cover.
- **Morning failure cause still unattributed** (leading hypothesis: stale container/cgroup state across the kernel upgrade). The simpledrm-minor-0 observation explains the renumbering, not the morning failure itself.
- **Unexplained detail:** kernel log says simpledrm got minor 0, yet no card0 node exists anywhere — mechanism unresolved; the operational fact (cards = 1/2) stands regardless.
- **Doc inconsistency (minor, unresolved):** `docs/ollama.md` says container uid N ↔ host uid 99999+N via subuids; the compose comment and this handoff say container root → host uid 1000. Doesn't affect any GPU conclusion (the world bits explain access either way).
- **Stale KB:** `machine/dj7900/system-summary.md` still lists kernel `6.18.25-1-lts` — flagged to user, not edited.

## Next steps

1. ~~P0 — host facts~~ ✅ done 2026-12-07.
2. ~~P1 — record~~ ✅ `docs/ollama.md` edited this session (pending user commit): DRI renumbering gotcha, triage one-liner, world-bits dependency, image-tag sync.
3. ~~P2 — troubleshooting runbook (README.md)~~ ✅ 2026-12-08: grilling resolved — execution model: human monitoring, no automation (user is first-line monitor on primary workstation); scope: LLM-first, stack-aware; depth: diagnosis + standard fix, terse. Section added to README.md between Testing/Verification and Resources; deep-dive pointer to `docs/ollama.md` § Gotchas. mdformat clean.
4. P3 — only if forced: deterministic GPU selection. P0 found no evidence of a PCI-address knob (HIP_VISIBLE_DEVICES is index-based); keep conditional.

## Reference

- Hardware: dj7900 / `endeavor-7900` — Ryzen 9 7900, RX 7900 XTX (`0000:03:00.0`) + Raphael iGPU (`0000:12:00.0`), both amdgpu. Inventory: `machine/dj7900/system-summary.md`.
- Stack: `podman-compose.yml` project `local-llm`; image `docker.io/ollama/ollama:0.40.22-rc0-rocm`; rootless podman.
- ⚠️ Do not retry `amdgpu runpm=0/dpm=0` — froze the system at boot (see `machine/dj7900/system-summary.md`).

## Suggested skills

- **handoff** — update this doc at the end of any session touching this issue.
- **grill-me** — P2 detection design branches (where the check runs, what counts as an alert).