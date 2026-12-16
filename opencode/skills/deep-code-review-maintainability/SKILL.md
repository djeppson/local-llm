---
name: deep-code-review-maintainability
description: Maintainability lens of the deep-code-review orchestrator — one independent reader per lens, each loading its own skill by ID. Checks concern isolation, coupling documented at the decision site, deletion/cleanup triggers, single-source-of-truth (no duplicated fact or derivation), "code is documentation," and complexity regressions (cyclomatic / cognitive). Grounded in Parnas information hiding, Cunningham technical debt, McCabe/SonarQube complexity (ISO/IEC 25010 maintainability). Loaded by deep-code-review's fan-out; load by ID only. Use when fanning out the maintainability lens, or when the user names it directly.
metadata:
  opencode/autoinvoke: false
---

One lens of the `deep-code-review` orchestrator — one independent reader per lens, each loading its own skill by ID and seeing only its own authorities. **Finding discipline:** a finding is admissible only if it engages a warrant — a *published anchor* (the Authorities below or a named one), a *named upstream fact* ("upstream `<path>` does X; the change does Y"), or the *repo's codified rules* — and cites one anchor per finding; for a language- or repo-specific standard, defer to the host repo's own conventions (style guide, linter, `clippy.toml`, `mdformat` gate). "It looks wrong" / "I'd write it differently" is not a finding. Tag any must-reach-the-user finding `Critical` — the orchestrator guarantees (best-effort) it reaches the user.

## Authorities

ISO/IEC 25010 *maintainability* (modularity, analyzability, modifiability, reusability); Parnas, "On the Criteria to Be Used in Decomposing Systems into Modules," *CACM* 15(12):1053–1058, 1972 — *information hiding*: a module's interface reveals as little as possible; the **technical-debt** framing, Cunningham (c. 1992); complexity — McCabe, "A Complexity Measure," *IEEE TSE* 2:308–320, 1976 (cyclomatic), and **cognitive complexity** (popularized by SonarQube / SonarSource); coupling / cohesion — high cohesion, low coupling is the target (e.g. the object-oriented metric families of Chidamber & Kemerer, *TSE* 1994).

## What to look for

- Are concerns isolated, or is one unit doing several things?
- Is coupling to an external/upstream system **documented at the decision site** — a comment at the boundary that says *why* this shape, and *what breaks* if upstream changes?
- Is there a **deletion / cleanup trigger**? If a guard or branch is "for now," name its exit.
- **Single source of truth** — is the same fact or derivation duplicated? (A duplication is a future divergence bug.)
- **"Code is documentation"** — do the names and structure explain intent, or must the reader re-derive it?
- **Complexity regression** — did the change raise the cyclomatic / cognitive complexity of a path?
