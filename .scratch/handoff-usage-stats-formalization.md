# Handoff — usage-stats skill review & formalization

**Status:** new (design grilling complete; no edits applied yet) **Date:** 2026-11-30 **Repo:** local-llm · skill at `opencode/skills/usage-stats/` (= live global config `~/.config/opencode/skills/usage-stats/`)

## What this is

Review of the `usage-stats` skill (SKILL.md + `scripts/local_model_estimate.py` + `model-map.json`). The user's core objection: `model-map.json` is a bad smell — a persistent name library keyed on Ollama tags that will rot. A grill-me session resolved the design tree (6 decisions below), then the user added the governing principle for the formalization work:

> **LLM's contribution = semantic judgment (model-name identity, fuzziness of the search, base-model identification, interpreting drift). All calculation logic is formalizable and belongs in code.**

Currently, calculation logic still lives in SKILL.md prose and is executed by the agent ad hoc — that is the main remaining work.

## Decisions (all user-confirmed 2026-11-30)

1. **Delete `model-map.json`** + the `--remember` flag + the map resolution tier. (Its 2 entries: `gemma4:26b → google/gemma-4-26b-a4b-it`, `qwen3.8:27b → qwen/qwen3.8-27b` — preserve as SKILL.md prose example if wanted, otherwise verify they resolve via search and drop.)
1. **Keep fuzzy search, make it tag-aware.** Match the full local name with colon→dash normalized (e.g. `qwen3.8-27b`) against hub-id segments, so the size tag disambiguates. Ambiguity → refuse + print candidates for `--as`.
1. **Track the script in git.** `opencode/.gitignore` line 4 `*` currently ignores `scripts/local_model_estimate.py` and `model-map.json` (only `SKILL.md` is tracked — verified via `git ls-files` / `git check-ignore`). Add a `!` exception; a tracked SKILL.md must not point at untracked code.
1. **Cut the HF Router tier** (`fetch_providers_hf` + the LookupError→HF branch). Its docstring claims $/M pricing while `provider_cost_range` multiplies raw token counts with "no conversion needed" — a latent 1e6 bug; the bare-name lookup is unverified/dead. The SKILL.md proxy tiers (base → class) remain the documented manual fallback. Cascade: drop the `hub_vendor` field (always OpenRouter).
1. **Reframe, stay one skill.** SKILL.md opens "No API calls, no credentials, no estimation… ground truth" but half the body is a networked pricing engine. Split the doc into **Part A — ground truth** (local DB, no network) / **Part B — market valuation** (network, estimation) and attach the "always report a Local model estimate" standing rule to Part B.
1. **Formula lives in code only.** SKILL.md restates the token→$ formula, cache band, and outlier factor that the script already encodes (the `$`/M contradiction is how two homes for one math corrupts). SKILL.md names the constants (`OUTLIER_FACTOR`, `CACHE_FRACTION`) as greppable pointers; prose keeps only what has no code home (proxy tiers, data-reading caveats).

## Remaining work (next session)

### A. Formalize the calculation prose (the user's headline point)

Inventory of calculation logic currently in SKILL.md prose / agent-executed, candidates for code:

- **"Metrics to derive"** — input fraction, cached input %, burn rate ($/mo) are arithmetic the agent does from `--json`. Candidate: a small report/derive mode (in the existing script or a sibling) emitting these per model.
- **Variant-row summation** — SKILL.md still instructs the agent to sum `models[]` rows sharing (providerID, model id); the script already does this in `aggregate_models()`. The prose instruction is now duplicated/stale relative to the code.
- **Calibration workflow (5 steps)** — pulling the two windows, per-model metric derivation, and the **drift > 10 pp materiality flag** are all formalizable; only the interpretation ("assumption over- or under-states cost") is LLM work. Candidate: `calibrate` output that takes an assumed-factor input and emits a real-vs-assumed table with drift flags. **Open question: does the user want this as a second script/mode, or is deriving the table from existing JSON output enough?**
- **Proxy-tier arithmetic** — the base-model identification and comparable-class judgment is LLM (keep as prose); the final in/out/cache→$ math for the manually-chosen comparable could be a tiny helper or `--as` + listed pricing.

### B. Apply the 6 decisions (edits proposed in the prior session, NOT yet written)

1. `scripts/local_model_estimate.py`: delete map tier / `--remember` / `--map` / HF tier / `hub_vendor`; tag-aware matching; resolve the `--days`-only vs SKILL.md `--year`/`--all` asymmetry (passthrough or documented limitation); footnote when outlier screening leaves a single provider (the "range" is then one point); optional rename `provider` → `local_provider` (it's the OpenCode providerID; disambiguate from hub vendor).
1. `opencode/skills/usage-stats/SKILL.md`: Part A/B reframe; delete formula/metric arithmetic prose per decision 6; drop map references; keep proxy tiers + caveats.
1. `opencode/.gitignore`: `!skills/usage-stats/scripts/...` exception (or broader `!skills/*/scripts/`).
1. Delete `model-map.json` and `scripts/__pycache__/` (runtime litter, already ignored).

### C. Verify

- Run the updated script (`--days 1 --verbose`) and confirm both live models resolve via tag-aware search with **no** map file: `qwen3.8:27b`, `gemma4:26b`.
- Quality gates per repo AGENTS.md: `mdformat --wrap no` over touched markdown; yamllint n/a; commit policy = propose-and-review (yield diff + commit blocks, user commits).
- **Live-surface caution:** everything under `opencode/` is global agent config with hot-reload into every session — per the repo caution, edits must be raised to the user before persisting.

## Ground truth gathered this session (don't re-derive)

- Live OpenRouter search: `q=qwen3.8` → 8 candidates (`qwen3.8-27b`, `-max-prime`, `-omni-flash`, `-max-0902`, `:batch` variants, `-flash`, `2.4t-a95b`); `q=gemma4` → 4 (`gemma-4-26b-a4b-it`, `:free`, `gemma-4-31b-it`, `:free`).
- Current fuzzy margins (bare-name matching): qwen3.8 picks `qwen3.8-27b` at 0.778 vs runner-up 0.70 (margin 0.078 — knife-edge); gemma4 best 0.5 < 0.7 threshold → refused (this is why both map entries exist).
- Tag-aware matching (projected, not yet verified against live): `gemma4-26b` → 0.71 vs 0.64 runner-up; qwen `27b` wins on tag equality. **Verify in session, don't trust the projection.**
- `resolve_openrouter()` precedence is map → `--as` → search — the map silently overrides an explicit `--as` (registry semantics on a gitignored auto-written file; moot after decision 1).
- `git ls-files opencode/skills/usage-stats` → `SKILL.md` only. `SKILL.md` is currently **modified vs HEAD** (39+/27- vs `ece12d5`) — user work-in-progress; review before touching.
- Recent skill commits: `ece12d5` "usage-stats skill: add local model estimate (savings) section", `9c16a8e` "tweaks".

## Suggested skills for the next agent

- **grill-me** — if the calibration-script open question (A) or any decision needs re-opening; one question at a time.
- **handoff-lifecycle** — when this work is done and the handoff is to be digested (sec-review exit gate applies at removal, waivable by the user).
- **diagnose** — if the rewritten script misbehaves (wrong resolution, bad math).
