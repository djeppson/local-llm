---
name: review-performance
description: Performance area of the deep-code-review supervisor — hot-path cost, allocation and async discipline, asymptotic regressions, and resource lifetime; measure before optimizing. Loaded by ID from deep-code-review; deliberately not advertised on its own.
metadata:
  opencode/autoinvoke: false
---

One area of the `deep-code-review` supervisor. This lens is **open + anchored**: the standard supplies the warrant, not a closed net — an admissible finding engages a published anchor or a named upstream fact ("the change must mirror `<upstream>`, and here it diverges"); "it looks wrong" is not a finding.

## Authorities

- ISO/IEC 25010 *performance efficiency* (time behaviour, resource utilization, capacity).
- **Profile-first** discipline — measure before optimizing. Knuth, "Structured Programming with Go To Statements," *CACM* 1980: "premature optimization is the root of all evil" warns against *unmeasured* optimization; the mirror discipline is *measure the hot path*.
- Asymptotic complexity (Big-O) regressions.
- **Local instance:** when an anchor is language- or repo-specific, defer to the host repo's own conventions — its style guide, linter config, formatting gate. Those are the local instantiation of the general standard; cite them as such.

## What to look for

- **Hot-path cost** — allocations, re-serialization, needless work, per-item work that should be batched.
- **Async / completion discipline** — does the change add an unnecessary await, block, or unbounded wait on the hot path?
- **Complexity regression** — did the change turn O(n) into O(n²), add a log factor, or add a second pass?
- **Memory / resource lifetime** — leaks, unbounded growth, retained references.
- A **new dependency or heavier code path** on the hot path (e.g. a JSON round-trip in the provider path) with no justification.
- When the change is tiny (a decorator, a small refactor), this lens likely returns **NONE** — say so; do not invent a cost.

## Report

A lens reports; it does not approve — the synthesis produces the single verdict. There is no per-lens verdict and no assumptions section: caveats ride inside `why:`.

Output exactly this shape, no preamble:

```
OUTPUT — exactly this format, no preamble:
LENS: <lens name>
FINDINGS:
- severity: <Critical|High|Low> | where: <file:line> | why: <one sentence> | fix: <concrete fix>

If nothing fires, output exactly:
LENS: <lens name>
FINDINGS: NONE
```

An open model has no pre-tagged checklist — assign the tier against the stated meanings:

```
Scale (advisory — no tier stops work):
- Critical: the change should not be merged as-is; address before any commit.
- High:     a real defect; fix now, or in an explicit deferred follow-up.
- Low:      polish, preference, or informational note.
```
