# Handoff: Windows Agent Lab (Local LLM + Talking Agents)

**Status:** new
**Created:** 2026-12-01
**Focus:** Local LLM + agent-room on husband's Windows PC (~16GB AMD). V1 = core setup + agents talking

## Context

- User has been watching YouTube clips of agents role-playing in little sims and wants a small **agent community lab**. V1 milestone: core setup (LLM serving on his GPU) + **agents talking to each other**; a full sim-world is explicitly later.
- Target: husband's Windows PC, ~16GB AMD GPU (**exact model unknown — P0 recon**).
- The Higgsfield/video thread that preceded this session was a research detour — **out of scope, ignore it** (user said so explicitly).
- The dj7900 ComfyUI image-gen work lives in `handoff-image-gen-plan.md` — **separate project, do not merge**.
- This repo is the **source of truth**: the project lives in a new `agent-lab/` directory. His PC = `git clone` (repo is **public** — no credentials needed) + venv.
- Repo is public ⇒ persona configs must stay **fictional** (no real personal info). Transcripts are generated output ⇒ gitignored by default.
- dj7900's role: source of truth + **probe host** (runs >14B models for quality comparison). No LAN inference fallback, no model mirror — decided, don't re-litigate.

## Decisions (grill-me, 2026-12-01)

| Decision | Choice | Rationale |
|---|---|---|
| **Scope** | Windows LLM + agent room only | Video/Higgsfield parked; sim-world is post-v1 |
| **Agent shape** | Agent-room script (Python, N personas, shared loop, Ollama HTTP API) | Simplest observable loop; OpenCode sessions / LangGraph-class frameworks overkill for v1 |
| **Runtime** | **Ollama (Windows)** | Persistent HTTP API; same CLI + model registry as dj7900; AMD via ROCm 7/HIP 7 driver or Vulkan (on by default). **LM Studio = fallback** if GPU offload fails verification |
| **Model** | `qwen3:14b` (Q4) default; 8B fast fallback; 30B-A3B as **probe on dj7900** | Fits 16GB with ~16k context headroom; persona quality > raw speed |
| **Turn structure** | Round-robin; config = `personas[]` + topic seed + `max_rounds`; stop at max rounds or a persona emits `[END SCENE]`; rolling context = last N turns | Every failure observable; no structured-output dependence on the local model |
| **dj7900 role** | Source of truth + probe host only | No new network surface, no VRAM contention with the LLM stack |
| **Deploy shape** | `git clone` + venv + `requirements.txt` | User chose the "proper" shape over zero-dep single-file |
| **Cast** | **User writes the personas**; we ship a persona template + one worked example | User's call |

## Research notes (web, Oct–Dec 2026)

- **Ollama Windows+AMD** (official docs + 2026 reports): ROCm 7 / HIP 7-capable Adrenalin driver first; **Vulkan is the documented fallback, on by default on Windows**. Known trap: bundled `vulkan-1.dll` loader bug on some RDNA2 cards → GPU silently falls back to CPU (rename the bundled loader to force the system one; workaround re-breaks on every Ollama update — see ollama/ollama issue #16677). Some third-party guides claim "DirectML" — **verify what the installed build actually reports**, don't trust guides.
- **LM Studio Windows+AMD**: Vulkan or DirectML; easiest start per most guides; its OpenAI-compatible server is tied to the app session (why it's fallback, not first).
- **Go/no-go gate for runtime choice**: run one model, `ollama ps` shows 100% GPU / full layer offload **and** Task Manager shows Compute/VRAM moving; otherwise swap to LM Studio *before* writing the agent room.

## Phases

- **P0 – Recon (his PC, user-driven):** exact GPU model + Adrenalin driver version + Win version + free disk. Also: can his PC reach `http://<dj7900>:8080` (Open WebUI) — needed later for the probe phase. Output: `machine/<his-pc>/README.md` skeleton per repo convention.
- **P1 – Core setup (his PC):** Ollama install (winget or installer). `ollama pull qwen3:14b`. **Gate: `ollama ps` 100% GPU + acceptable tok/s.** Failures: try `OLLAMA_VULKAN=1` / the bundled-loader workaround; still no GPU → LM Studio as runtime. Record tok/s + VRAM.
- **P2 – `agent-lab/` scaffold (this machine, managed lane):**
  - `agent-lab/room.py` — the room script (stdlib + `requests` via venv)
  - `agent-lab/config/scene-example.json` — template + one **fictional** worked example cast
  - `agent-lab/requirements.txt`, `agent-lab/README.md` (install/run for Windows), `agent-lab/.gitignore` (venv, `transcripts/`)
  - **Call shape per agent turn (chosen):** one Ollama `/api/chat` call; system = persona + room rules ("one short conversational turn, stay in character, may end the scene by starting your reply with `[END SCENE]`"); user = plain-text transcript of the last N turns + "You are `<name>`. Reply with `<name>`'s next line."; defaults `max_turn_tokens` ~250, `temperature` ~0.9, `context_turns` ~12 — tune in P3.
  - Output: `transcripts/<timestamp>.md` (readable) + `.jsonl` (raw calls + timings for benchmarking).
- **P3 – First scene (his PC):** user writes the cast into `config/`, runs a 3–5 round scene, debug live. **V1 success = readable transcript, no errors, acceptable tok/s.**
- **P4 – Probe (dj7900):** same scene on dj7900 (24GB, ROCm) with `qwen3:30b-a3b` (or comparable); side-by-side transcripts; decide if 14B is good enough. Record numbers in `telemetry/` (newest date first).
- **P5 – Docs + digestion:** `machine/<his-pc>/` inventory note, README endpoints note, digest this handoff.

## Open details (non-blocking)

- Persona template stays 2 fields: `name`, `system` (full persona prompt).
- Branch nudge per repo protocol: P2 is a new ~6-file directory — work it on a `agent-lab` branch.
- Benchmarks: P4 numbers land in `telemetry/` per repo convention (not a new `agent-lab/bench/` dir unless requested).
- Setup execution: user drives P0/P1 on his PC (it's his machine); P2 is agent work on this machine.

## Suggested skills

- **handoff-lifecycle** — at digestion (sec-review exit gate is the default; risk is low here — public repo, fictional configs, no credentials — but the gate applies).
- **diagnose** — if P1's GPU offload misbehaves (the Vulkan bundled-loader bug is the known reproducible trap; instrument with `ollama ps`, logs, Task Manager).
- **grill-me** — if P3's first scene surfaces a design fork (turn length, persona depth, room rules).

## Relevant files

- `.scratch/handoff-image-gen-plan.md` — separate dj7900 project (ComfyUI image gen) — do not merge
- `machine/dj7900/README.md` — probe host inventory (RX 7900 XTX 24GB, ROCm gfx1100)
- `README.md` — repo conventions + Testing/Verification
- `telemetry/` — where P4 benchmark numbers land
