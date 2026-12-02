# Handoff — usage-stats skill rescope (excise Part B + bounded research)

**Status:** new (grill resolved 2026-12-01; Phase 1 in progress) **Date:** 2026-12-01 **Repo:** local-llm · skill at `opencode/skills/usage-stats/` (= live global config `~/.config/opencode/skills/usage-stats/`)

## What this is

The user stepped back from "build the skill": the core objective is **insight into LLM usage — monitoring behavior and true costs**. The local-model market-valuation engine (Part B) was judged a one-time question packaged as a standing feature, and the pending "formalization" work from the prior handoff (superseded — content preserved in `108b861`) invested in exactly the part now being removed. A grill-me session resolved 5 decisions (below); the work is now a **reduction**, not a build: trim the skill to thin `opencode stats` docs, then run one bounded research pass on existing tools before finalizing scope.

## Decisions (all user-confirmed 2026-12-01)

1. **Abandon Part B.** Delete `scripts/local_model_estimate.py`, `scripts/__pycache__/`, `model-map.json`, and the SKILL.md "Local model estimate (savings)" section — including its standing rule to emit the estimate in every cost analysis. The prior handoff's 6 formalization decisions (drop map, tag-aware matching, git-track script, cut HF tier, A/B reframe, formula-in-code) are **moot** — they were an expansion plan for the part now removed.
1. **Trim the calibration.** Delete the 5-step "Calibration workflow" and all "cost model / assumed factors / TCO calibration" framing (frontmatter description, intro, "Metrics to derive" comparison clauses). The skill becomes pure usage + cost monitoring on `opencode stats`. Rationale: the user no longer maintains an assumed-factor cost model.
1. **Bounded research before finalizing scope.** Fixed question: *does anything existing serve "monitor LLM behavior + true costs" better than `opencode stats`?* Fixed deliverable: a written verdict. No building.
1. **Research authority: informs, no pivot.** The verdict may rescope the skill's prose (description, caveats, gap notes). Adopting any external tool requires a **fresh, explicit user decision**. Proxy / traffic-rewiring approaches (LiteLLM, Helicone, Langfuse, OTel) are out of scope by default — they change how all cloud traffic flows and touch the credential/agent-channel rules in `opencode/AGENTS.md`.
1. **One-time question closed, no number.** No final lifetime-window estimate before deletion. "What have my local tokens been worth in cloud terms?" is closed as uninteresting.

## Phase 1 — excision (in progress; stop at commit boundary)

- [ ] `SKILL.md`: new frontmatter description (usage + cost ground truth; no financial-calculation/TCO promise); intro minus "ground truth that synthetic cost factors must be calibrated against"; "Metrics to derive" keeps the metrics, drops the "vs cost model" comparison clauses; `cost: 0` caveat kept minus the pointer into the deleted section; **delete** the "Local model estimate (savings)" section and the "Calibration workflow" section.
- [ ] Delete `scripts/local_model_estimate.py`, `scripts/__pycache__/`, `model-map.json` (the `scripts/` dir goes with them).
- [ ] No `.gitignore` change: the `!` exception for scripts was never added; `opencode/.gitignore` line 4 `*` already covers the path (verified `git check-ignore -v`).
- [ ] `mdformat --wrap no` over touched markdown.
- [ ] Yield diff + commit blocks (propose-and-review; user commits).
- **Live-surface caution:** `opencode/` hot-reloads into every session on file change. The trim is pure deletion, pre-approved by decisions 1–2; no new behavior is introduced.

## Phase 2 — bounded research (after Phase 1 lands)

- Question: does anything serve "monitor LLM behavior + true costs" better than `opencode stats`?
- Targets: OpenCode first-party (stats/dashboard/export features, roadmap, open issues) → standard third-party set (LiteLLM, Helicone, Langfuse, OTel gen_ai conventions), judged **only** on zero-friction / no-proxy / local-first fit.
- Known gap to test (noted in SKILL.md): "no monthly grouping or embedded time series — windows only". If "monitor behavior" means *trends*, that is where an alternative could win.
- Deliverable: a **Verdict** section in this handoff (or a pointer to a `docs/` note): what exists, why `opencode stats` does / doesn't remain the foundation, what was rejected and why. Per decision 4, prose impact only.
- After Phase 2 lands: digest this handoff (handoff-lifecycle; sec-review exit gate applies, waivable by the user).

## Ground truth (don't re-derive)

- Git: `108b861` "skill needing work" committed the pre-grill state (script-era SKILL.md + the superseded handoff). Working tree was clean as of 2026-12-01. `git ls-files` → `SKILL.md` only is tracked under the skill.
- `opencode/.gitignore`: deny-all `*` + allowlist (`!skills/` admits the skill dir; deeper subdirectory contents like `scripts/` remain caught by `*` — verified via `git check-ignore -v`: script ignored, SKILL.md not).
- Live path: `~/.config/opencode` is a symlink to this repo's `opencode/` — edits are global on this machine.
- The two `model-map.json` entries (`gemma4:26b → google/gemma-4-26b-a4b-it`, `qwen3.8:27b → qwen/qwen3.8-27b`) die with the map. If the market-equivalent question ever recurs, the honest cost of a one-time question is ~10 min of live-price lookup — not rebuilding the engine.

## Suggested skills for the next agent

- **handoff-lifecycle** — when digesting after Phase 2.
- **write-a-skill** — only if the verdict reshapes the skill's description (conventions check).
- **grill-me** — if decision 3/4 must be re-opened (e.g. the verdict finds a clearly-better zero-friction tool and the user is considering a pivot).
