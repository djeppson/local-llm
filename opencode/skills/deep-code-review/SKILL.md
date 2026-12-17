---
name: deep-code-review
description: Standards-grounded, parallel multi-lens code review of a change, diff, PR, or commit. Decompose the change into five always-run lenses (correctness, code quality/idiom, maintainability, testing, performance); fan out one `general` subagent per lens in the same turn, each loading its own hidden lens skill and reporting anchor-cited, severity-ranked findings (file:line + why + fix) or NONE; then synthesize — merge, de-duplicate, re-rank Critical-first, and count converging lenses per finding as data (raw ratio; the user weighs it). An empty subagent return is a finding, not a pass; a twice-failed lens reports FAILED, never NONE. Single advisory posture — the synthesized report carries the one verdict (a recommendation, never an approval). Use when the user asks to "review this change / diff / PR" or "code review", or wants an adversarial multi-lens review before committing. Commit authority stays with the user (propose-and-review).
---

# Deep Code Review

A standards-grounded, parallel, multi-lens review. Five independent lenses run as concurrent subagents; the value is the **synthesis**: their reports are merged, de-duplicated, re-ranked by severity, and convergence-counted — raw ratios as data, weighed by the user, never stamped as doctrine. Cadence is batched: the user sees nothing until the synthesized report lands.

**Delivery obligations:** Reproduce each lens' findings verbatim with their original wording; orchestrator commentary or adjudication notes appear as marked context, visually separated from the finding text. Critical-tagged findings have immunity: they always appear in their original wording regardless of synthesis decisions, with explicit adjudication notes if dropped or merged.

**Posture:** single advisory stance. The verdict is a recommendation about the change, never an approval. Findings are delivered verbatim with their original wording, ordered by severity within whatever structure the family produces.

## Lens skills (hidden — load by ID only)

| Lens | Question | Skill ID (load with the `skill` tool) |
| -- | -- | -- |
| **Correctness** | Logic right *and complete* vs. spec/upstream? Edge cases? Pass-through byte-for-byte preserved? | `review-correctness` |
| **Quality / idiom** | Idiomatic, well-structured, no excessive redirection, single-responsibility? | `review-quality` |
| **Maintainability** | Concerns isolated? Coupling documented *at the decision site*? Deletion trigger real? | `review-maintainability` |
| **Testing** | Does the suite guard the *failure mode* (the bug that returns success)? Edge/degenerate cases pinned? | `review-testing` |
| **Performance** | Hot-path cost? Allocation / async discipline? Complexity regression (Big-O)? | `review-performance` |

## Process (universal core, in order)

1. **Resolve the target.** Run against the bounded scope the user named (or confirmed); if none is named, ask. Never fabricate a target, and never create a document to enable a review. Skim the changed files plus the supporting context: the locked design/rationale (a handoff, an ADR, or the upstream the change must mirror), and any test/verification evidence. **Build on what is already verified** — if the gates are green and an upstream behavior is confirmed, say so; do not re-derive it.
1. **Fan out — five `general` subagents, all in the same assistant turn** (concurrent background children). Each child first loads its own lens skill by ID (the table above), then reviews the shared brief: the exact files/upstream to open, the lens question, and the verified context. **Always five — never fold by size**; even a tiny diff gets the full five-lens net.
1. **Verify each return** before trusting it: well-formed `LENS:` / `FINDINGS:` shape, with `file:line` citations on every finding — a report without them is worthless; re-run that lens once with a format reminder. **An empty or blank return is a finding, not a pass** — a prior run in this environment lost an entire subagent batch to a silent startup failure; "I didn't get a report" must never read as "clean." A twice-failed lens is reported as `FAILED`, never `NONE`.
1. **Synthesize.** Merge the five reports; de-duplicate; re-rank Critical-first; cross-validate. **Critical-tagged findings have immunity**: they always appear in their original wording regardless of synthesis decisions. If synthesis would otherwise drop or merge a Critical finding, show the verbatim original PLUS an explicit adjudication note (e.g., "dropped at synthesis: unanchored" / "merged with correctness's entry"). Other findings may be dropped if unanchored — every surviving non-Critical finding cites a published anchor or a named upstream fact. Count lenses per finding as **data**: the raw ratio rides in the units column (e.g. `4/5`); convergence counts as evidence the user weighs, never as doctrine.
1. **Report**, in the format below.
1. **Close + optional materialization.** Propose-and-review (defer to the host's commit policy): present the commit message alone, then the full `git add <paths> && git commit -m "…"` command; the user commits — commit authority stays with the user. Surface open decisions, do not resolve them. Optionally materialize the result as a thin handoff (a `.scratch/` entry + index line) if the host uses one; skip if it has none.

## Report format (synthesis output)

The synthesis produces the single verdict; individual lenses never approve anything. Severity tiers are Critical / High / Low as defined inside each lens skill.

1. **Overall verdict** — one line: approve / approve-with-nits / needs-work. A recommendation, never an approval; the merge decision stays with the user.
1. **De-duplicated findings table** — `severity · finding · units · file:line`, Critical-first. Units is the raw convergence ratio (e.g. `4/5`): data the user weighs, not a stamp of truth.
1. **Confirmed strengths** — stated explicitly and concretely (idiomatic structure, the test that pins the failure mode, the pass-through left byte-for-byte intact).
1. **Open decisions for the user** — unresolved forks, surfaced not resolved.
1. **Tiered recommended next steps** — fix now / explicit deferred follow-up / polish.
1. **Propose-and-review close** — the commit message alone, then the full `git add <paths> && git commit -m "…"` command.
