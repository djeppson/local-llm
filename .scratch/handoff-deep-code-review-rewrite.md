# Deep Code Review rewrite — supervisor + specialist lenses

**Purpose.** Restructure the `deep-code-review` skill from one monolithic skill (shared anchor catalog + inlined prompt template) into the sec-review two-layer pattern: an advertised supervisor owning all mechanics, plus five non-advertised `review-*` specialist skills, each carrying one lens and its reporting contract. A grill session (2026-12-16) walked every branch of the design tree; every decision below is settled and user-confirmed.

**State.** Design settled **and the build is complete on disk (R1 + R2), verified 2026-12-17**: five `review-*` skill dirs, the thin supervisor, `references/` + `assets/` deleted after a zero-external-ref sweep, gates green. Two user-directed deltas over the grill's initial recommendations stand: the `review-` prefix (not `dcr-`) and the Critical/High/Low advisory scale (not Blocking/Should-fix/Nit). Next: the user reviews the diff and commits (propose-and-review) — the handoff + INDEX are the git-tracked artifacts; the skills are live config, persisted by the user's own process. One open item: the design's "state coverage up front" line (see Build).

## Settled design

### Architecture (two layers, strict separation)

```
skills/
├── deep-code-review/          # supervisor — advertised, owns all mechanics
│   └── SKILL.md               # rewritten (references/ + assets/ deleted)
├── review-correctness/        # specialists — autoinvoke: false, load-by-ID-only
├── review-quality/
├── review-maintainability/
├── review-testing/
└── review-performance/
```

Both the `sec-review` and `deep-code-review` families now use the same advisory posture: **no gate, no stop-work path, findings delivered verbatim with immunity-with-disclosure for Critical-tagged items**. The distinction is purely presentational—both produce counts-only tallies (`Result: <N> Critical / <M> High / <K> Low`), ordered by severity within their respective structures. Security remains separate; a security review means invoking `sec-review` directly.

### Specialist skills (five, flat dirs, hidden)

