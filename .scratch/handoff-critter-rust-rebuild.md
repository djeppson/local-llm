# Handoff — Critters: 2006 Java sim rebuilt in Rust

- **Date:** 2026-12-01
- **Status:** decisions locked; implementation not started (no repo yet)
- **Grill session:** `grill-me` — all major branches resolved (Q1–Q6 below)

## What this is

Rebuild the CS2270 "Critters" multi-agent simulation (Stuart Reges, UCSD, ~2000–2006) in Rust. Source of truth is the original zip: **`/home/jeppson/Downloads/Critter.zip`** (48 files). Key contents:

- `Critter.java` — the interface: `getChar()`, `getName()`, `getColor()`, `getMove(front, back, right, left) -> HOP|LEFT|RIGHT|EAT`; constants `WALL/EMPTY/SAME/OTHER`.
- `CritterWorld.java` — contains `main`, `CritterModel` (grid, shuffle-order turns, eating/infection, rankings — the engine), `CritterPanel` + `LeaderBoard` + `CritterFrame` (Swing UI). No separate `CritterModel.java` file.
- 13 critter classes (all to be ported): `RandomWalk`, `Rover`, `AgressiveRover`, `Walleye`, `Landmine`, `LandmineBS`, `KillerRabbit`, `AdvTracker`, `TrackingRover`, `bsRover`, `BrettShouseBerriesHoney`, `DarrenJeppson`, `CopyOfDarrenJeppson` (a.k.a. **"AlterEgo"** — distinct variant: `randomTurn=6`, char `'A'`, name "AlterEgo").
- Critters are **stateful** (per-instance `energy`, `age`, `moves` counters) and use unseeded `Math.random()` inside `getMove`.

## Locked decisions (user-confirmed)

| # | Decision |
|---|---|
| 1 | **Scope: option B** — faithful engine core, modernized shell. Not a 1:1 port, not a re-imagining. |
| 2 | **Roster: all 13** critters ported, state included. |
| 3 | **Shell: headless CLI (first-class) + ratatui TUI.** Web explicitly deferred ("maybe-later") — chosen on time-to-playable + no new network surface. |
| 4 | **Repo: new repo `critter` at `~/projects/critter`**, cargo **workspace** (user wants to learn scalable-project mechanics): `critter-core` (engine + critters + tests), `critter-tui` (front-end). `critter-web` only if/when it happens. |
| 5 | **Fidelity contract 1–8** (below) — user: "I like the contract and don't want to add new features." Energy is *not* an engine concept; it exists only inside individual critters (invented by `DarrenJeppson` in 2006). |
| 6 | **Test plan: L1 + L2** (below). L3 (Java diff via JRE) is a diagnostic-only option, not committed. |

### Fidelity contract (the "faithful core" spec)

1. **Grid & spawn** — 100×50 grid; critters spawn at random free cells, random initial facing.
2. **Turn order** — every turn, *all* critters are shuffled and act in that order (a real rule, a fidelity point).
3. **Neighbor sense** — front/back/right/left reported as `WALL` / `EMPTY` / `SAME` / `OTHER`; `SAME` = same species.
4. **HOP** — forward, only if forward cell empty; otherwise the move is ignored.
5. **EAT** — only if forward is `OTHER`; victim's cell is **infected** with a **fresh instance of the eater's species with brand-new instance state** (counters/energy reset — this is load-bearing for `BrettShouseBerriesHoney`, `DarrenJeppson`).
6. **Subtle ordering rule** — a critter infected *earlier in the same turn* has its later shuffle slot **skipped** (explicit comment exists in the 2006 Java; preserve it).
7. **Scoring** — per-species score, init = spawn count, +1 on infect, −1 on being infected; leaderboard sorted each turn.
8. **Deliberate delta: seedability** — original is not reproducible (`Math.random()`); the Rust engine takes a seed, per-critter RNG streams, single-threaded, fully deterministic. This is the *only* intentional non-faithfulness.

### Test plan

- **L1 — `critter-core` unit tests:** movement rules (HOP blocked by wall/occupant; LEFT/RIGHT), EAT/infection (assert **fresh** instance state, not copied), rule-6 skip, scoring, and every-turn invariants: total critter count constant, score sum constant, nothing off-grid.
- **L2 — golden replay tests:** fixed seed + fixed roster, N turns, snapshot grid + leaderboard at checkpoints; commit as fixtures. Doubles as future `--replay` feature.
- **L3 — (optional, diagnostic only)** patch 2006 Java with seeded RNG, run both engines at same seed, assert cell-by-cell. Requires JRE + touching the 2006 source. Only if something looks off.

## Still open (next session — quick grill)

- Rust edition / MSRV (recommend current stable; no special MSRV).
- Dependencies: `ratatui` + `crossterm` (TUI), `clap` (CLI), `rand` (RNG) — confirm with user; keep `critter-core` dependency-light (only `rand` + `thiserror`?).
- CLI flag surface: at minimum `--seed`, `--turns`, roster selection, grid size defaulting to 100×50.
- TUI control scheme (start/stop/step/speed keys — mirror the 2006 start/stop/step/speed-slider semantics).
- Where the contract lives in the new repo: propose `critter-core/SPEC.md` (or `docs/fidelity.md`) as the normative spec that tests reference.
- Quality gates per global AGENTS.md: `cargo fmt`, `cargo clippy` (no new warnings), `cargo test`; `mdformat --wrap no` for Markdown.
- Repo init: fresh git repo on `main`, no history; commit in small reviewable chunks (Propose-and-Review policy applies — user commits).

## Suggested skills for the next agent

- **handoff-lifecycle** — state bookkeeping; this handoff is `new` in `INDEX.md`; on digestion the sec-review exit gate applies (low-risk: local single-user Rust project, no credentials/network surface expected — but the *TUI/CLI* is "notes turned into things a machine will execute," so run the gate or get an explicit waiver).
- **grill-me** — for the open questions above (one question at a time).
- **diagnose** — if a ported critter's behavior diverges from the 2006 one during porting (reproduce → minimise → hypothesise → fix → regression-test).
- **sec-review** — only at digestion; advisory baseline expected.

## Suggested next-session sequence

1. Quick grill: open questions (edition, deps, CLI flags, TUI controls, SPEC location).
2. Scaffold workspace at `~/projects/critter` (git init, `Cargo.toml` workspace, `critter-core`, `critter-tui`), write `SPEC.md` from the contract above.
3. Implement engine per contract 1–8 in `critter-core` with L1 tests as it goes.
4. Port critters one at a time (start with stateless `Rover`, `RandomWalk`, `Landmine`; end with `BrettShouseBerriesHoney` / `DarrenJeppson` / `AlterEgo` which exercise infection-reset semantics hardest).
5. Golden replay fixtures (L2) once all 13 are in.
6. TUI shell in `critter-tui` — first "playing" moment.

## Reference

- Original: `/home/jeppson/Downloads/Critter.zip` (read via `unzip -p <zip> Critter/<File>.java`).
- Resuming any session: check `.scratch/INDEX.md` first (per repo rules).
