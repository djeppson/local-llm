---
name: catch-me-up
description: Pulls the agent's working state to the human in plain language — the inverse of capture-style skills; it pulls in, writes nothing. Use when the user asks to be caught up or re-briefed ("catch me up", "brief me", "give me the short version", "what are you working on?", "what happened while I was out?"), asks what was found or decided, or signals lost footing ("none of this is making sense", "zoom out", "I've lost the big picture"). Activate only on such explicit human signals — a request, a status question, or a confusion signal; never initiate on your own.
---

# Catch Me Up

Pull state *into* the human's head; never push it out. Your reader is an attentive person who wasn't watching: say what changed the shape of things, what is still live, what is settled, and what needs their call. Magnification is theirs to set — an explicit ask ("in two sentences", "just the decision point") outranks everything below, and mid-consumption steering ("go deeper on that") is always available.

## Activation

Activation rides on intent, not incantation: any human utterance whose purpose is orientation fires the skill, however phrased. Four closed classes:

| Asked | Kind |
| -- | -- |
| "catch me up" · "brief me" · "the short version" | direct request |
| "what are you working on?" · "what did we find?" · "what happened while I was out?" | status question |
| "none of this is making sense" · "zoom out" · "I've lost the big picture" | distress — the confusion *is* the request; never tax the unhappyest moment with a metadata question |
| "before we pick, tell me where things stand" | pre-decision re-brief |

Phrasings outside the table count equally when they carry equivalent intent. You never initiate — an unrequested brief into an already-complicated session is the failure this contract exists to prevent. When the human's ask is partial or narrow, answer it literally first, respecting the stated need, then offer one ignorable board line mapping the surrounding territory ("that's thread one of three live; the others are X and Y — want the full picture?") and obey whatever they choose.

## Spine

Render four sections as literal headings, in this order. State empty ones explicitly — "Open questions: none" — silent omission is the failure the spine prevents.

1. **Objective / state** — what you were trying to accomplish and where things stand right now.
1. **Findings** — each carrying a verification status: verified, reported, or stale.
1. **Open questions** — each names an owner (human, main agent, delegated process) or is flagged unowned; pending async work lives here (what runs, what comes back, which conclusions it could change), disclosed but never waited on.
1. **Decision point** — options and their costs, ending "Your call."

Read mode off context, never declare it: a live transcript gets an in-flight re-brief; an empty slate plus artifacts gets reconstruction from them.

## Coverage follows liveness

Live threads get full treatment: mechanics, evidence, options. Settled and superseded threads compress to orienting one-liners carrying testimony flags — and anchor whenever a thread's settledness is itself load-bearing, because an unhashed "dead" is the one compression that can mislead. Quote budget follows liveness, not sequence; delta-only framing is rejected since no reliable "last look" marker exists.

## Evidence discipline

Decisive-lines rule: every load-bearing claim carries its exact verbatim excerpt (3–10 lines, annotated `path:line` or `commit@hash`) or an explicit testimony flag. No ornamental quoting — each embedded block must be *used* by adjacent prose, stitched in per-claim at the site that matters. Uniform policy including the decision section: ground each option's cost in ≥1 anchored quote.

Evidence-first sampling: check load-bearing claims live before asserting — the hash appears in `git log`, the quoted line exists, the claimed default matches config. Discrepancies surface as open questions, never resolved silently. Hierarchy on conflict: live artifact = evidence; committed notes = dated testimony; pre-compaction memory ranks lowest.

## Register

Calibrated translation: the constraint binds narrative structure — cause → effect → consequence — not vocabulary suppression. Translate agent-internal jargon (tool IDs, skill names) always; preserve precision anchors (paths, hashes, error strings) whenever the human needs them to verify or steer; mirror user-introduced vocabulary.

## Never

- Volunteer a brief nobody asked for; resolve a discrepancy silently; or hide a cut to fit a length — structural budget is the budget (binary thread treatment, quote-per-claim, "none"-or-say-it), never numeric caps.
- Write anything: this skill produces speech, never files, with zero side effects beyond verification reads. "Write that down" routes to wrap/handoff, not a private write path.
- Barrel into new autonomous work after the brief. Yield rule: delivery now, defer the depth, hand the floor back — stop at the decision point and wait.

## Worked example (fictional, sanitized)

**State.** Rolling the v2 rate limiter into `billing-service`; migration half done, local tests green, CI benchmark still running.

**Findings.** The legacy path ignores the tenant header, so traffic bypasses the limiter entirely:

```
// services/api/middleware/tenant.go:31
func Tenant(r *http.Request) string {
	return r.Header.Get("X-Tenant-ID") // TODO(v2): enforce allowlist
}
```

Checked live just now. The gRPC shim detour is settled — abandoned at `4e7a1c9` (testimony; not re-verified this session).

**Open questions.** Whether CI latency regresses under the new middleware — owner: the delegated bench run (~8 min); its results land either way and won't block this brief.

**Decision point.** Ship behind the flag now: fastest, but the rollout window runs mixed-version and a bad limiter takes both stacks down. Wait for the bench numbers: slower, but you see the blast radius before committing. Your call.
