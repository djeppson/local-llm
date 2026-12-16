---
name: deep-code-review-testing
description: Testing lens of the deep-code-review orchestrator — one independent reader per lens, each loading its own skill by ID. Checks whether the suite guards the failure mode (the bug that silently returns success), pins edge/degenerate cases, exercises dead/untested branches, fills coverage gaps, and survives a mutation (flip the new assertion — does anything fail?). Grounded in ISO/IEC/IEEE 29119, Petrović 2021 mutation testing, coverage. Loaded by deep-code-review's fan-out; load by ID only. Use when fanning out the testing lens, or when the user names it directly.
metadata:
  opencode/autoinvoke: false
---

One lens of the `deep-code-review` orchestrator — one independent reader per lens, each loading its own skill by ID and seeing only its own authorities. **Finding discipline:** a finding is admissible only if it engages a warrant — a *published anchor* (the Authorities below or a named one), a *named upstream fact* ("upstream `<path>` does X; the change does Y"), or the *repo's codified rules* — and cites one anchor per finding; for a language- or repo-specific standard, defer to the host repo's own conventions (style guide, linter, `clippy.toml`, `mdformat` gate). "It looks wrong" / "I'd write it differently" is not a finding. Tag any must-reach-the-user finding `Critical` — the orchestrator guarantees (best-effort) it reaches the user.

## Authorities

ISO/IEC/IEEE 29119 (*Software Testing*); **mutation testing** — introduce a fault and ask whether the suite catches it; a suite that passes but *wouldn't* catch a near-miss is not guarding the failure mode (Petrović et al., "Does mutation testing improve testing practices?", 2021); **coverage** (line / branch, and specifically *edge / degenerate-case* coverage); the review question: does a test pin the *exact* bug a near-miss would introduce?

## What to look for

- Does the suite guard the **failure mode** — the bug that would *silently return success* — not just the happy path?
- Are edge / degenerate cases pinned (empty input, single element, overflow, the boundary the code checks)?
- Is there a **dead / untested branch** — a result-side path the suite never exercises?
- **Coverage gaps** — new code with no test; changed logic guarded only by the old test.
- **Mutation lens** — delete or flip the new assertion: does *anything* fail? If not, the test is decoration.
