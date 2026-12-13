# Handoff — dangling-reference review of the docs cleanup (uncommitted edits)

**Status:** active (user direction 2026-12-13) · **Date:** 2026-12-13 · **Repo:** local-llm

## What this is

Review the uncommitted docs-cleanup edits (18 files, ~26 insertions / ~1569 deletions — the cleanup removed ephemeral/historical resources: benchmarks, the server-method-decision research, the `llm-server` directory, vllm docs, benchmark scripts) and produce a list of dangling references for the user to review. The user wants to discuss fixes **one section at a time**, approving each before it is applied. Nothing is committed yet — all changes live in the working tree.

**State:** the 6-section report is produced; **sections 1–3 are fixed** (user approved each with "a" = Option A). **Sections 4–6 + the adjacent observations are still open.**

## The report — 6 sections, location + status

### 1. Links to deleted files (surviving files) — ✅ fixed

- `machine/ultravision/README.md:163` → `server-method-decision.md` (deleted). The cleanup edit removed the `benchmarks.md` line from "Detailed documentation" but left the `server-method-decision.md` line right below it; both files were deleted.
- **Decision:** delete the line (Option A). **Applied** — the line is gone; the remaining three lines (splash-server-workflow, ollama, splash-recipe/research-brief) all resolve.

### 2. References to deleted README sections — ✅ fixed (Option A)

The README lost `## Testing/Verification`, `## Troubleshooting`, `## Tech Stack`, the endpoint list, and the ASCII service diagram. Five references:

- `AGENTS.md:7` — "`README.md` — stack overview, **endpoints**, and **Testing/Verification**" → **reworded** to "stack overview and service management." **Applied.**
- `AGENTS.md:29` — "verify after editing (README **Testing/Verification**)" → **reworded** to "see Quality gates below." **Applied.**
- `AGENTS.md:47` — "verified **per README Testing/Verification** (`podman-compose ps`, service endpoints)" → **citation dropped**, commands inlined. **Applied.**
- `docs/infinity-agent-user.md:156` — "this repo's README → **Testing/Verification**" → **re-pointed** at `docs/README.md`'s Stack components table. **Applied.**
- `.scratch/handoff-otel-telemetry.md:16` — "verify per README **Testing/Verification**" → **left as-is** (disposable, historical record).

Note: the Troubleshooting content wasn't lost — it was moved into `docs/ollama.md` (§ Troubleshooting, new in this diff). But no reference ever pointed at the README's Troubleshooting section, so nothing breaks there. The **Testing/Verification content has no surviving home** — deleted from the README, not moved anywhere.

### 3. Broken link introduced by the content move — ✅ fixed

- `docs/ollama.md:60` — the relocated Troubleshooting item said "full triage in [`docs/ollama.md`](./docs/ollama.md) § Gotchas." Correct when the text lived in the root README, but **from inside `docs/ollama.md` the relative path resolves to `docs/docs/ollama.md`, which doesn't exist.**
- **Decision:** replace with plain text "§ Gotchas below" (the § Gotchas target at line 63 is fine; only the link path was wrong). **Applied.**

### 4. References to deleted files inside `.scratch/` handoffs (disposable — FYI) — ⏳ open

- `.scratch/handoff-thinking-loop-diagnosis.md:80` → `machine/ultravision/server-method-decision.md` (deleted).
- `.scratch/handoff-image-gen-plan.md:60` → "**Future (llm-server):** … no machine directory yet" — `machine/llm-server/` existed and is now deleted; the whole "llm-server" machine concept is gone.
- These are disposable handoffs; the user may want to leave them, update them, or digest them.

### 5. Stale description (soft dangling) — ⏳ open

- `docs/splash-server-workflow.md:245` — describes `machine/ultravision/README.md` as containing "hardware specs, live stack, and **benchmark results**." The benchmark-results line was removed from that README in this diff. The link target still exists; only the description is stale.

### 6. Pre-existing breakage exposed by the re-survey (not caused by this edit) — ⏳ open

- `machine/README.md:8` — `[jepppair/](./jepppair/)` — the directory is `machine/jeppair/` (typo, triple-p). The root README (`README.md:20`) spells it correctly, so the two inventories now disagree.

## Adjacent observations (not dangling refs — visible in the diff)

- **Contradiction:** new `README.md:18` calls ultravision the "primary LLM inferencing server," while `AGENTS.md:34`, `machine/README.md:7`, `machine/dj7900/README.md:1`, and `docs/ollama.md:3` all still call dj7900 the "primary LLM host." The inventory now disagrees with itself — the user needs to adjudicate which is right.
- **Sentence truncations from the edits:** `opencode/AGENTS.md:5` ends "…topology, isolation model, and standing rules." — the `docs/opencode-container.md` path was stripped, leaving the sentence without its referent. `README.md:34` reads "Not internet-reachable remote access via WireGuard — see § Trust boundary" — words appear dropped ("Not internet-reachable **;** remote access…") and there's a double space before "§".

## Checked and clean (no dangling references found)

- The deleted files themselves (`docs/vllm.md`, `bin/llm-bench.py`, `machine/llm-server/token-burn-calculator.py`, `.scratch/run-benchmarks.sh`, `opencode/skills/llm-bench/`) — zero surviving references (searched by name, basename, and path).
- `docs/README.md` — the `vllm.md` line was removed cleanly; all remaining table links resolve.
- `nginx-local/README.md` § Trust boundary / § TLS Certificate Renewal — both sections exist; references to them (README, `docs/openwebui.md:101`, `network/network.md:32`) resolve.
- `AGENTS.md` historical mentions of `bin/renew-tls.sh` — explicitly marked "retired 2026-11-30"; accurate, not dangling.
- `.scratch/INDEX.md` — all five handoff files it lists exist.
- All `*.service` symlinks, `network/client-connectivity.md`, `docs/opencode-container.md`, `docs/prompts/`, `telemetry/` — resolve.

## Constraints & decisions (carry forward)

- **Commit policy (propose-and-review):** the agent makes targeted edits, then yields. The user reviews the `diff` and executes the commit. When yielding, present two copy-pasteable blocks: the commit message alone first, then the full command (`git add <touched paths> && git commit -m "<message>"`) — short message matching the repo's recent commit style (`lint`, `thinking loop diagnosis`, `handoff: …`).
- **Nothing is committed:** the cleanup edits + the section 1–3 fixes all live in the working tree (18 files changed). The user has not committed yet.
- **The user is driving the pace:** "one section at a time" — discuss each section, present the fix options, apply only after approval. The user has consistently chosen Option A ("drop the citation" over "relocate the content"), consistent with the cleanup intent (remove ephemeral resources).
- **Repo authority:** this repo's `AGENTS.md` governs; it wins over the user-wide `opencode/AGENTS.md`.

## Suggested skills for the next agent

- **handoff** — keep this fresh across phases; update before every decision commit.
- **handoff-lifecycle** — when digesting (deleting) these handoffs; manages the new/active/pending-digestion states and INDEX.md bookkeeping.
- **sec-review** — the exit gate at digestion (default, waivable by the user).
- **grill-me** — if the user wants to stress-test the remaining decisions (e.g., the "primary LLM host" contradiction, or which content should survive the cleanup).
