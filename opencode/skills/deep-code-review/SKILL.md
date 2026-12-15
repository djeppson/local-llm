---
name: deep-code-review
description: Standards-grounded, parallel multi-lens code review of a change, diff, PR, or commit. Decompose the change into six always-run lenses (correctness, code quality/idiom, maintainability, testing, security, performance); fan out one `general` subagent per lens in parallel, each reporting severity-ranked, standard-anchored findings (file:line + why + fix) or NONE; then synthesize — merge, de-duplicate, re-rank by severity, and convergence-count how many independent lenses flagged each finding (5/6 is a confirmed defect, not a lone read). The security lens delegates to the sec-review gate (escalation lives only there). An empty subagent return is a finding, not a pass (silent-death guard). Advisory by default; a security-gate mode engages escalation. Use when the user asks to "review this change / diff / PR" or "code review", or wants an adversarial multi-lens review before committing. Commit authority stays with the user (propose-and-review).
---

# Deep Code Review

A standards-grounded, parallel, multi-lens review. The value is the **synthesis**: independent lenses run in parallel, then their findings are merged, de-duplicated, re-ranked by severity, and **convergence-counted** — how many *independent* lenses flagged the same thing. Six lenses on it = a confirmed defect; one lens = a read to verify.

**Posture:** advisory by default — a verdict, ranked findings, and a draft commit; it never commits and never stops work. Only the **security lens** (which delegates to the `sec-review` gate) can escalate and stop work. Each advisory finding must engage a published anchor or a named upstream fact (catalog in `references/standards.md`) — "it looks wrong" is not a finding.

## The six lenses (all always run)

Each lens is one subagent, one question, one anchor; finding nothing reports `NONE` — a valid, cheap result, not a failure. The six map onto ISO/IEC 25010's quality characteristics.

| Lens | Question | Anchor (full catalog in `references/standards.md`) |
| -- | -- | -- |
| **Correctness** | Logic right *and complete* vs. spec/upstream? Edge cases? Pass-through byte-for-byte preserved? | Requirements/contract + edge-case analysis, differential review; 25010 functional suitability + reliability |
| **Code quality / idiom** | Idiomatic, well-structured, no excessive redirection, single-responsibility? | Language style guide + linters, *Refactoring* (Fowler); 25010 maintainability/readability |
| **Maintainability** | Concerns isolated? Coupling documented *at the decision site*? What breaks on an upstream change? Deletion trigger real? | Technical debt (Cunningham, c. 1992), coupling/cohesion, single-source-of-truth; 25010 maintainability |
| **Testing** | Does the suite guard the *failure mode* (the bug that returns success)? Coverage gaps? Edge/degenerate cases pinned? | ISO/IEC/IEEE 29119, mutation testing (Petrović 2021), coverage |
| **Security / guardrails / fidelity** | Guardrails intact? No new env/credential surface? Design matches locked spec? — **delegate to `sec-review`** (closed checklist + escalation). Do not re-derive its anchors. | `sec-review` (CWE · OWASP Top 10 / Agentic Top 10 · AISVS · NIST SSDF · MITRE ATLAS) |
| **Performance** | Hot-path cost? Allocation / async / needless work? Complexity regression (Big-O)? | 25010 performance efficiency; profile-first / measure-then-optimize |

## Process (universal core, in order)

1. **Skim the change + supporting context.** Open the changed files, the locked design / rationale (a handoff, ADR, or the upstream it must mirror), and any test/verification evidence. **Build on what is already verified** — if the gates are green and an upstream behavior is confirmed, say so; do not re-derive it.
1. **Decompose into the six lenses.** Each lens is **independent** — distinct question, distinct slice, self-contained findings, no inter-lens dependency — which is the criterion for running in parallel. For a trivial change one subagent may work all six sequentially; fan out to six parallel subagents when the lenses are genuinely independent. Exhaustiveness (all six) is the invariant either way.
1. **Fan out — one `general` subagent per lens, all in the same turn** (concurrent background children). Use the prompt template in `assets/subagent-prompt.md`; fill in the lens, the exact files/upstream to open, the lens question, and the verified context.
1. **Silent-death guard.** Verify *each* subagent produced a real report. **An empty or blank return is a finding, not a pass** — re-run that lens once. A prior run in this environment lost an entire subagent batch to a silent startup failure; "I didn't get a report" must never read as "clean."
1. **Synthesize.** Merge all six reports; de-duplicate; re-rank by severity (Blocking / Should-fix / Nit); convergence-count each (below); cross-validate; produce the report below.
1. **Propose-and-review (repo-specific — defer to the host's commit policy).** In a propose-and-review repo, commit authority stays with the user: present the commit message alone, then the full `git add <paths> && git commit -m "…"` command; the user commits. **Surface open decisions, do not resolve them.** If the host has no commit policy, the review ends at the verdict.
1. **(Optional, repo-specific) Materialize the result as a handoff** if the host uses one (e.g. a `.scratch/` handoff + index entry, state `new`); skip if it has none.

## Convergence counting (the standout move)

Independence makes convergence **evidence, not echo** — count how many *independent* lenses flagged the same underlying issue:

| Convergence | Reading | Action |
| -- | -- | -- |
| 1 lens | A read — possibly a misread or a lens artifact | Nit / Should-fix; **flag "single-unit — verify before acting."** |
| 2–3 lenses | A real cross-cutting theme | Likely Should-fix |
| 4–6 lenses | **Confirmed** — reviewers converged | A genuine defect (Should-fix / Blocking) |

## Hard constraints ("not vibes" + safety)

- **The target is resolved, never fabricated.** Run against the bounded scope the user named (or confirmed); if none is named, ask. Do not invent a target or a handoff to review.
- **Findings are anchored** to a published anchor (`references/standards.md`) or a named upstream fact — not vibes.
- **`file:line` citations are mandatory.** A report without them is worthless — re-run it.
- **Advisory lenses never stop work.** Blocking / Should-fix / Nit are *verdicts about the change*, not stops. Escalation / stop-work flows **only** via the security lens → `sec-review` (Critical → `ESCALATE` → stop the affected work).
- **Commit authority stays with the user** (propose-and-review repo). Never commit; never amend a prior commit (e.g. a mangled subject) without explicit instruction — surface it.
- **Surface open decisions, do not resolve them.** A genuine fork is the user's; present it.

## Modes

- **Default (advisory):** all six lenses run, each reports findings-or-`NONE`; **no stop-work**.
- **Security-gate** (opt-in — "security review" / "run the gate" — or at a handoff's digestion, deferring to `sec-review`'s own default): the security lens engages `sec-review`'s escalation (a Critical finding stops the affected work).

## Report format (synthesis output)

1. **Overall verdict** — go / no-go, or approve / approve-with-nits / needs-work, one line.
1. **De-duplicated findings table** — sev · finding · units · `file:line`.
1. **Confirmed strengths** — stated explicitly (security-clean, no redirection, …).
1. **Open decisions for the user** — unresolved forks; do not decide them.
1. **Recommended next steps** — tiered (clean-approve delta / maintainability / polish).
1. **Then propose-and-review** (if the host is propose-and-review): commit message, then the full `git add … && git commit` command.
