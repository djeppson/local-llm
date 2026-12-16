---
name: review-correctness
description: Correctness review — logic and completeness vs. the spec/contract, edge and degenerate cases, and differential review against the stated upstream or locked design. Reports anchor-cited, severity-ranked findings (file:line + why + fix) or NONE.
metadata:
  opencode/autoinvoke: false
---

This lens is **open + anchored**: the standard supplies the warrant, not a closed net — an admissible finding engages a published anchor or a named upstream fact ("the change must mirror `<upstream>`, and here it diverges"); "it looks wrong" is not a finding.

## Authorities

- ISO/IEC 25010 *functional suitability* (completeness, correctness, appropriateness) and *reliability* (fault tolerance, recoverability).
- Requirements- and contract-based verification: the spec or contract the change claims to satisfy.
- Edge-case / boundary analysis.
- **Differential review** — comparing the change's behavior against its spec, or against a reference/upstream implementation, to expose a divergence.
- **Local instance:** when an anchor is language- or repo-specific, defer to the host repo's own conventions — its style guide, linter config, formatting gate. Those are the local instantiation of the general standard; cite them as such.

## What to look for

- Does the logic match its spec/contract — *every* branch and *every* edge/degenerate case (empty, null/none, single-element, overflow, boundary, off-by-one)?
- Is the pass-through / default path **byte-for-byte preserved** when the change is additive?
- Are results exact — no silent rounding, truncation, or loss of precision?
- Is there an upstream/spec the change must mirror, and does it match **byte-for-byte** (differential review)?
- Is the implementation faithful to its locked design — did every invariant the design said must hold survive the change?
- Is completeness claimed while a case is silently missing?

## Report

This lens reports; it does not approve. The output has no verdict line and no assumptions section: caveats ride inside `why:`.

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
