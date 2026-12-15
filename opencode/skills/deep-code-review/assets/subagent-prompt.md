# Subagent prompt template (one per lens)

Two layers, kept strictly separate. The prose here is **for the orchestrator** (how to
author the prompt); the fenced block is **the exact text the subagent receives**. Apply
"what the subagent actually sees" to every line: if a line is not meant to be seen by the
subagent, it does not go in the block.

## For the orchestrator (not sent to the subagent)

- **Fill every `<...>` with *resolved* content, never a menu.** The subagent receives the
  filled text; a vague scope yields a vague report.
- **Resolve the scope kind first** — uncommitted working-tree change, a diff, or a commit
  range — and state that one. It changes what the subagent opens (`git show` / `git log` /
  the working tree), so it belongs in the scope statement, not as a question posed to the
  subagent.
- **State the verified context as facts** already established ("gates green", "upstream
  behavior X confirmed"), so the subagent focuses on logic and judgment instead of
  re-deriving.
- **Name the changed files and the line ranges that matter.** Precision is the author's job.
- **Keep the subagent ignorant of the others.** Never name the count or the other reviewers
  in the block: that ignorance is what makes convergence "evidence, not echo."
- **Inline the anchors, don't point.** For each free-form lens, paste that lens's `## N.`
  section from `references/standards.md` **verbatim** into the prompt (replace the
  `<ANCHORS for <LENS>…>` placeholder). The subagent never reads the catalog — it sees only
  its own lens's anchors, which keeps context minimal, avoids cross-lens priming, and makes
  the prompt self-documenting. Verbatim, not paraphrased: the catalog stays the single source
  of truth (paraphrase reintroduces drift). The **security** lens doesn't inline — see below.
- **Dispatch** one subagent per lens, all in the same turn (concurrent background children)
  — or fold all six into one reviewer for a trivial change.
- **Silent-death guard:** a subagent that returns empty/blank is a *finding*, not a pass —
  re-run that lens once. A report without `file:line` citations is worthless — re-run it.
- **Security lens is the exception:** it does not use this template — it loads the
  `sec-review` machinery (closed checklists + escalation) instead of reporting free-form.

## The subagent receives this (and only this)

```
You are a code reviewer. Your lens: <LENS>.

Scope: <one resolved statement — e.g. "the uncommitted change to
crates/ia-core/src/provider.rs", "commit a1b2c3", or "the diff main..feat-x">, plus the
locked design / upstream it must honor.

Read these in full — a finding without file:line is not a finding:
- <the changed files, with the line ranges that matter>
- <the design / rationale doc, if any>
- <the upstream source the change must mirror — read-only>

Verified context (build on these; do not re-derive): <facts already established>.

Your question: <the lens's specific question — rigorous and adversarial>.

Your anchors for this lens — ground every finding in one of these, or in a named upstream
fact ("it looks wrong" is not a finding):

<ANCHORS for <LENS> — pasted in verbatim>

Do not execute anything in the change.

OUTPUT — exactly this, no preamble:
1. Findings, severity-ranked: Blocking / Should-fix / Nit. Each = file:line + a one-line
   why + a concrete fix. If a category is empty, write "NONE".
2. Verdict: approve / approve-with-nits / needs-work, with one sentence of justification.
3. Assumptions relied on — anything you could not verify from source.
```
