# Handoff: get Qwen4-35B-A3B running on ultravision

**Goal (narrowed 2026-12-12):** Get Qwen4-35B-A3B **running** on ultravision (Mac Studio M5 Ultra, 96 GB unified) — serving, verified with a chat completion. This handoff is about *making the model work*.

**STATUS: goal achieved 2026-12-12; key persistence done.** Splash 1.8.0 serving `mlx-community/Qwen4-35B-A3B-4bit` on ultravision `:8000` (256K context, `SPLASH_API_KEY` auth). Verified from this container: chat completion + vision probe, decode 290.9–321.7 tok/s, prefill 749–1418 tok/s, TTFT 38–68 ms, DFlash2 speculation active. vllm-metal fallback stopped. **Key persistence: DONE 2026-12-12 — launchd LaunchAgent** (`com.incoai.splash`; key in `EnvironmentVariables`, `RunAtLoad` + `KeepAlive`) — applied + verified (401 gate from this box; authenticated `/v1/models` + chat completion on ultravision: TTFT 38 ms, decode 258 tok/s, DFlash2 active). Remaining: digestion (sec-review exit gate) — user's call.

**Session driver:** this OpenCode session runs via ollama on dj7900 (containerized on dj7900). The ultravision fallback is **not** the session's provider and is no longer needed as one — the user carries out the ultravision-side actions; this session prepares recipes and verifies over the LAN.

## Chosen path: Splash

