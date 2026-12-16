---
name: deep-code-review
description: Parallel, multi-lens, standards-grounded review of a change, diff, PR, or commit. Per-lens specialist skills (correctness, quality, maintainability, testing, performance; plus on-demand conformance vs the repo's codified rules) load by ID; the security lens reuses sec-review's area skills (sec-review-{se,ne,cp,so}) as peers. One subagent per lens reports severity-ranked, anchored findings or NONE, ignorant of the others; the orchestrator synthesizes and convergence-counts. Critical is a universal delivery lever — any lens may tag a finding to guarantee it reaches the user (best-effort; the orchestrator delivers it, never suppressing), a loud tag not a halt. Fully advisory — no lens stops work; an empty subagent return is a finding, not a pass; for a hard halt, invoke sec-review standalone. Use when the user asks to 'review this change / diff / PR' or 'code review', wants an adversarial multi-lens review, or a 'standards review' of house rules. Commit authority stays with the user (propose-and-review).
---

# Deep Code Review

A standards-grounded, parallel, multi-lens review. The value is the **synthesis**: independent lenses run in parallel, then their findings are merged, de-duplicated, re-ranked by severity, and **convergence-counted** — how many *independent* lenses flagged the same thing. A cluster of independent lenses on it = a confirmed defect; one lens = a read to verify.

**Posture:** **fully advisory** — a verdict, ranked findings, and a draft commit; the agent never commits and **no lens ever stops work** — the user is the only pause point. A finding may be *loud*: **`Critical` is a universal delivery lever** — *any* lens may tag a finding `Critical` to guarantee (best-effort) it reaches the user — but it is a *priority/delivery tag*, not a *halt*: disposition rests with the user. The **orchestrator is responsible for delivering every `Critical` to the user** (it may *enrich* with context, *never suppress* — the asymmetric-immunity / tag-preservation invariant). For a **hard halt**, the user invokes `sec-review` **standalone** (its escalation-as-halt is untouched). Each finding must engage one of three warrant classes — a published anchor, a named upstream fact, or **this repo's own codified rules** — "it looks wrong" is not a finding.

## Lenses (one subagent each, all load by ID)

Each lens is one `general` subagent, one question, one anchor; finding nothing reports `NONE` — a valid, cheap result, not a failure. The five advisory lenses + the on-demand conformance lens are **per-lens specialist skills** (load by ID, `opencode/autoinvoke: false`); the security lens is **`sec-review`'s area skills, reused as peers** — single source of truth, do not re-derive. All six map onto ISO/IEC 25010's quality characteristics; the decomposition is a generalization of **Fagan inspection** (one lens ≈ one inspection role), and *independence* is what makes the convergence count *evidence, not echo*.

| Lens | Skill ID (load by ID) | Question |
| -- | -- | -- |
| **Correctness** | `deep-code-review-correctness` | Logic right *and complete* vs. spec/upstream? Edge cases? Pass-through byte-for-byte preserved? |
| **Code quality / idiom** | `deep-code-review-quality` | Idiomatic, well-structured, no excessive redirection, single-responsibility? |
| **Maintainability** | `deep-code-review-maintainability` | Concerns isolated? Coupling documented *at the decision site*? Deletion trigger real? |
| **Testing** | `deep-code-review-testing` | Does the suite guard the *failure mode*? Coverage gaps? Edge/degenerate cases pinned? |
| **Performance** | `deep-code-review-performance` | Hot-path cost? Allocation / async / needless work? Complexity regression (Big-O)? |
| **Security / guardrails / fidelity** | `sec-review` → area skills `sec-review-{se,ne,cp,so}` | Guardrails intact? No new env/credential surface? Design matches locked spec? — **reused**, not re-derived. |
| **Conformance** (on-demand) | `deep-code-review-conformance` | Does it honor the repo's own codified rules / a locked decision? |

The specialist skills set `opencode/autoinvoke: false`: not advertised in the model's available list, loadable only by ID — by this orchestrator's procedure, or by the user naming one. **Conformance** is the on-demand 7th (a "standards review" of house rules); the other five always run. Its authority is the repo's *codified rules* (the third warrant class — the kb *read*), inlined **from `AGENTS.md`, not a catalog**; findings grounded in the not-yet-codified four-surface *ownership rubric* are **advisory-until-citable**.

## Process (universal core, in order)

1. **Skim the change + supporting context.** Open the changed files, the locked design / rationale (a handoff, ADR, or the upstream it must mirror), and any test/verification evidence. **Build on what is already verified** — if the gates are green and an upstream behavior is confirmed, say so; do not re-derive it.
1. **Decompose into the lenses.** Each lens is **independent** — distinct question, distinct slice, self-contained findings, no inter-lens dependency — which is the criterion for running in parallel. For a trivial change one subagent may work all lenses sequentially; fan out to parallel subagents when the lenses are genuinely independent. Exhaustiveness (all lenses; conformance on-demand) is the invariant either way.
1. **Fan out — one `general` subagent per lens, all in the same turn** (concurrent background children). Build each prompt from the **dispatch contract** in `assets/subagent-prompt.md` — a *thin* contract: role + load-id + scope + shared output format + warrant-discipline + the `Critical` lever. The subagent **loads its own lens skill by ID** via the `skill` tool and reads its warrant there; the orchestrator does *not* inline the lens. Fill the contract's `<...>` variables *here*, with resolved content, never a menu (a vague scope yields a vague report):
   - **Scope first.** State the resolved scope as one of *an uncommitted working-tree change / a specific diff / a commit range* — it decides what the subagent opens (`git show` / `git log` / the working tree), so it belongs in the prompt, not posed as a question to the subagent.
   - **Name the changed files and the line ranges** that matter. Precision is the author's job.
   - **State verified context as facts** ("gates green: fmt/clippy clean, N tests pass", "upstream behavior X confirmed") so the subagent works logic and judgment, not re-derivation.
   - **One lens + one scope per subagent** — the lenses are parallel independent readers, not a single multi-role prompt. Keep each subagent **ignorant of the others by omission, not by a stated line** — feeding one another's findings poisons the convergence vote (agreement must be independent), and a "don't worry about the others" line would send it down a "what other agents?" rabbit hole.
   - **For the conformance lens**, the `<scope>`/`<warrant>` carries the repo's codified rules inlined **from `AGENTS.md`, not a catalog** — see `deep-code-review-conformance`.
   - **For the security lens**, dispatch to `sec-review`'s area skills (`sec-review-{se,ne,cp,so}`) — reuse, do not re-derive.
   - **Send the full filled contract; for each**, call `subagent` with `agent: general`, a short 3–5 word label, and the filled contract as `prompt`.
1. **Silent-death guard.** Verify *each* subagent produced a real report. **An empty or blank return is a finding, not a pass** — re-run that lens once. A prior run in this environment lost an entire subagent batch to a silent startup failure; "I didn't get a report" must never read as "clean."
1. **Synthesize.** Merge all reports; de-duplicate; re-rank by severity (Blocking / Should-fix / Nit); convergence-count each (below); cross-validate; **deliver every `Critical` to the user** (best-effort — enrich, never suppress); produce the report below.
1. **Propose-and-review (repo-specific — defer to the host's commit policy).** In a propose-and-review repo, commit authority stays with the user: present the commit message alone, then the full `git add <paths> && git commit -m "…"` command; the user commits. **Surface open decisions, do not resolve them.** If the host has no commit policy, the review ends at the verdict.
1. **(Optional, repo-specific) Materialize the result as a handoff** if the host uses one (e.g. a `.scratch/` handoff + index entry, state `new`); skip if it has none.

## Convergence counting (the standout move, synthesis-side)

Independence makes convergence **evidence, not echo** — count how many *independent* lenses flagged the same underlying issue. This is a *synthesis-side* operation only: a subagent is ignorant of the others, so the vote is **never** in the subagent instruction.

| Convergence | Reading | Action |
| -- | -- | -- |
| 1 lens | A read — possibly a misread or a lens artifact | Nit / Should-fix; **flag "single-unit — verify before acting."** |
| 2–3 lenses | A real cross-cutting theme | Likely Should-fix |
| 4+ lenses | **Confirmed** — reviewers converged | A genuine defect (Should-fix / Blocking) |

## Hard constraints ("not vibes" + safety)

- **The target is resolved, never fabricated.** Run against the bounded scope the user named (or confirmed); if none is named, ask. Do not invent a target or a handoff to review.
- **Findings are anchored** to a published anchor, a named upstream fact, or the repo's own codified rules — not vibes.
- **`file:line` citations are mandatory.** A report without them is worthless — re-run it.
- **No lens stops work; `Critical` is a universal delivery lever.** Any lens may tag a finding `Critical` — a *delivery* tag guaranteeing (best-effort) it reaches the user. The orchestrator **delivers** every `Critical` (it may *enrich* with context, *never suppress* — the asymmetric-immunity / tag-preservation invariant). `Blocking` / `Should-fix` / `Nit` are *verdicts about the change*, not stops; the *halt* is the user's decision, not the engine's. For a hard stop the user invokes `sec-review` **standalone** (untouched).
- **Commit authority stays with the user** (propose-and-review repo). Never commit; never amend a prior commit (e.g. a mangled subject) without explicit instruction — surface it.
- **Surface open decisions, do not resolve them.** A genuine fork is the user's; present it.

## Report format (synthesis output)

1. **Overall verdict** — go / no-go, or approve / approve-with-nits / needs-work, one line.
1. **De-duplicated findings table** — sev · finding · units · `file:line`.
1. **Confirmed strengths** — stated explicitly (security-clean, no redirection, …).
1. **Open decisions for the user** — unresolved forks; do not decide them.
1. **Recommended next steps** — tiered (clean-approve delta / maintainability / polish).
1. **Then propose-and-review** (if the host is propose-and-review): commit message, then the full `git add … && git commit` command.
