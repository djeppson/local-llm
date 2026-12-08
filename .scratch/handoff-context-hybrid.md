# Handoff — context hygiene / hybrid pattern

**Goal:** Context-economy work on the agent instruction stack, directed by the user. Origin: a 2026-12-08 critique session run in the `ia` repo grilled the instruction stack (system prompt vs repo-local rules) one observation at a time via grill-me; the user then moved the session here, so **this handoff is that critique landing in local-llm — every decision below is user-confirmed, not agent-invented.** The immediate work is the **hybrid pattern** the user approved for the AWS posture baseline (ambient guardrail stub in the user-wide `opencode/AGENTS.md` + on-demand skill body), and the user's broader idea that the pattern "could be applied to more areas of the context" (scope unset — grill first).

**State:** Q3 dedupe edits are done but **uncommitted** (`opencode/opencode.json`, `opencode/README.md`; commit block handed to the user in the grill session). Q4 decided: hybrid. Next: user commits Q3 → implement the hybrid → grill pattern expansion.

## Decisions (user-confirmed, 2026-12-08 grill)

1. **Q3 — instructions double-load: resolved (edits done, commit pending).** The redundant `AGENTS.md` entry was dropped from the `instructions` array: OpenCode auto-loads the config directory's `AGENTS.md` as the global instructions file (verified against the V2 docs, https://opencode.ai/docs/instructions), so the explicit entry was double-loading one file (~10KB duplicated per session). `CONTEXT.md` **keeps** its entry — non-`AGENTS.md` files have no discovery mechanism, so the instructions array is its only wiring. `opencode/README.md` was corrected and a Provenance entry added recording the supersession **by explicit user direction** (the file's own precedent pattern).
1. **Q4 — AWS posture baseline: hybrid approved.** The user-wide `opencode/AGENTS.md` keeps a **2–3 line ambient stub** (hard guardrails only: agent channel is the `ai-agent` profile only; human profiles require prior user approval; AWS work → load the skill before any `aws` CLI use). The **body** (account map, credential management/SSO expiry, organizational authority, human-applies/agent-verifies) moves to a new `aws-posture` skill in `opencode/skills/`. Rationale: guardrails must be ambient and unconditional — a pure move-to-skill makes guardrail presence depend on task recognition, the wrong direction for safety posture. Ambient cost drops ~2KB → ~150 bytes + the skill-registry listing.
1. **Pattern expansion: direction set, scope unset.** The user sees the hybrid pattern applying to "more areas of the context." Do **not** expand scope unilaterally — grill the user (one question at a time) on which areas before implementing anything beyond the AWS piece.

## Verified facts (do not re-derive)

- **Single files, not copies:** `opencode/AGENTS.md` ≡ `~/.config/opencode/AGENTS.md` (one inode; symlink/bind per `docs/opencode-container.md`), same for `opencode.json`. Drift between "copies" is structurally impossible.
- **V2 semantics:** config-dir `AGENTS.md` auto-loads as global instructions; `instructions` array is additive ("alongside discovered AGENTS.md files"); config hot-reloads live without restart.
- **Gates:** `mdformat --wrap no --compact-tables` now aligned user-wide + ia (ia commit `fb79427`); local-llm README verified gate-clean. This repo's gates: repo `AGENTS.md` (no build/test; markdown + yamllint + live-config verification).
- **Precedence:** repo-root `local-llm/AGENTS.md` governs work here and wins over the global file for this repo; its live-redirect map (line 22) governs `opencode/` edits: live into **every session of every repo on this machine**, user confirmation required before persisting.
- Topology/troubleshooting baseline: `docs/opencode-container.md` — check it before re-deriving.

## Out of scope here (recorded so nothing is lost)

- **ia-repo items** from the same critique, still to be grilled in an ia session: Q5 (one-line note in ia `AGENTS.md` re inherited machinery) and Q6 (`IA_RUNTIME_LOG` doc drift + `default_prompt.md` provenance note — user already approved normalizing that file).
- ia `.scratch/crate-split.md` is **pending-digestion** (its sec-review exit gate runs at digestion — user-triggered).
- Pre-existing `new` handoffs in this index (image-gen, otel-telemetry): untouched by this work.

## Suggested next phases (small, targeted)

1. User commits the Q3 edits (propose-and-review; block already presented once — re-present if needed).
1. Implement the hybrid: create the `aws-posture` skill (write-a-skill standard), move the body, replace the AWS section of user-wide `opencode/AGENTS.md` with the stub. **Raise the AGENTS.md edit with the user before persisting** (hot-reload caution).
1. Grill the pattern expansion (which areas of context), one question at a time.
1. Digestion of this handoff runs the sec-review exit gate (default, waivable by user).

## Suggested skills

- **write-a-skill** — authoring the `aws-posture` skill (frontmatter, progressive disclosure, structure).
- **grill-me** — scoping the pattern expansion; one question at a time.
- **handoff-lifecycle** — state/INDEX bookkeeping; digestion sequencing.
- **sec-review** — digestion exit gate over remaining artifacts.
