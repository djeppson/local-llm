---
name: review-maintainability
description: Maintainability area of the deep-code-review supervisor — concern isolation, coupling documented at the decision site, duplication and deletion triggers, and complexity regression. Loaded by ID from deep-code-review; deliberately not advertised on its own.
metadata:
  opencode/autoinvoke: false
---

One area of the `deep-code-review` supervisor. This lens is **open + anchored**: the standard supplies the warrant, not a closed net — an admissible finding engages a published anchor or a named upstream fact ("the change must mirror `<upstream>`, and here it diverges"); "it looks wrong" is not a finding.

## Authorities

- ISO/IEC 25010 *maintainability* (modularity, analyzability, modifiability, reusability).
- Parnas, "On the Criteria to Be Used in Decomposing Systems into Modules," *CACM* 15(12):1053–1058, 1972 — *information hiding*: a module's interface reveals as little as possible.
- The **technical-debt** framing — Cunningham (c. 1992).
- Complexity — McCabe, "A Complexity Measure," *IEEE TSE* 2:308–320, 1976 (cyclomatic), and **cognitive complexity** (popularized by SonarQube / SonarSource).
- Coupling / cohesion — high cohesion, low coupling is the target (e.g. the object-oriented metric families of Chidamber & Kemerer, *TSE* 1994).
- **Local instance:** when an anchor is language- or repo-specific, defer to the host repo's own conventions — its style guide, linter config, formatting gate. Those are the local instantiation of the general standard; cite them as such.

## What to look for

- Are concerns isolated, or is one unit doing several things?
- Is coupling to an external/upstream system **documented at the decision site** — a comment at the boundary that says *why* this shape, and *what breaks* if upstream changes?
- Is there a **deletion / cleanup trigger**? If a guard or branch is "for now," name its exit.
- **Single source of truth** — is the same fact or derivation duplicated? (A duplication is a future divergence bug.)
- **"Code is documentation"** — do the names and structure explain intent, or must the reader re-derive it?
- **Complexity regression** — did the change raise the cyclomatic / cognitive complexity of a path?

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
