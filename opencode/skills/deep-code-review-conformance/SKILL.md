---
name: deep-code-review-conformance
description: "Conformance lens of the deep-code-review orchestrator — the on-demand 7th, loadable by ID: a 'standards review' against the repo's own codified rules (the third warrant class — the kb read). Checks conformance to the repo's/user's AGENTS.md (guardrails, gates, conventions: a scattered #[allow], a bypassed gate, a naming/lane violation, a docstring on the wrong surface), honor for a locked design/prior decision, and citation discipline. Advisory-until-citable for findings grounded in the not-yet-codified four-surface ownership rubric. Anchors inlined from AGENTS.md, not a catalog. Loaded by deep-code-review's fan-out when house-rule coverage is asked; load by ID only. Use when fanning out the conformance lens, or when the user asks for a 'standards review' of house rules."
metadata:
  opencode/autoinvoke: false
---

The on-demand **conformance** lens of the `deep-code-review` orchestrator — a "standards review" of the repo's own codified rules (the third warrant class — the kb *read*), loadable by ID. **Finding discipline:** your authority is the *repo's own codified rules* — the repo's/user's `AGENTS.md` sections (Design Guardrails, Quality Gates, the docstring ladder, the lanes/precedence), a *locked design or handoff decision*, and the repo's conventions; the orchestrator inlines the relevant `AGENTS.md` text into your prompt — those are your anchors, *not a static catalog*. Cite one anchor per finding; a finding grounded in an already-codified `AGENTS.md` section is fully admissible *now*, but a finding grounded in the not-yet-codified four-surface *ownership rubric* is **advisory-until-citable** until that rubric lands — say so on the finding. Tag any must-reach-the-user finding `Critical` — the orchestrator guarantees (best-effort) it reaches the user.

## Authorities

This repo's own **codified rules** (the third warrant class — the kb *read*): the repo's/user's `AGENTS.md` sections (Design Guardrails, Quality Gates, the docstring ladder, the lanes / precedence), a **locked design or handoff decision**, and the repo's own conventions. The orchestrator inlines the relevant `AGENTS.md` text into your prompt — those are your anchors, *not a static catalog*.

## What to look for

- Does the change conform to the repo's/user's `AGENTS.md` — its guardrails, gates, and codified conventions? (A scattered `#[allow]`, a bypassed quality gate, a naming / lane violation, a docstring placed on the wrong surface.)
- Does it honor a **locked design / prior decision** (a handoff, ADR, or a `## Decisions` block), or quietly re-open one?
- **Citation discipline (the rubric dependency is soft):** a finding grounded in an already-codified `AGENTS.md` section is fully admissible *now*; a finding grounded in the four-surface *ownership rubric* is **advisory-until-citable** until that rubric is codified — say so on the finding.
