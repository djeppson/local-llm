---
name: review-quality
description: Code quality / idiom area of the deep-code-review supervisor — idiomatic, well-structured code with single responsibility, no excessive redirection, and explicit error handling. Loaded by ID from deep-code-review; deliberately not advertised on its own.
metadata:
  opencode/autoinvoke: false
---

One area of the `deep-code-review` supervisor. This lens is **open + anchored**: the standard supplies the warrant, not a closed net — an admissible finding engages a published anchor or a named upstream fact ("the change must mirror `<upstream>`, and here it diverges"); "it looks wrong" is not a finding.

## Authorities

- The host language's style guide + linter — the local instance (for Rust, `rustfmt` + `clippy` + the repo's `clippy.toml`).
- Fowler, *Refactoring: Improving the Design of Existing Code* (Addison-Wesley, 1999; 2nd ed. 2018).
- ISO/IEC 25010 *maintainability* (readability, modularity).
- **Local instance:** when an anchor is language- or repo-specific, defer to the host repo's own conventions — its style guide, linter config, formatting gate. Those are the local instantiation of the general standard; cite them as such.

## What to look for

- Idiomatic use of the language and its stdlib — no reinvented stdlib, no needless `unwrap`/`expect`, no needless clones or allocations.
- One responsibility per function; no god-function; names that say what the code does.
- No excessive redirection, needless wrappers, or dead branches.
- Consistency with the surrounding code — *the local convention is the standard here.*
- Error handling is explicit and idiomatic — no swallowed errors, no error-masking `?`.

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
