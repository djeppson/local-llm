# Handoff: Image Generation Integration Plan

**Status:** new  
**Created:** 2026-12-01  
**Focus:** Research Open WebUI ↔ ComfyUI integration path for local image generation

## Context

User wants to add Stable Diffusion / image generation capability to the local LLM stack for creative/playful iteration (not engineering/production use). Must work on both current hardware (AMD 7900 XTX 24GB ROCm) and future hardware (Apple M5 Ultra 96GB Metal) — cross-platform portability is a hard constraint.

## Decisions Resolved (via grill-me)

| Decision | Choice | Rationale |
|----------|--------|-----------|
| **Interaction model** | Chat-driven (in Open WebUI) | "Less engineering, more play" — stay in existing chat flow |
| **Backend** | Dedicated inference container (API mode) | Clean separation, no UI baggage |
| **Engine** | ComfyUI | Best cross-platform support (ROCm + Metal), runs in API mode |
| **Model** | FLUX.1 (dev default, schnell available) | High quality, good prompt adherence; GPU headroom on both machines |
| **Model management** | Manual download + bind mount | Matches repo pattern (`core-config/`), inspectable, portable across machines |
| **Integration** | Open WebUI native → ComfyUI, with adapter if needed | Cleanest if workable; may need middleware |

Key insight: ComfyUI API is workflow-based (POST JSON workflow), while Open WebUI's image generation expects an OpenAI-style or similar endpoint. Integration research needed.

## Next Steps

1. **Research Open WebUI image generation integration**
   - How does Open WebUI's native image generation work? (Settings → Images)
   - What API format does it expect?
   - Does it support custom endpoints, or only specific providers?

2. **Research ComfyUI API**
   - How does ComfyUI expose its API?
   - What does a generation request look like (workflow JSON structure)?
   - Is there an existing OpenAI-compatible adapter for ComfyUI?

3. **Determine integration approach**
   - If direct: configure Open WebUI to point at ComfyUI
   - If adapter needed: evaluate existing bridges (e.g., `comfyui-api` wrappers) or design a lightweight middleware container
   - Document the workflow for FLUX dev/schnell selection (how to switch variants)

4. **Draft deployment plan**
   - New service in `podman-compose.yml` for ComfyUI container
   - `comfyui-models/` directory (gitignored) for FLUX weights
   - Platform-specific launch flags (ROCm on dj7900, Metal on future M5 Ultra)
   - Config changes in Open WebUI to wire it up

5. **Verify on dj7900 first**
   - Test FLUX model download and local inference
   - Confirm Open WebUI can trigger generation
   - Test chat-driven iteration flow

## Hardware Reference

- **Current (dj7900):** AMD Radeon RX 7900 XTX 24GB, ROCm
- **Future (llm-server):** Apple M5 Ultra 96GB, Metal — no machine directory yet

## Files to Touch (tentative)

- `podman-compose.yml` — add ComfyUI service
- `.gitignore` — add `comfyui-models/`
- New: `comfyui-models/.gitkeep` or similar
- Possibly: lightweight adapter container if needed

## Suggested Skills

- `grill-me` — continue design decisions when resuming
- `sec-review` — run at digestion if any config/credential artifacts persist

## Open Questions

- ComfyUI ROCm configuration details (how much fiddling on dj7900?)
- M5 Ultra not yet on machine inventory — user to create when ready
- FLUX.1 license: dev/schnell are non-commercial — acceptable for personal/play use, but confirm if constraints change

## Related Docs

- `README.md` — stack overview, service endpoints
- `machine/dj7900/README.md` — current hardware specs
- `docs/ollama.md` — reference for ROCm setup pattern (Ollama runs ROCm)
