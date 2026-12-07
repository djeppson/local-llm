# Handoff: Ollama GPU Detection Failure

**Goal:** On 2026-12-07 the Ollama container's AMD GPU detection failed after a kernel upgrade (all inference ran 100% CPU). The failure resolved itself after the user reverted experimental compose changes and rebooted; the remaining work is to document the environmental nondeterminism (DRI renumbering) and add detection so a silent CPU fallback is never a mystery again.

**State:** RESOLVED-FOR-NOW. GPU verified healthy 2026-12-07 via API (`size_vram == size`, 22.5 GB fully on the 7900 XTX). **Next:** P0 host facts (command block handed to user) → P1 docs → P2 fallback detection.

---

## What happened (compressed)

Kernel upgraded `6.18.25-1-lts` → `7.3.6-arch1-1`; DRI numbering shifted — `card0` vanished; `card1` = RX 7900 XTX (`03:00.0`), `card2` = Raphael iGPU (`12:00.0`). Container failed with "cannot stat `/dev/dri/card0`"; `ollama ps` showed 100% CPU. Experimental fixes (specific-device bind `card1`+`renderD128`, `LD_LIBRARY_PATH` override) did not restore the GPU; the user reverted `podman-compose.yml` to its committed state, rebooted multiple times, and the GPU came back.

**Decisive fact:** the failing config and the working config are byte-identical — git-verified: the ollama service's GPU surface (`devices: [/dev/kfd, /dev/dri]` whole-dir bind, `HIP_VISIBLE_DEVICES=0`, `seccomp=unconfined`) is unchanged since the 2026-12-05 cutover. The failure was state-dependent, not config-dependent. Consequence: don't trust any single healthy state, and never pin anything to card numbers.

## Settled decisions

- **GPU switching mechanism (user):** physically replugging the DP cable between iGPU and 7900 XTX. Invisible to the OS — both cards always bind amdgpu and always get `/dev/dri` nodes; the cable only picks display output. Cannot cause renumbering. Cleared as a suspect.
- **Bind shape:** keep the whole-directory `/dev/dri` bind (numbering-agnostic at the bind layer). Never pin `cardN`/`renderD128` in config — that was the fragile pattern; do not reintroduce.
- **Real nondeterminism sources:** (a) kernel upgrades renumber DRI — proven; (b) amdgpu async probe order may vary across reboots — unproven; (c) device-node permissions across reboots — unverified (source of the "world-writable" claim in the compose comment unknown; devtmpfs resets modes at boot).

## Open risks

- `HIP_VISIBLE_DEVICES=0` selects by enumeration index, not identity. Risk only if the Raphael iGPU is HSA/KFD-enumerable — P0 answers this (KFD topology node count).
- Permissions persistence across reboot.
- Morning failure cause still unattributed (leading hypothesis: stale container/cgroup state across the kernel upgrade).

## Next steps

1. **P0 — host facts** (user runs; grouped command block handed to user 2026-12-07): DRI→PCI mapping; device modes + `id`; KFD topology node count; container device view; Ollama discovery log; current-boot kernel amdgpu lines.
2. **P1 — record:** `docs/ollama.md` gotcha (kernel upgrades renumber DRI; never pin cardN; triage one-liner). Gate: `mdformat --wrap no --compact-tables`.
3. **P2 — detection:** periodic check that a loaded model has `size_vram > 0` (fits `telemetry/` pattern). Design pending P0: if the iGPU is HSA-visible, detection must catch wrong-GPU, not just CPU fallback.
4. **P3 — only if P0 forces it:** deterministic GPU selection. Verify the assumption that ROCm offers only index-based visibility (`HIP_VISIBLE_DEVICES`), no PCI-address knob.

## Reference

- Hardware: dj7900 / `endeavor-7900` — Ryzen 9 7900, RX 7900 XTX (`0000:03:00.0`) + Raphael iGPU (`0000:12:00.0`), both amdgpu. Inventory: `machine/dj7900/system-summary.md`.
- Stack: `podman-compose.yml` project `local-llm`; image `docker.io/ollama/ollama:0.40.22-rc0-rocm`; rootless podman; container root → host uid 1000.
- ⚠️ Do not retry `amdgpu runpm=0/dpm=0` — froze the system at boot (see `machine/dj7900/system-summary.md`).

## Suggested skills

- **handoff** — update this doc at the end of any session touching this issue.
- **grill-me** — only if P2 detection design branches (where the check runs, what counts as an alert).
