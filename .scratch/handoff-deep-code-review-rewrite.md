# Deep Code Review rewrite — supervisor + specialist lenses

**Purpose.** Restructure the `deep-code-review` skill from one monolithic skill (shared anchor catalog + inlined prompt template) into the sec-review two-layer pattern: an advertised supervisor owning all mechanics, plus five non-advertised `review-*` specialist skills, each carrying one lens and its reporting contract. A grill session (2026-12-16) walked every branch of the design tree; every decision below is settled and user-confirmed.

**State.** Design settled; implementation not started. Done: full design, including two user-directed deltas over the grill's initial recommendations (`review-` prefix instead of `dcr-`; Critical/High/Low scale instead of Blocking/Should-fix/Nit). Next: build the five specialist dirs, rewrite the supervisor, delete the old references/assets after a reference sweep, run gates — then the user reviews the diff and commits.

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

The `sec-review` family is untouched by this rewrite: it stays as-is, keeps its own Critical=gating semantics, and remains the only home of the CWE/OWASP/AISVS/SSDF/ATLAS anchors. Security is no longer a lens of the review family at all — a security review means invoking `sec-review` directly.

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

Severity scale (user directive — sec-review's label set, stripped of its mechanics): **Critical / High / Low**, advisory-weighted. The same words carry different weight in the two families: in `sec-review`, Critical = stop work (gating); in the review family, Critical = *I recommend you don't merge without addressing this* — the strongest advisory, and nothing enforces it. Tier definitions go inline in each specialist (an open model has no pre-tagged checklist, so the reviewer assigns the tier against stated meanings):

```
Scale (advisory — no tier stops work):
- Critical: the change should not be merged as-is; address before any commit.
- High:     a real defect; fix now, or in an explicit deferred follow-up.
- Low:      polish, preference, or informational note.
```

No per-lens verdict and no assumptions section (user choice over adding trailer lines): caveats ride inside `why:`. An advisory system has exactly one verdict, produced by the synthesis — a lens doesn't approve anything, it reports.

### Supervisor skill (`deep-code-review`) — advertised, all mechanics live here

Body outline (must stay under 100 lines per the write-a-skill gate; current file is 66):

1. **Resolve the target** — named scope or ask; never fabricate; never create a document to enable a review. Skim the changed files and supporting context; build on what is already verified; state verified context as facts in the dispatch; name the changed files and the line ranges that matter.
2. **Fan out** — five `general` subagents, all in the same assistant turn, one per lens skill ID. Dispatch template shrinks to: *load skill `<id>`, apply it to this target, report per its contract* + the scope/context block. Subagent ignorance of the others is structural now — each sees only its own skill. **Always five, never fold by size** (user choice): folding lenses into fewer reviewers collapses independence — every observation correlated with every other — and convergence-as-evidence dies for exactly the small changes where corroboration matters most.
3. **Verify each return** — well-formed `LENS:` / `FINDINGS:` shape, or re-run that one lens **once** with a format reminder. An empty or blank return is a finding, not a pass; a twice-failed lens is reported as `FAILED`, never as `NONE` — "I didn't get a report" must never read as "clean."
4. **Synthesize** — merge, de-duplicate, re-rank by severity (Critical first), count lenses per finding, cross-validate conflicting findings, drop unanchored findings. State coverage up front (`5/5 lenses returned`, or name the failures) so a degenerate case is distinguishable from a failure.
5. **Deliver the six-part report** (user choice over slimming or convergence-sorting): verdict line (`approve` / `approve-with-nits` / `needs-work` — a recommendation, never an approval) · de-duplicated findings table (`severity · finding · units · file:line`, where units = raw ratio, e.g. `4/5`) · confirmed strengths (whatever the lenses positively verified — no "security-clean" claim exists anymore) · open decisions surfaced, not resolved · tiered next steps · then propose-and-review (commit message alone, then the full `git add <paths> && git commit -m "…"` command; defer to the host's commit policy).
6. **Optional handoff materialization** if the host uses one (thin and conditional — no IN PROGRESS/PASS state machine; the review family has no gate to pass).

**Reporting cadence: batched** (user choice over staged-per-lens): the user sees nothing until the synthesized report lands. Accepted consequence: a mid-run loss (crash, token limit) shows nothing on screen — one authoritative output instead of five raw reports.

Convergence counting survives as **data, not doctrine** (user choice over tier language): the units column shows raw ratios; no "confirmed" / "verify before acting" vocabulary — the user weighs the convergence. Single-lens findings are not stamped as suspect; the ratio speaks.

Single advisory posture: no modes section, zero stop-work paths. Escalation lives only in `sec-review`.

### Migration & gates (implementation order)

1. **Sweep for references first** — grep the config tree (`~/.config/opencode/`, repo `docs/`, `machine/`, other skills' bodies, AGENTS.md files) for `standards.md`, `subagent-prompt`, and `deep-code-review` before deleting anything. An earlier mid-session grep was declined; redo it carefully and surface any external references found.
2. Read the current `deep-code-review/references/standards.md` and `assets/subagent-prompt.md` in full — they are the source material for the specialists' `## Authorities` / `## What to look for` sections (§→lens mapping above).
3. Create the five `review-*` dirs + SKILL.md each.
4. Rewrite `deep-code-review/SKILL.md` (supervisor body per outline; frontmatter description rewritten: five lenses, advisory-only, security-delegation language removed, "Use when…" triggers preserved, ≤1024 chars).
5. Delete `references/standards.md` and `assets/subagent-prompt.md` (whole `references/` + `assets/` dirs; git history preserves them). Operational content distributes per the design above: anchor admissibility → each specialist's contract; drop-unanchored-at-synthesis → supervisor; local-instance rule → each specialist's Authorities; master taxonomy / edition splits / Fagan grounding → die with the file (framing, not instruction).
6. Quality gates: `mdformat --check --wrap no --compact-tables` over each touched skill dir (fix, don't fail — rerun until clean); write-a-skill checklist per file (name=slug, description ≤1024 chars with triggers, SKILL.md under 100 lines, no time-sensitive info, references one level deep).
7. Persistence requires explicit user confirmation (live-config caution in the global AGENTS.md); the user reviews the diff and commits (propose-and-review) — never auto-commit, never amend.

## Suggested skills

- **write-a-skill** — authoring conventions for the new/rewritten skills: frontmatter rules, progressive-disclosure stages, the <100-line and mdformat gates.
- **handoff-lifecycle** — if the user asks to digest this handoff later: state machine, INDEX.md bookkeeping, and the digestion exit-gate sequence (waiver question first).

## Revision R2 (2026-12-16, post-R1-on-disk): de-orchestrate specialist files

User direction: specialist reviewer agents don't care how they were called — orchestration details must not leak into the workers. Applied to all five `review-*` files (structure, frozen verbatim blocks, Authorities / What-to-look-for content, and autoinvoke metadata untouched):

- **Description** → `<Area> review — <scope>. Reports anchor-cited, severity-ranked findings (file:line + why + fix) or NONE.` No supervisor reference, no advertising note.
- **Opener** → dropped "One area of the `deep-code-review` supervisor."; paragraphs now begin "This lens is **open + anchored**: …" directly.
- **Report preamble** → "This lens reports; it does not approve. The output has no verdict line and no assumptions section: caveats ride inside `why:`." (was: "— the synthesis produces the single verdict. There is no per-lens verdict …").
- Verified: grep `deep-code-review|supervisor|synthesi|subagent|orchestrat|advertised|by ID` over the five dirs → zero hits; mdformat gates rerun clean; 49–52 lines per file. Supervisor file itself untouched (its whole job is naming the specialists by ID).
