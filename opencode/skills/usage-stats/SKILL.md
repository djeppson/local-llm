---
name: usage-stats
description: Pull ground-truth token usage and cost data from OpenCode's local stats command for financial calculations — burn rate, per-model cost, cache efficiency, TCO calibration. Use when analyzing token usage or spend, adjusting cost-model factors, or comparing assumed vs actual usage factors.
---

# Usage Stats — ground truth for financial calculations

`opencode stats` reads the local OpenCode session database and reports *recorded* usage: tokens (input / output / reasoning / cache read / cache write), cost per model, and cache efficiency. No API calls, no credentials, no estimation. This is the ground truth that synthetic cost factors must be calibrated against.

## Quick start

```sh
opencode stats --models --cost                    # human-readable, current year
opencode stats --days 30 --cost --models --json   # machine-readable window for calculations
```

## Command reference

| Flag                              | Effect                                                                                                                                                                                |
| --------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `--days N`                        | Rolling window of the last N days; `--days 0` = calendar today. "Last 24 hours" = `--days 1`, "today" = `--days 0` — the two diverge across midnight, so state which you're reporting |
| `--year YYYY`                     | Calendar year                                                                                                                                                                         |
| `--all`                           | Lifetime                                                                                                                                                                              |
| `--project .` or `--project <id>` | Restrict to one project                                                                                                                                                               |
| `--models`                        | Per-model table: tokens, steps, cost                                                                                                                                                  |
| `--cost`                          | Cost & tokens section (includes `cached input` %)                                                                                                                                     |
| `--tools`                         | Tool reliability (calls, failures, P50 durations)                                                                                                                                     |
| `--limit N`                       | Rows shown in detailed sections                                                                                                                                                       |
| `--json`                          | Single JSON aggregate; stable shape for scripting                                                                                                                                     |

Flags combine freely. Windows are the only time controls — there is no monthly grouping or embedded time series.

## Metrics to derive

From the `--json` shape (`tokens` block at top level; per model under `models[]` with its own `tokens` and `cost`):

- **Input fraction** = `input / (input + output)` — compare against the cost model's assumed input fraction.
- **Cached input %** = `cache.read / (cache.read + input)` — printed directly by `--cost`. This is the *comparable* cache metric for the cost model's assumed cache-hit fraction.
- **Cost per model** = `models[].cost` — recorded USD; no rate math needed.
- **Burn rate ($/mo)** = window `cost` ÷ window days × 30 — derive from `--days 30` and cross-check with `--days 90`.
- **Variant rows:** `models[]` can list one model across several rows (per variant, some zero-token). Sum rows sharing (providerID, base model id) before computing any per-model metric.

## Caveats — do not misread the data

- **`cache.read` is cumulative, not a hit rate.** Every turn re-sends the conversation prefix, so the same cached tokens are counted each turn; raw `cache.read / input` routinely exceeds 100%. Use the normalized `cached input` percentage instead.
- **Local models report `cost: 0`** (Ollama etc.). Correct — the hardware is owned. Their cost belongs in an owned-hardware TCO view, not a cloud rate table. Do not let a cost-sorted view imply local inference is free. Compute the market-equivalent value: see "Local model estimate (savings)".
- **`cache.write` is almost always 0** across models (one historical qwen3.6-plus-free anomaly). Semantics unconfirmed — do not build calculations on cache-write without first verifying what the field counts.
- **Reasoning tokens are a separate counter**, not folded into output for all providers; keep them distinct when comparing to pricing that bills output-only.

## Local model estimate (savings)

Local models record `cost: 0` (owned hardware). Whenever you do cost or financial analysis (`--cost`, burn rate, TCO, per-model cost tables), also report a **Local model estimate** section: the market-equivalent value of locally-processed tokens, computed below. Report it **separately** from recorded cloud spend — it is a market-equivalent estimate, not a deduction, and not the hardware TCO.

### Compute it with the script

`scripts/local_model_estimate.py` (stdlib only, no credentials) runs `opencode stats` itself, selects the `cost: 0` models, resolves their hub IDs, pulls live per-provider pricing, and emits the report shape below. The pricing pitfalls used to be prose to remember; they are now script behavior:

```sh
python3 scripts/local_model_estimate.py --days 1            # same window as the stats report
python3 scripts/local_model_estimate.py --days 30 --verbose # + full per-provider table
```

- **ID resolution:** `model-map.json` → `--as LOCAL=HUB-ID` → OpenRouter search (`GET /models?q=<term>`). Local tags are **not** hub IDs, and appending a search term to the model *list* endpoint silently returns the unfiltered default list — the search endpoint is the only way to search. Ambiguous search results are refused, not guessed: pass `--as`, then `--remember` to persist the mapping into `model-map.json` for future runs.
- **Token → dollar, per provider:** `in × prompt + out × completion + reasoning × (internal_reasoning, else the completion rate) + cache.read × (input_cache_read, else 20–50% of input, flagged on that provider line)`. OpenRouter prices are $/token; the HF Router fallback is $/M — the script applies each hub's own units.
- **Outlier screening:** a provider >5× the median of provider totals is footnoted and excluded from the range — one premium endpoint must not define the top.
- **Exit 2** = one or more model unresolved; use the fallback tiers below.

### Fallback tiers (unlisted on OpenRouter or HF Router)

Price manually and tag the line with its tier:

1. **Proxy (base).** Follow the hub `base_model:` tag (`curl -s "https://huggingface.co/api/models?search=<name>&limit=10"` → `tags`) to the base architecture and price that: `proxy→<base>`.
1. **Proxy (class).** No base: price by parameter-count / MoE class against listed comparables: `class proxy`, state the assumption.

### Report shape

The script's plain output matches this shape (keep its footnotes — excluded outliers, assumed cache rates — verbatim):

```text
Local model estimate — <window>
  qwen3.8:27b    in 2.0M / out 504K / cache 8.0M     $0.74–$3.52   listed -> qwen/qwen3.8-27b
    outlier: Cerebras $10.67 (excluded, >5x median)
  ornith-1.5:35b in ...   / out ...   / cache ...    $0.8–$1.4    proxy→Qwen3.6-35B-A3B
  total: $1.5–$4.9  (≈$3.2 midpoint)
```

Per-model range from the live-provider spread (outliers footnoted); total = sum of per-model ranges; point estimate = midpoint of the total range (or a stated choice with a one-line reason).

## Calibration workflow

1. Pull two windows: `opencode stats --days 30 --cost --models --json` and `opencode stats --all --cost --models --json`.
1. Derive the metrics above per model. Report per-model, not just aggregate — model-switching (e.g. GLM-5.2 vs Qwen vs Ollama) hides inside aggregates.
1. Prefer the recent window for forward-looking factors; the lifetime window for the long-run TCO view.
1. Compare real factors against the cost model's assumed factors — take the assumed values from the cost model being calibrated. Flag drift > 10 percentage points as material, and note the direction (assumption over- or under-states cost).
1. Feed adjusted factors back into the cost model and re-render; state which numbers changed and why.
