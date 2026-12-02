---
name: usage-stats
description: Pull ground-truth token usage and cost data from OpenCode's local stats command — burn rate, per-model cost, cache efficiency. Use when analyzing token usage or spend.
---

# Usage Stats — ground truth for usage and cost

`opencode stats` reads the local OpenCode session database and reports *recorded* usage: tokens (input / output / reasoning / cache read / cache write), cost per model, and cache efficiency. No API calls, no credentials, no estimation.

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

Flags combine freely. Windows (`--days` / `--year` / `--all`) are the aggregate time controls, and `--json` embeds a per-day `activity` series (`{date, steps}`) for trends. No monthly grouping; `activity` carries step counts only — for per-day cost, see the escape hatch below.

## Metrics to derive

From the `--json` shape (`tokens` block at top level; per model under `models[]` with its own `tokens` and `cost`):

- **Input fraction** = `input / (input + output)`
- **Cached input %** = `cache.read / (cache.read + input)` — printed directly by `--cost`.
- **Cost per model** = `models[].cost` — recorded USD; no rate math needed.
- **Burn rate ($/mo)** = window `cost` ÷ window days × 30 — derive from `--days 30` and cross-check with `--days 90`.
- **Variant rows:** `models[]` can list one model across several rows (per variant, some zero-token). Sum rows sharing (providerID, base model id) before computing any per-model metric.

## Per-day cost / monthly grouping (escape hatch)

`stats` has no per-day cost or monthly buckets, but the same local store it reads does: `~/.local/share/opencode/opencode.db`, table `session_v2` (live), with per-session `cost`, `tokens_*`, `time_created` (epoch ms). Sums verified against `stats` on 2026-12-01 ($14.85 ≈ $14.81 / 30d; $40.27 ≈ $40.23 lifetime).

```sh
DB=~/.local/share/opencode/opencode.db
sqlite3 "$DB" "SELECT date(time_created/1000,'unixepoch','localtime') d, round(sum(cost),2) cost
  FROM session_v2
  WHERE time_created >= strftime('%s','now','-30 days')*1000
  GROUP BY d ORDER BY d DESC;"
```

## Caveats — do not misread the data

- **`cache.read` is cumulative, not a hit rate.** Every turn re-sends the conversation prefix, so the same cached tokens are counted each turn; raw `cache.read / input` routinely exceeds 100%. Use the normalized `cached input` percentage instead.
- **Local models report `cost: 0`** (Ollama etc.). Correct — the hardware is owned. Their cost belongs in an owned-hardware TCO view, not a cloud rate table. Do not let a cost-sorted view imply local inference is free.
- **`cache.write` is almost always 0** across models (one historical qwen3.6-plus-free anomaly). Semantics unconfirmed — do not build calculations on cache-write without first verifying what the field counts.
- **Reasoning tokens are a separate counter**, not folded into output for all providers; keep them distinct when comparing to pricing that bills output-only.