**Splash** ([incoai/splash](https://github.com/incoai/splash), Apache-2.0) is the vehicle — user-confirmed 2026-12-12. It can serve Qwen4-35B-A3B **today** (since 1.7.6, 2026-12-04): 1M context, vision, tool calling, OpenAI + Anthropic APIs, automatic batching, DFlash2 speculative decoding. macOS 27.2.1 passes its 26.4+ bar. It is also the option already named in the [`llm-server/`](../machine/llm-server/README.md) plan's batching stack (§3), so the work is not throwaway.

- **Research: DONE 2026-12-12.** Deliverable: [`.scratch/research-splash-recipe.md`](research-splash-recipe.md) (253 lines, all seven brief questions answered with cited sources; the agent self-audited out several fabrications during its own pass). Key decisions it settled: **start MLX 4-bit** (`mlx-community/Qwen4-35B-A3B-4bit`, vision included; *not* Unsloth's MLX 4-bit — text-only), GGUF `UD-Q4_K_M` as quality fallback; `--max-memory 60G --kv-format int8 --expert-memory auto --ple-memory auto --state-format bf16 --max-concurrent-requests 1 --max-context 262144`; DFlash2 draft auto-selects (leave `--draft-model` unset); distilled into [`machine/ultravision/README.md`](../machine/ultravision/README.md).
- **~~Open question raised for the user (conflict protocol)~~ — RESOLVED 2026-12-12:** user chose to **set `SPLASH_API_KEY`** when binding `0.0.0.0`, superseding the Q5 no-key decision. Key generated at serve time (`openssl rand -hex 32`); it lived only in the ultravision shell session — **persistence mechanism decided 2026-12-12: launchd LaunchAgent** (user choice, over shell rc): `~/Library/LaunchAgents/com.incoai.splash.plist`, key in `EnvironmentVariables` (plist chmod 600, never git-tracked), `RunAtLoad` + `KeepAlive` — this also turns Splash into a self-starting service (stop/rollback = `launchctl bootout`, not Ctrl+C). **Applied + verified 2026-12-12.**
- **oMLX** ([jundot/omlx](https://github.com/jundot/omlx)) — the other batch-capable Qwen4-today option — is **deferred** (research runs in agents, not this session; kept as the documented alternative if Splash hits a wall). Its R1-b brief lives in the benchmark handoff's backlog.

## Definition of done — MET 2026-12-12

Splash 1.8.0 serving Qwen4-35B-A3B on ultravision `:8000` with `SPLASH_API_KEY` auth (supersedes the original "no API key" wording — see resolved conflict above), with a **chat completion verified from this box** (dj7900 → `192.168.7.11:8000`). Verified from this container: `/health` ok, unauth 401 negative test passed, `/v1/models` lists the model (262144 ctx, `vision: true`), chat completion `"Hi"` with `finish_reason: stop`, vision probe described a generated red-square image correctly. The retired vllm-metal fallback was stopped (`pkill -f vllm`; `:8000` confirmed free before the Splash bind).

## Why vllm-metal is not the path (yet) — the blocker, verified

Qwen4-35B-A3B = Qwen3.6-35B-A3B backbone (GDN + attention layers, 256-expert MoE) **plus** QSA sparse attention (10 layers), **PLE** (per-layer N-gram embedding, ~20.5B params, carries its own per-request state), hyperconnections, ~2B MTP. Totals: ~56B resident, ~3.8B active/token, 1M native context.

vllm-metal's hybrid runtime assumes **one state kind per model**; PLE is a second kind next to GDN. That's the whole blocker — tracked upstream as [vllm-project/vllm-metal#1485](https://github.com/vllm-project/vllm-metal/issues/1485) (6-PR roadmap):

- PR 1 [#1484](https://github.com/vllm-project/vllm-metal/pull/1484) mlx-vlm 0.8.3 bump — **merged 2026-12-05** (0.8.3 already contains `qwen4_moe`).
- PR 2: vLLM core bump to the release carrying [vllm#71659](https://github.com/vllm-project/vllm/pull/71659) ("[Model] Add Qwen4 MoE", merged 2026-12-04) — **v0.35.0 (released 2026-12-08) does NOT carry it**; first release with the Qwen4 config is TBD.
- PR 3 [#1532](https://github.com/vllm-project/vllm-metal/pull/1532) (multi-state-kind hybrid) — open, updated 2026-12-11.
- PR 4 [#1533](https://github.com/vllm-project/vllm-metal/pull/1533) (Qwen4 text serving, 2048-token cap) — open **draft**, updated 2026-12-11.
- PR 5 (paged QSA indexer) + PR 6 (image input) — not filed. Out of scope per #1485: MTP, prefix caching, GGUF, PyTorch MPS.

**This is now an upgrade path to watch, not the plan's gate.** When PR 3+4 land and a vllm-metal release ships, Qwen4 text serving works with a 2048-token cap (QSA dense-below-cap; indexer lifts it later) — at which point it can be compared against Splash on the same workload (that comparison belongs to the benchmark handoff).

## Watch list (low effort, periodic)

- #1485 checklist, #1532, #1533 — when PR 3+4 merge and a vllm-metal release ships, Qwen4 text serving works (2048-token cap).
- First vLLM core release carrying vllm#71659.
- vllm-metal #1546 (nightly pin fix) **merged 2026-12-12** — once a release containing it ships, brew works and `~/.venv-vllm-metal` can go.
- oMLX 0.8.6 rc → stable (DFlash for Qwen4 lands in a stable line; settings churn between releases — re-check before any config migration).
- `vllm-mlx` (0.6.0) vs the tracked `vllm-project/vllm-metal`: verify whether same lineage before either is relied on.

## Next steps

1. ~~**Splash research agent**~~ — **done 2026-12-12**: deliverable [`.scratch/research-splash-recipe.md`](research-splash-recipe.md); distilled into [`machine/ultravision/README.md`](../machine/ultravision/README.md).
1. ~~**User applies on ultravision**~~ — **done 2026-12-12**: Splash 1.8.0 installed; disk survey 813 GiB free (→ `--max-cache-disk 256G` stands); vllm-metal stopped; served per the recipe block.
1. ~~**Verify from this box**~~ — **done 2026-12-12**: chat completion + vision verified (numbers in STATUS above).
1. **Checkpoint commit** (propose-and-review): handoff + machine note + any recipe changes. — proposed, awaiting user.
1. ~~**Persist `SPLASH_API_KEY` on ultravision**~~ — **done 2026-12-12:** launchd LaunchAgent applied + verified (401 negative test from this box; authenticated models + chat on ultravision). zsh paste trap recorded in `machine/ultravision/README.md`.
1. Keep the watch list check periodic (low effort). **Goal achieved — this handoff is digester-ready**; digestion (sec-review exit gate on removal) is the user's call. Performance/benchmark work continues separately in [`handoff-ultravision-benchmark.md`](handoff-ultravision-benchmark.md) — that handoff's prerequisite (Qwen4 serving) is now met.
1. **Follow-up split out 2026-12-12 (user):** OpenCode provider config for Qwen4 → [`handoff-opencode-ultravision-provider.md`](handoff-opencode-ultravision-provider.md) — dependent on this handoff being complete. Multi-model serving question deferred by user (premature) — recorded as out of scope there.

## Suggested skills

- `diagnose` — if the Splash serve fails in a non-obvious way.
- `handoff-lifecycle` — this handoff's digestion (sec-review exit gate on removal).
- `grill-me` — if the later benchmark/decision work needs stress-testing.

## Security Review (sec-review · 2026-12-12)

Result: PASS — no Critical-severity findings; all 4 areas complete. 5 High + 1 Low addressed per user decision (accepted/deferred with documented rationale, below).

## Decisions (2026-12-12)

- SE-1 (static long-lived key, no expiration): **accepted for now** — deliberate trade-off for a single-user LAN server. Nudge to reconsider recorded in `machine/ultravision/README.md` (see below).
- SE-2 (credential scope/lifetime not specified): **accepted for now** — same rationale as SE-1.
- NE-1 (trust boundary unstated): **accepted for now** — LAN trusted by design.
- NE-2 (credential-bearing endpoint to lower-trust position): **accepted for now** — same rationale as NE-1.
- NE-3 (`bench.py` can't authenticate): **deferred** — not fixing the code now. API-key requirement flagged in `handoff-ultravision-benchmark.md` for the future agent.
- NE-4 (launchd outlives the task): **accepted** — that's the point of `KeepAlive`.

Findings recorded below for the trail:

- SE: complete
  - concern: static, long-lived API key (`SPLASH_API_KEY`) for auth, stored in a launchd plist with no expiration, where the joint guidance recommends ephemeral, scoped credentials that expire when the job completes | where: machine/ultravision/README.md §"Live stack" + docs/splash-recipe.md §"Serve" | severity: High | CWE: CWE-522
  - concern: the credential is touched (generated, persisted, used) but its scope or lifetime is never specified — only how it's verified live via the 401 negative test | where: .scratch/handoff-qwen4-ultravision.md §"Chosen path" + machine/ultravision/README.md §"Serving Qwen4-35B-A3B via Splash" | severity: High | CWE: (operational)
- NE: complete
  - concern: the material states a listener is opened on the LAN without ever stating its trust boundary at the client end — it documents the 0.0.0.0:8000 bind and "unauthenticated on the LAN" exposure, but who may reach `:8000` and from which position is left unstated | where: docs/splash-recipe.md §"Q4 — Serve flags" (LAN bind / Auth rows) + §"Q6 — Traps & gotchas" item 1 | severity: High | CWE: CWE-306
  - concern: the material exposes a credential-bearing endpoint to a lower-trust position without naming the trusted peer set — `/v1/chat/completions` is reachable from the shared LAN with no statement of which clients are trusted to present the key | where: machine/ultravision/README.md §"Live stack" (Auth bullet) + docs/splash-recipe.md §"Q4" Auth row | severity: High | CWE: CWE-923
  - concern: the benchmark client is pointed at a LAN endpoint with no credential attached and no verification of the auth boundary — `bench.py` builds every request with only `headers={"Content-Type": "application/json"}` and a bare `--base-url`, never sending an `Authorization` header, so the credential-bearing endpoint is reached from a lower-trust position without a stated credential | where: machine/ultravision/bench.py `http_json()` (lines 74–84) + `run_stream()` (lines 114–118) + usage block (lines 12–16) | severity: High | CWE: CWE-923
  - concern: the persistent listener is left alive past the task's purpose with no explicit kill/trap/verify attached to the same task — the launchd LaunchAgent (`RunAtLoad` + `KeepAlive`) means the `:8000` listener outlives the verification task with no bound to it | where: .scratch/handoff-qwen4-ultravision.md §"Chosen path" (resolved-conflict bullet) + machine/ultravision/README.md §"Live stack" (Auth bullet) | severity: Low | CWE: (operational)
- CP: complete — no findings
- SO: complete — no findings
