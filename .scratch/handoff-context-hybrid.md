# Handoff — context hygiene / hybrid pattern

**Goal:** Context-economy work on the agent instruction stack, directed by the user. Origin: a 2026-12-08 critique session run in the `ia` repo grilled the instruction stack (system prompt vs repo-local rules) one observation at a time via grill-me; the user then moved the session here, so **this handoff is that critique landing in local-llm — every decision below is user-confirmed, not agent-invented.** The immediate work is the **hybrid pattern** the user approved for the AWS posture baseline (ambient guardrail stub in the user-wide `opencode/AGENTS.md` + on-demand skill body), and the user's broader idea that the pattern "could be applied to more areas of the context" — **scope now set (2026-12-08 session 2): user-wide AGENTS.md bodies + skill registry hygiene; area details unset — grill first.**

**State:** Q3 dedupe committed (`81b862b`). Q4 hybrid **implemented, uncommitted**: `opencode/skills/aws-posture/SKILL.md` created (body: account map, guardrails, credential management; account IDs deliberately kept out of prose per user preference — resolve at runtime), `opencode/AGENTS.md` AWS section reduced to a 1-line ambient stub (OpenCode Continuity bullet kept — not AWS content). Hot-reload verified live. Expansion **scope set** (decisions 4–5): user-wide AGENTS.md bodies + skill registry hygiene; area details unset. New finding: mdformat destroys SKILL.md frontmatter (see verified facts; recorded in write-a-skill). Next: user commits hybrid → grill the two in-scope areas → digest.

## Decisions (user-confirmed, 2026-12-08 grill)

1. **Q3 — instructions double-load: resolved (edits done, commit pending).** The redundant `AGENTS.md` entry was dropped from the `instructions` array: OpenCode auto-loads the config directory's `AGENTS.md` as the global instructions file (verified against the V2 docs, https://opencode.ai/docs/instructions), so the explicit entry was double-loading one file (~10KB duplicated per session). `CONTEXT.md` **keeps** its entry — non-`AGENTS.md` files have no discovery mechanism, so the instructions array is its only wiring. `opencode/README.md` was corrected and a Provenance entry added recording the supersession **by explicit user direction** (the file's own precedent pattern).
1. **Q4 — AWS posture baseline: hybrid approved.** The user-wide `opencode/AGENTS.md` keeps a **2–3 line ambient stub** (hard guardrails only: agent channel is the `ai-agent` profile only; human profiles require prior user approval; AWS work → load the skill before any `aws` CLI use). The **body** (account map, credential management/SSO expiry, organizational authority, human-applies/agent-verifies) moves to a new `aws-posture` skill in `opencode/skills/`. Rationale: guardrails must be ambient and unconditional — a pure move-to-skill makes guardrail presence depend on task recognition, the wrong direction for safety posture. Ambient cost drops ~2KB → ~150 bytes + the skill-registry listing.
1. **Pattern expansion: direction set (session 1), scope set (session 2).** Session 1: the user sees the hybrid pattern applying to "more areas of the context"; do **not** expand unilaterally. Session 2 grill (goals question: user answered "basically all of the above" — safety cut line + token economy + legibility all apply): **scope = (a) user-wide `opencode/AGENTS.md` body-shaped sections** (candidates: quality-gate detail, design principles/DI, prose-shape mechanics — guardrail-shaped sections stay ambient) **+ (b) skill registry hygiene** (14 descriptions ≈ 4 KB always-injected; tighten wording, the five `sec-review-*` routers, consider `autoinvoke: false` for load-by-ID-only skills). Other repos' local AGENTS.md: **not selected** (deferred). Area-level details unset — grill before implementing.
1. **Account IDs stay out of prose docs (user preference, 2026-12-08).** AWS account numbers are "not _really_ secrets," but the user prefers limiting their use in documentation — a hardcoded ID is a reference easily missed or staled by later changes. Applied: `aws-posture` skill records the preference at the decision site and resolves IDs at runtime (`aws sts get-caller-identity`). Open: `security/README.md` prose references (lines 9, 11) and functional ARNs in `security/*.json` — user has not decided on those; raise at digestion or in a follow-up.
1. **Grill UX note:** the multi-select question UI did not work correctly for the user (session 2) — ask grill questions as single-select or plain prose.

## Verified facts (do not re-derive)

- **Single files, not copies:** `opencode/AGENTS.md` ≡ `~/.config/opencode/AGENTS.md` (one inode; symlink/bind per `docs/opencode-container.md`), same for `opencode.json`. Drift between "copies" is structurally impossible.
- **V2 semantics:** config-dir `AGENTS.md` auto-loads as global instructions; `instructions` array is additive ("alongside discovered AGENTS.md files"); config hot-reloads live without restart.
- **Gates:** `mdformat --wrap no --compact-tables` now aligned user-wide + ia (ia commit `fb79427`); local-llm README verified gate-clean. This repo's gates: repo `AGENTS.md` (no build/test; markdown + yamllint + live-config verification).
- **mdformat destroys SKILL.md frontmatter (verified 2026-12-08):** plain mdformat 1.0.0 (+gfm, no `mdformat-frontmatter` plugin) parses the `---` fence as markdown (thematic break + setext heading) and rewrites frontmatter into `___…` + `## name: … description: …`. Hit on `aws-posture/SKILL.md` (restored); reproduced on a copy of `diagnose/SKILL.md`. Recorded in write-a-skill. Open: repo `AGENTS.md` quality-gates wording should carve SKILL.md out of the mdformat gate (user decision).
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
