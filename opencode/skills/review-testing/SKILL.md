---
name: review-testing
description: Testing area of the deep-code-review supervisor — whether the suite guards the failure mode rather than the happy path, pins edge and degenerate cases, and leaves no unexercised result-side branch. Loaded by ID from deep-code-review; deliberately not advertised on its own.
metadata:
  opencode/autoinvoke: false
---

One area of the `deep-code-review` supervisor. This lens is **open + anchored**: the standard supplies the warrant, not a closed net — an admissible finding engages a published anchor or a named upstream fact ("the change must mirror `<upstream>`, and here it diverges"); "it looks wrong" is not a finding.

## Authorities

- ISO/IEC/IEEE 29119 (*Software Testing*).
- **Mutation testing** — introduce a fault and ask whether the suite catches it; a suite that passes but *wouldn't* catch a near-miss is not guarding the failure mode (Petrović et al., "Does mutation testing improve testing practices?", 2021).
- **Coverage** — line / branch, and specifically *edge / degenerate-case* coverage.
- The review question: does a test pin the *exact* bug a near-miss would introduce?
- **Local instance:** when an anchor is language- or repo-specific, defer to the host repo's own conventions — its style guide, linter config, formatting gate. Those are the local instantiation of the general standard; cite them as such.

## What to look for

- Does the suite guard the **failure mode** — the bug that would *silently return success* — not just the happy path?
- Are edge / degenerate cases pinned (empty input, single element, overflow, the boundary the code checks)?
- Is there a **dead / untested branch** — a result-side path the suite never exercises?
- **Coverage gaps** — new code with no test; changed logic guarded only by the old test.
- **Mutation lens** — delete or flip the new assertion: does *anything* fail? If not, the test is decoration.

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
