# Standards & Anchors for the Deep Code Review Lenses

This catalog is the "not vibes" warrant for the advisory lenses. An advisory finding is
admissible **only if it engages one of these anchors** or a **named upstream fact**
("the change must mirror `<upstream>`, and here it diverges"). "It looks wrong" is not a
finding; "ISO/IEC 25010 *maintainability — modularity*: this function owns three concerns"
is.

## Runtime delivery (the inlining mechanism)

The subagent **never reads this file.** For each free-form lens, the orchestrator extracts
that lens's `## N.` section (its *Authorities* + *What to look for*) and pastes it **verbatim**
into the subagent's prompt. So the subagent sees only its own lens's anchors — not the other
five — a per-lens extension of "keep the subagent ignorant of the others": cross-lens priming
would pollute the review and break independence. The top matter here (this warrant, *How to
use*, *Process discipline*, *Master taxonomy*) is orchestrator-side context and is **never
inlined**. Verbatim, not paraphrased, keeps this catalog the single source of truth: the
prompt is self-documenting and inspectable, and the anchors can't drift.

## How to use this catalog

- **Authority, not a net.** Unlike `sec-review`'s *closed* checklists (a finding = a fired
  item, nothing else), the advisory lenses here are **free-form**: name the standard and
  show *where* the code violates it. The standard supplies the *warrant* for a finding, not
  a list of things that can go wrong — which is why the long-tail defects a closed net would
  miss (an off-by-empty bug, an unguarded upstream coupling) are catchable here.
- **Two citation forms.** A *standard/authority* (`ISO/IEC 25010 performance efficiency —
  resource utilization`) is general; a *named upstream fact* (`upstream <path> does X; the
  change does Y`) is specific to this change. Both are admissible.
- **Local instance.** When an anchor is language- or repo-specific, defer to the host repo's
  own conventions — its style guide, linter config, `clippy.toml`, `mdformat` gate. Those are
  the local instantiation of the general standard; cite them as such.
- **One anchor per finding.** State the anchor with the finding. A finding with no anchor
  (and no named upstream fact) is dropped from the synthesis, not carried at face value.

## Process discipline (the review method itself)

The *how* of the review is grounded, not the *what*.

- **Fagan inspection.** Fagan, M. E., "Design and code inspections to reduce errors in
  program development," *IBM Systems Journal* 15(3):182–211, 1976. Origin of structured,
  role-based, defect-focused inspection: a review finds *defects against a concern set*, not
  impressions. Our multi-lens decomposition is its generalization — one lens ≈ one inspection
  role.
- **Modern code review (continuous, lightweight).** Badampudi, Unterkalmsteiner & Britto,
  "Modern Code Reviews — A Survey of Literature and Practice," *ACM TOSEM* 2023; and
  McIntosh et al., "An Empirical Study of the Impact of Modern Code Review Practices on
  Productive Software Development," *EMSE* 2016. These establish that review *quality* — not
  volume — drives defect reduction, and that the practice is continuous and scoped. That is
  why a standards-grounded, convergence-counted lens beats a casual read.
- **Bounded scope.** Reviews are more effective on small, reviewable units — the empirical
  basis for decomposing a change into independent lenses and (for a trivial change) collapsing
  to a single reviewer working all of them.
- **Independence → convergence is evidence.** The parallel fan-out is an *organizational*
  choice (independent reviewers converge on real defects), grounded in the inspection
  literature's emphasis on independent reviewers; it is **not** itself a published standard,
  and the skill says so.

## Master taxonomy

- **ISO/IEC/IEC 25010** — *Systems and software Quality Requirements and Evaluation (SQuaRE),
  Product quality model* (2011 ed. and 2023 ed.). The six advisory lenses map onto its
  product-quality characteristics. Note the **edition split**: 2011 listed 8 characteristics
  including *security*; 2023 has 9 — *security* is split out to **ISO/IEC 25023**, *usability*
  becomes *interaction capability*, *portability* becomes *flexibility*. The lenses below are
  the operative subset for a code change.

---

## 1. Correctness

**Authorities.** ISO/IEC 25010 *functional suitability* (completeness, correctness,
appropriateness) + *reliability* (fault tolerance, recoverability); requirements- and
contract-based verification; edge-case / boundary analysis; **differential review**
(comparing the change's behavior against its spec, or against a reference/upstream
implementation, to expose a divergence).

**What to look for.**
- Does the logic match its spec/contract — *every* branch and *every* edge/degenerate case
  (empty, null/none, single-element, overflow, boundary, off-by-one)?
- Is the pass-through / default path **byte-for-byte preserved** when the change is additive?
- Are results exact — no silent rounding, truncation, or loss of precision?
- Is there an upstream/spec the change must mirror, and does it match **byte-for-byte**
  (differential review)?
- Is completeness claimed while a case is silently missing?

## 2. Code quality / idiom

