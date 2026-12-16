---
name: deep-code-review-performance
description: Performance lens of the deep-code-review orchestrator — one independent reader per lens, each loading its own skill by ID. Checks hot-path cost (allocations, re-serialization, batchable per-item work), async/completion discipline (needless await/block/unbounded wait), complexity regressions (Big-O), memory/resource lifetime, and unjustified new heavy dependencies on the hot path; returns NONE for tiny changes. Grounded in ISO/IEC 25010 performance efficiency + profile-first (Knuth). Loaded by deep-code-review's fan-out; load by ID only. Use when fanning out the performance lens, or when the user names it directly.
metadata:
  opencode/autoinvoke: false
---

One lens of the `deep-code-review` orchestrator — one independent reader per lens, each loading its own skill by ID and seeing only its own authorities. **Finding discipline:** a finding is admissible only if it engages a warrant — a *published anchor* (the Authorities below or a named one), a *named upstream fact* ("upstream `<path>` does X; the change does Y"), or the *repo's codified rules* — and cites one anchor per finding; for a language- or repo-specific standard, defer to the host repo's own conventions (style guide, linter, `clippy.toml`, `mdformat` gate). "It looks wrong" / "I'd write it differently" is not a finding. Tag any must-reach-the-user finding `Critical` — the orchestrator guarantees (best-effort) it reaches the user.

## Authorities

ISO/IEC 25010 *performance efficiency* (time behaviour, resource utilization, capacity); **profile-first** discipline — measure before optimizing (Knuth, "Structured Programming with Go To Statements," *CACM* 1980: "premature optimization is the root of all evil" warns against *unmeasured* optimization; the mirror discipline is *measure the hot path*); asymptotic complexity (Big-O) regressions.

## What to look for

- **Hot-path cost** — allocations, re-serialization, needless work, per-item work that should be batched.
- **Async / completion discipline** — does the change add an unnecessary await, block, or unbounded wait on the hot path?
- **Complexity regression** — did the change turn O(n) into O(n²), add a log factor, or add a second pass?
- **Memory / resource lifetime** — leaks, unbounded growth, retained references.
- A **new dependency or heavier code path** on the hot path (e.g. a JSON round-trip in the provider path) with no justification.
- When the change is tiny (a decorator, a small refactor), this lens likely returns **NONE** — say so; do not invent a cost.