- IDs/names: `review-correctness`, `review-quality`, `review-maintainability`, `review-testing`, `review-performance`. Prefix `review-` + full word (user directive — replaced the initially proposed `dcr-`).
- Frontmatter: `name` = folder slug (write-a-skill standard — fixes the em-dash display-name deviation the `sec-review-*` files carry, don't copy it). Description follows the area pattern: `<Lens> area of the deep-code-review supervisor — <one-line scope>. Loaded by ID from deep-code-review; deliberately not advertised on its own.` Plus `metadata.opencode/autoinvoke: false`.
- Each skill carries exactly three sections and nothing else — no orchestration, no synthesis, no cross-references to other lenses:
  1. `## Authorities` — the lens's cited standards (harvest from the current `references/standards.md` §§1–4, 6 before deletion; §5 security is dropped). Includes the local-instance rule: the host repo's own conventions (style guide, linter config) are the local instantiation of the general standard.
  2. `## What to look for` — the lens's question list, same source. Fidelity-to-spec folds into correctness (which already owns differential review); the old §5's fidelity paragraph moves there too.
  3. `## Report` — the contract (below), including the tier definitions inline. The scale repeats in all five skills: self-containment was chosen over a shared catalog (duplication tolerated, drift risk accepted).

Adjudication model: **open + anchored** (user choice over closed checklists — a closed net trades away the long-tail defects free-form catches; sec-review contributes the architecture, not the epistemology). Every finding cites a published anchor or a named upstream fact — "it looks wrong" is not a finding. Unanchored findings are dropped at synthesis, not carried at face value.

Report contract (verbatim, goes in each `## Report`):

```
OUTPUT — exactly this format, no preamble:
LENS: <lens name>
FINDINGS:
- severity: <Critical|High|Low> | where: <file:line> | why: <one sentence> | fix: <concrete fix>

If nothing fires, output exactly:
LENS: <lens name>
FINDINGS: NONE
```

Severity scale (user directive — sec-review's label set): **Critical / High / Low**, advisory-weighted with mandatory delivery. The same words carry different weight in the two families: both now enforce verbatim reproduction and immunity-with-disclosure for Critical-tagged findings—no family gates execution anymore. Tier definitions go inline in each specialist (an open model has no pre-tagged checklist, so the reviewer assigns the tier against stated meanings):

```
Scale (advisory — findings ordered by severity, Critical first; mandatory delivery with immunity):
- Critical: the change should not be merged as-is; address before any commit. Always appears in its original wording regardless of synthesis decisions, with explicit adjudication notes if dropped or merged.
- High:     a real defect; fix now, or in an explicit deferred follow-up.
- Low:      polish, preference, or informational note.
```

No per-lens verdict and no assumptions section (user choice over adding trailer lines): caveats ride inside `why:`. An advisory system has exactly one verdict, produced by the synthesis — a lens doesn't approve anything, it reports.

### Supervisor skill (`deep-code-review`) — advertised, all mechanics live here

Body outline (must stay under 100 lines per the write-a-skill gate; as-built file is 40):

1. **Resolve the target** — named scope or ask; never fabricate; never create a document to enable a review. Skim the changed files and supporting context; build on what is already verified; state verified context as facts in the dispatch; name the changed files and the line ranges that matter.
2. **Fan out** — five `general` subagents, all in the same assistant turn, one per lens skill ID. Dispatch template shrinks to: *load skill `<id>`, apply it to this target, report per its contract* + the scope/context block. Subagent ignorance of the others is structural now — each sees only its own skill. **Always five, never fold by size** (user choice): folding lenses into fewer reviewers collapses independence — every observation correlated with every other — and convergence-as-evidence dies for exactly the small changes where corroboration matters most.
3. **Verify each return** — well-formed `LENS:` / `FINDINGS:` shape, or re-run that one lens **once** with a format reminder. An empty or blank return is a finding, not a pass; a twice-failed lens is reported as `FAILED`, never as `NONE` — "I didn't get a report" must never read as "clean."
4. **Synthesize** — merge, de-duplicate, re-rank by severity (Critical first), count lenses per finding, cross-validate conflicting findings. **Critical-tagged findings have immunity**: they always appear in their original wording regardless of synthesis decisions. If synthesis would otherwise drop or merge a Critical finding, show the verbatim original PLUS an explicit adjudication note. Other findings may be dropped if unanchored — every surviving non-Critical finding cites a published anchor or a named upstream fact. State coverage up front (`5/5 lenses returned`, or name the failures) so a degenerate case is distinguishable from a failure.
5. **Deliver the six-part report** (user choice over slimming or convergence-sorting): verdict line (`approve` / `approve-with-nits` / `needs-work` — a recommendation, never an approval) · de-duplicated findings table (`severity · finding · units · file:line`, where units = raw ratio, e.g. `4/5`) · confirmed strengths (whatever the lenses positively verified — no "security-clean" claim exists anymore) · open decisions surfaced, not resolved · tiered next steps · then propose-and-review (commit message alone, then the full `git add <paths> && git commit -m "…"` command; defer to the host's commit policy).
6. **Optional handoff materialization** if the host uses one (thin and conditional — no IN PROGRESS/PASS state machine; the review family has no gate to pass).

**Reporting cadence: batched** (user choice over staged-per-lens): the user sees nothing until the synthesized report lands. Accepted consequence: a mid-run loss (crash, token limit) shows nothing on screen — one authoritative output instead of five raw reports.

Convergence counting survives as **data, not doctrine** (user choice over tier language): the units column shows raw ratios; no "confirmed" / "verify before acting" vocabulary — the user weighs the convergence. Single-lens findings are not stamped as suspect; the ratio speaks.

**Delivery obligations:** Reproduce each lens' findings verbatim with their original wording; orchestrator commentary or adjudication notes appear as marked context, visually separated from the finding text. Critical-tagged findings have immunity: they always appear in their original wording regardless of synthesis decisions, with explicit adjudication notes if dropped or merged.

Single advisory posture: no modes section, zero stop-work paths. Neither family gates execution anymore.

### Build (complete, verified 2026-12-17)

R1 (restructure) and R2 (de-orchestration) are done on disk; a verification pass confirmed:
- **Structure.** `deep-code-review/` holds only `SKILL.md` (40 lines; `description` 961 chars ≤ 1024); `references/standards.md` + `assets/subagent-prompt.md` deleted after a zero-external-ref sweep (no dangling refs anywhere in the config tree); no lingering `conformance` / `deep-code-review-*` skill; the `sec-review` family (5 files) intact and untouched.
- **Five specialists** (`review-correctness` 51, `review-quality` 49, `review-maintainability` 52, `review-testing` 50, `review-performance` 50 lines): each `## Authorities / ## What to look for / ## Report`, `opencode/autoinvoke: false`, R2-de-orchestrated — zero supervisor references; the only "report" is the report contract (`LENS:` / `FINDINGS:` / `NONE`), the lens's own artifact.
- **Gates.** `mdformat --wrap no --compact-tables` clean over the new dirs + the supervisor; every body < 100 lines.
- **Dogfood.** *Not yet run* — spawn the supervisor on a real change (a recent commit in this repo is a candidate) to confirm the five subagents load their skills by ID, report findings-or-NONE, and that synthesis merges cleanly with no "no findings / nothing to synthesize" dead end.
- **Open item — coverage statement.** §4 step 4 calls for a report line stating coverage up front ("`5/5 lenses returned`" / name the `FAILED` ones), but the as-built supervisor names only `FAILED` (step 3) and its report format carries no coverage line. Decide whether to add it; it is the sole design-vs-implementation drift found.

## Suggested skills

- **write-a-skill** — authoring conventions for the new/rewritten skills: frontmatter rules, progressive-disclosure stages, the <100-line and mdformat gates.
- **handoff-lifecycle** — if the user asks to digest this handoff later: state machine, INDEX.md bookkeeping, and the digestion exit-gate sequence (waiver question first).

## Revision R2 (2026-12-16, post-R1-on-disk): de-orchestrate specialist files

User direction: specialist reviewer agents don't care how they were called — orchestration details must not leak into the workers. Applied to all five `review-*` files (structure, frozen verbatim blocks, Authorities / What-to-look-for content, and autoinvoke metadata untouched):

- **Description** → `<Area> review — <scope>. Reports anchor-cited, severity-ranked findings (file:line + why + fix) or NONE.` No supervisor reference, no advertising note.
- **Opener** → dropped "One area of the `deep-code-review` supervisor."; paragraphs now begin "This lens is **open + anchored**: …" directly.
- **Report preamble** → "This lens reports; it does not approve. The output has no verdict line and no assumptions section: caveats ride inside `why:`." (was: "— the synthesis produces the single verdict. There is no per-lens verdict …").
- Verified: grep `deep-code-review|supervisor|synthesi|subagent|orchestrat|advertised|by ID` over the five dirs → zero hits; mdformat gates rerun clean; 49–52 lines per file. Supervisor file itself untouched (its whole job is naming the specialists by ID).