**Authorities.** The host language's style guide + linter — the local instance (for Rust,
`rustfmt` + `clippy` + the repo's `clippy.toml`); Fowler, *Refactoring: Improving the Design
of Existing Code* (Addison-Wesley, 1999; 2nd ed. 2018); ISO/IEC 25010 *maintainability*
(readability, modularity).

**What to look for.**
- Idiomatic use of the language and its stdlib — no reinvented stdlib, no needless `unwrap`/
  `expect`, no needless clones or allocations.
- One responsibility per function; no god-function; names that say what the code does.
- No excessive redirection, needless wrappers, or dead branches.
- Consistency with the surrounding code — *the local convention is the standard here.*
- Error handling is explicit and idiomatic — no swallowed errors, no error-masking `?`.

## 3. Maintainability

**Authorities.** ISO/IEC 25010 *maintainability* (modularity, analyzability, modifiability,
reusability); Parnas, "On the Criteria to Be Used in Decomposing Systems into Modules,"
*CACM* 15(12):1053–1058, 1972 — *information hiding*: a module's interface reveals as little
as possible; the **technical-debt** framing, Cunningham (c. 1992); complexity — McCabe,
"A Complexity Measure," *IEEE TSE* 2:308–320, 1976 (cyclomatic), and **cognitive complexity**
(popularized by SonarQube / SonarSource); coupling / cohesion — high cohesion, low coupling
is the target (e.g. the object-oriented metric families of Chidamber & Kemerer, *TSE* 1994).

**What to look for.**
- Are concerns isolated, or is one unit doing several things?
- Is coupling to an external/upstream system **documented at the decision site** — a comment
  at the boundary that says *why* this shape, and *what breaks* if upstream changes?
- Is there a **deletion / cleanup trigger**? If a guard or branch is "for now," name its exit.
- **Single source of truth** — is the same fact or derivation duplicated? (A duplication is a
  future divergence bug.)
- **"Code is documentation"** — do the names and structure explain intent, or must the reader
  re-derive it?
- **Complexity regression** — did the change raise the cyclomatic / cognitive complexity of a
  path?

## 4. Testing

**Authorities.** ISO/IEC/IEEE 29119 (*Software Testing*); **mutation testing** — introduce a
fault and ask whether the suite catches it; a suite that passes but *wouldn't* catch a
near-miss is not guarding the failure mode (Petrović et al., "Does mutation testing improve
testing practices?", 2021); **coverage** (line / branch, and specifically *edge /
degenerate-case* coverage); the review question: does a test pin the *exact* bug a near-miss
would introduce?

**What to look for.**
- Does the suite guard the **failure mode** — the bug that would *silently return success* —
  not just the happy path?
- Are edge / degenerate cases pinned (empty input, single element, overflow, the boundary the
  code checks)?
- Is there a **dead / untested branch** — a result-side path the suite never exercises?
- **Coverage gaps** — new code with no test; changed logic guarded only by the old test.
- **Mutation lens** — delete or flip the new assertion: does *anything* fail? If not, the test
  is decoration.

## 5. Security / guardrails / fidelity → delegate to `sec-review`

**Not re-derived here.** This lens *is* the `sec-review` gate. Its anchors are authoritative
and **closed**: **CWE**, **OWASP Top 10** + **OWASP Agentic AI Top 10** (the `ASIxx` IDs),
**OWASP AISVS**, **NIST SSDF (SP 800-218)**, **MITRE ATLAS**. The operational detail lives in
the `sec-review-*` area skills — `se` (credentials & secrets), `ne` (network / external
surface), `cp` (code-unsafe patterns), `so` (supply-chain / ops). Load that machinery for
this lens; **do not paraphrase or re-cite its anchors** — single source of truth.

**Fidelity** (does the implementation match the locked design / spec?) is a correctness-
adjacent question, treated *here* under the guardrail concern **only when** the mismatch is a
*guardrail violation* — a dropped invariant the design said must hold.

This is the **only** lens that can escalate: Critical → `ESCALATE` → stop the affected work.

## 6. Performance

**Authorities.** ISO/IEC 25010 *performance efficiency* (time behaviour, resource utilization,
capacity); **profile-first** discipline — measure before optimizing (Knuth, "Structured
Programming with Go To Statements," *CACM* 1980: "premature optimization is the root of all
evil" warns against *unmeasured* optimization; the mirror discipline is *measure the hot
path*); asymptotic complexity (Big-O) regressions.

**What to look for.**
- **Hot-path cost** — allocations, re-serialization, needless work, per-item work that should
  be batched.
- **Async / completion discipline** — does the change add an unnecessary await, block, or
  unbounded wait on the hot path?
- **Complexity regression** — did the change turn O(n) into O(n²), add a log factor, or add a
  second pass?
- **Memory / resource lifetime** — leaks, unbounded growth, retained references.
- A **new dependency or heavier code path** on the hot path (e.g. a JSON round-trip in the
  provider path) with no justification.
- When the change is tiny (a decorator, a small refactor), this lens likely returns **NONE** —
  say so; do not invent a cost.
