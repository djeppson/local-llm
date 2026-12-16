---
name: deep-code-review-quality
description: Code quality / idiom lens of the deep-code-review orchestrator — one independent reader per lens, each loading its own skill by ID. Checks idiomatic stdlib use, single-responsibility functions, no needless redirection/wrappers/dead branches, consistency with surrounding code, and explicit idiomatic error handling. Grounded in the host language's style guide + linter (Fowler Refactoring; ISO/IEC 25010 maintainability/readability). Loaded by deep-code-review's fan-out; load by ID only. Use when fanning out the quality lens, or when the user names it directly.
metadata:
  opencode/autoinvoke: false
---

One lens of the `deep-code-review` orchestrator — one independent reader per lens, each loading its own skill by ID and seeing only its own authorities. **Finding discipline:** a finding is admissible only if it engages a warrant — a *published anchor* (the Authorities below or a named one), a *named upstream fact* ("upstream `<path>` does X; the change does Y"), or the *repo's codified rules* — and cites one anchor per finding; for a language- or repo-specific standard, defer to the host repo's own conventions (style guide, linter, `clippy.toml`, `mdformat` gate). "It looks wrong" / "I'd write it differently" is not a finding. Tag any must-reach-the-user finding `Critical` — the orchestrator guarantees (best-effort) it reaches the user.

## Authorities

The host language's style guide + linter — the local instance (for Rust, `rustfmt` + `clippy` + the repo's `clippy.toml`); Fowler, *Refactoring: Improving the Design of Existing Code* (Addison-Wesley, 1999; 2nd ed. 2018); ISO/IEC 25010 *maintainability* (readability, modularity).

## What to look for

- Idiomatic use of the language and its stdlib — no reinvented stdlib, no needless `unwrap`/`expect`, no needless clones or allocations.
- One responsibility per function; no god-function; names that say what the code does.
- No excessive redirection, needless wrappers, or dead branches.
- Consistency with the surrounding code — *the local convention is the standard here.*
- Error handling is explicit and idiomatic — no swallowed errors, no error-masking `?`.
