---
name: deep-code-review-correctness
description: Correctness lens of the deep-code-review orchestrator — one independent reader per lens, each loading its own skill by ID. Verifies logic matches its spec/contract (every branch, every edge/degenerate case), byte-for-byte pass-through on additive changes, exact results (no silent rounding/truncation), and differential review against an upstream it must mirror. Loaded by deep-code-review's fan-out; load by ID only. Use when fanning out the correctness lens, or when the user names it directly.
metadata:
  opencode/autoinvoke: false
---

One lens of the `deep-code-review` orchestrator — one independent reader per lens, each loading its own skill by ID and seeing only its own authorities. **Finding discipline:** a finding is admissible only if it engages a warrant — a *published anchor* (the Authorities below or a named one), a *named upstream fact* ("upstream `<path>` does X; the change does Y"), or the *repo's codified rules* — and cites one anchor per finding; for a language- or repo-specific standard, defer to the host repo's own conventions (style guide, linter, `clippy.toml`, `mdformat` gate). "It looks wrong" / "I'd write it differently" is not a finding. Tag any must-reach-the-user finding `Critical` — the orchestrator guarantees (best-effort) it reaches the user.

## Authorities

ISO/IEC 25010 *functional suitability* (completeness, correctness, appropriateness) + *reliability* (fault tolerance, recoverability); requirements- and contract-based verification; edge-case / boundary analysis; **differential review** (comparing the change's behavior against its spec, or against a reference/upstream implementation, to expose a divergence).

## What to look for

- Does the logic match its spec/contract — *every* branch and *every* edge/degenerate case (empty, null/none, single-element, overflow, boundary, off-by-one)?
- Is the pass-through / default path **byte-for-byte preserved** when the change is additive?
- Are results exact — no silent rounding, truncation, or loss of precision?
- Is there an upstream/spec the change must mirror, and does it match **byte-for-byte** (differential review)?
- Is completeness claimed while a case is silently missing?
