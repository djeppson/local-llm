# Handoff: serve Qwen4-35B-A3B on ultravision

**Goal:** Run Qwen4-35B-A3B (Qwen's natively multimodal MoE, released 2026-12-03) on ultravision (Mac Studio M5 Ultra, 96 GB unified) as the research workload's primary model. **State (rechecked 2026-12-12):** install verified end-to-end (vllm-metal 0.34.0 manual venv, Qwen3-0.6B smoke test passed 2026-12-12); Qwen4 is **blocked upstream** — vllm-metal's paged hybrid runtime cannot fit its dual state kinds yet (watch list unchanged as of today). Fallback `mlx-community/Qwen3.8-27B-8bit` is **live** on ultravision (this OpenCode session consumes it, provider `ultravision`); telemetry baseline still pending. New avenue queued: **Splash** ([incoai/splash](https://github.com/incoai/splash)) can serve Qwen4 today — see server option 4 and the research queue below.

## Why it's blocked (root cause, verified)

Qwen4-35B-A3B = Qwen3.6-35B-A3B backbone (GDN + attention layers, 256-expert MoE) **plus** QSA sparse attention (10 layers), **PLE** (per-layer N-gram embedding, ~20.5B params, carries its own per-request state), hyperconnections, ~2B MTP. Totals: ~56B resident, ~3.8B active/token, 1M native context.

vllm-metal's hybrid runtime assumes **one state kind per model**; PLE is a second kind next to GDN. That's the whole blocker — tracked upstream as [vllm-project/vllm-metal#1485](https://github.com/vllm-project/vllm-metal/issues/1485) (6-PR roadmap):

- PR 1 [#1484](https://github.com/vllm-project/vllm-metal/pull/1484) mlx-vlm 0.8.3 bump — **merged 2026-12-05** (0.8.3 already contains `qwen4_moe`).
- PR 2: vLLM core bump to the release carrying [vllm#71659](https://github.com/vllm-project/vllm/pull/71659) ("[Model] Add Qwen4 MoE", merged 2026-12-04) — **correction to an earlier assumption: v0.35.0 (released 2026-12-08) does NOT carry it** — tree check of the `v0.35.0` tag shows no qwen4 model file, and issue #1485 says #71659 "isn't in a release yet." First release with Qwen4 config: TBD (watch next vllm release).
- PR 3 [#1532](https://github.com/vllm-project/vllm-metal/pull/1532) (multi-state-kind hybrid) — open, updated 2026-12-11.
- PR 4 [#1533](https://github.com/vllm-project/vllm-metal/pull/1533) (Qwen4 text serving, 2048-token cap) — open **draft**, updated 2026-12-11.
- PR 5 (paged QSA indexer) + PR 6 (image input) — not filed. Out of scope per #1485: MTP, prefix caching, GGUF, PyTorch MPS.

## Server-method options (open — user decides when options mature)

1. **vllm-metal** once #1532/#1533 land — target path per [`machine/llm-server/README.md`](../machine/llm-server/README.md) (multi-stream batching workload; llama.cpp avoided for multi-stream).
1. **mlx-lm native** — [ml-explore/mlx-lm#2140](https://github.com/ml-explore/mlx-lm/pull/2140) "Add Qwen4 MoE" open **draft** (rechecked 2026-12-12), #2141 adds image input; mlx-vlm 0.8.3 already has `qwen4_moe`. Could mature **before** the vllm-metal chain.
1. **llama.cpp** — GGUFs exist and are popular (unsloth 24M downloads; ggml-org official repo), arch support merged (69 qwen4-mention PRs incl. PLE conv optimization). Viable single-stream stopgap only; off-plan for multi-stream.
1. **Splash** ([incoai/splash](https://github.com/incoai/splash), Apache-2.0) — **the only option that can serve Qwen4-35B-A3B today** (since 1.7.6, 2026-12-04): vision, 1,048,576-token context, tool calling, OpenAI (Chat/Responses/Completions) + Anthropic Messages API, automatic concurrent-request batching (4 lanes default, up to 8), automatic prefix caching + SSD cache. DFlash2 speculative decoding with an auto-paired trained draft (`RadixArk/Qwen4-35B-A3B-Dflash2`, ~790 MB). Already named in the plan's batching stack (llm-server §3) — meets the multi-stream requirement, unlike the llama.cpp stopgap. Vendor numbers: 246 tok/s decode @4K, 149 tok/s avg on coding, 64 GB M5 Pro (UD-Q4_K_M, ~23.7 GB); 97.8–98.1% next-token agreement vs llama.cpp, PPL +0.38%. Requirements: M3+ (fine) and **macOS 26.4+ — ultravision's version unverified** (machine note says "macOS 15+ (implied)", not actually checked). A spare-port trial would not disturb the live fallback. Open items → research queue R1/R2.

## Research queue (for subagent execution, added 2026-12-12)

Avenues queued for the long-running multi-subagent research process. Each is self-contained — entry points listed; deliverable = the answer written back into this handoff (or docs).

- **R1 — Splash feasibility on ultravision.** Questions: (a) actual macOS version (`sw_vers` on ultravision; needs 26.4+); (b) LAN serving alongside the current vllm-metal `0.0.0.0:8000` setup — the docs' path is `--host 0.0.0.0 --api-key …` + `--allowed-host ultravision.local` (docs/server.md §Network and authentication) — how does that compose with how OpenCode currently reaches the fallback?; (c) 96 GB memory plan for `unsloth/Qwen4-35B-A3B-GGUF:UD-Q4_K_M` (~23.7 GB weights + PLE n-gram table 11.5 GB IQ4_NL streamed from SSD by default via `--ple-memory auto` + `--kv-format nvfp4`, 71% more KV capacity per 1.8.0); (d) trial recipe that leaves the fallback running (`--port 8080`) with verification: `/v1/models`, a chat completion, concurrent-request check. Entry points: incoai/splash README + docs/server.md; releases 1.7.6 (Qwen4 support, 1M context, vision) and 1.8.0 (agent decode +16.5%, NVFP4 KV, 2026-12-09).
- **R2 — measured multi-stream performance vs the plan's acceptance criteria.** Acceptance scenario (llm-server §3): 3-way @37k on Ultra — est. ~22–28 tok/s each / agg ~70–80. Splash vendor numbers are all M5 Pro 48/64 GB, short prompts; third-party (note.com 2026-12-10, M2 Max 64 GB, both engines on DFlash2): Splash 1.8.0-m1 172 tok/s max decode, 66.7–82.8 at 50K agent context vs oMLX 0.8.6rc1 87.9 / 53.4–55.3. **Prerequisite:** the telemetry baseline of the live vllm-metal Qwen3.8-27B fallback (pending, next step 1) so every candidate is measured against the same workload on the same machine.
- **R3 — decision framing: Splash now vs vllm-metal when it lands.** vllm-metal's Qwen4 lands first as text-only with a 2048-token cap (until the QSA indexer PR); Splash gives full 1M context + vision + speculative decoding today. Judge against the actual research workload (multi-stream agent decode @37k). If Splash meets it, the watch chain stops being the plan's gate and the decision becomes "adopt Splash now, keep vllm-metal as upgrade path" vs "wait". Hold until R1+R2 have data.

## Watch list

- #1485 checklist, #1532, #1533 — when PR 3+4 merge and a vllm-metal release ships, Qwen4 text serving works with a 2048-token cap (QSA is dense-below-cap; indexer lifts it later).
- First vLLM core release carrying vllm#71659.
- vllm-metal #1546 (nightly pin fix) **merged 2026-12-12** — once a release containing it ships, brew works and `~/.venv-vllm-metal` can go.

## Next steps

1. Fallback is **live** (2026-12-12; this session consumes it) — **pending: capture its telemetry baseline** in `telemetry/` vs llm-server §3 estimates. This is the R2 anchor.
1. Run research queue R1 → R2 (subagent-friendly, self-contained); R3 for decision framing once data lands.
1. Server-method decision is now four-way (vllm-metal / mlx-lm / llama.cpp / **Splash**); Splash is the only one that runs Qwen4 today — user decides with R1+R2 data in hand.
1. Keep the watch list check periodic (low effort).

## Suggested skills

- `diagnose` — if the fallback serve fails in a non-obvious way.
- `handoff-lifecycle` — this handoff's digestion (sec-review exit gate on removal).
- `grill-me` — if the four-way server-method decision needs stress-testing before committing.
