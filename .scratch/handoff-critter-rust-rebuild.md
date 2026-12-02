# Handoff — Critters: 2006 Java sim rebuilt in Rust

- **Date:** 2026-12-01
- **Status:** repo scaffolded at `~/projects/critter` (commit 1 proposed, pending user review); next session = **planning session** (grill over SPEC), then engine build
- **Durable state:** decisions, fidelity contract, architecture, test plan, and phase plan now live in the repo — **`~/projects/critter/critter-core/SPEC.md`** (read this first) + `README.md` + workspace `Cargo.toml`/`Cargo.lock`. This file is session-scoped: state, the roster discrepancy, and context for the planning session.

## What this is

Rebuild the CS2270 "Critters" multi-agent simulation (Stuart Reges, UCSD, ~2006) in Rust: a grid of warring critter species that hop, turn, and eat each other, with a live per-species score. Source of truth: **`/home/jeppson/Downloads/Critter.zip`** — `Critter.java` (interface), `CritterWorld.java` (engine `CritterModel` + Swing UI), 14 critter classes.

## Big picture (canonical text is in the repo SPEC)

Faithful engine core + modern shell. `critter-core` holds the engine — grid (100×50), shuffled-turn loop, sense→decide→act, **fresh-instance infection**, per-species scoring, one engine-owned seeded master RNG — plus all 14 critter species (each a type implementing an object-safe `Critter` trait) and the L1/L2 tests. `critter-tui` holds the `critter` binary: `run` (headless batch → leaderboard) and `tui` (ratatui live grid + leaderboard; keys `a`/`s`/`d`/`f`/`q`). Fidelity contract = SPEC clauses 1–8; the **only** deliberate delta is seedability (the 2006 original was unseeded `Math.random()`).

## Decisions locked (record — canonical text in the repo)

Locked over grill sessions 1–2 (2026-12-01): scope (option B — faithful core, modern shell), roster (all critters in the source), shell (headless CLI + ratatui TUI; web explicitly deferred), repo shape (cargo workspace, user wants to learn scalable-project mechanics), fidelity contract 1–8, test plan L1+L2 (L3 diagnostic-only, not committed), edition 2024 / no MSRV pin, minimal deps (`critter-core`: `rand` only; `critter-tui`: `ratatui`+`crossterm`+`clap` v4), CLI surface (`run`/`tui` subcommands, shared `--seed`/`--width`/`--height`/`--roster`; no `--replay` yet), TUI keys, spec location (`critter-core/SPEC.md`, normative, numbered clauses; tests cite them), quality gates (`cargo fmt`/`clippy`/`test`, `mdformat --wrap no`), and Propose-and-Review commits (agent edits, user reviews diff and commits).

## Roster discrepancy found (2026-12-01) — resolved as "port all 14"

The original lock said **13** critters; the zip actually contains **14** distinct classes. `bsLandmine` and `LandmineBS` are **distinct** (diff-verified: on the fallthrough branch `bsLandmine` returns `EAT`, `LandmineBS` returns invalid `-1` = no-op) — and the 2006 default roster (`CritterWorld.main`) instantiates **`bsLandmine`**. The original handoff counted 13 including `LandmineBS` and missed `bsLandmine`. Resolution (flagged to user, no objection): **port all 14** — the lock's intent was "all critters in the source." Repo SPEC already says 14.

## Progress

- [x] Sessions 1–2 (2026-12-01): grills complete; all decisions locked.
- [x] Scaffold: `~/projects/critter` git repo on `main` — workspace + 2 crate skeletons (compile clean, gates green) + `critter-core/SPEC.md` + `README.md`. **Commit 1 proposed; user to review diff and commit.**
- [ ] **Planning session (next):** user reviews SPEC with an agent; grill over engine design (`World`/`Critter` trait shape, RNG stream topology, species modules); then build.
- [ ] Engine per SPEC clauses 1–8 + L1 tests.
- [ ] Port all 14 critters (stateless first: `RandomWalk`, `Rover`, `Landmine`; stateful last: `BrettShouseBerriesHoney`, `DarrenJeppson`, `CopyOfDarrenJeppson` — they exercise infection-reset hardest).
- [ ] L2 golden replay fixtures.
- [ ] `critter-tui`: `run` subcommand, then `tui` — first playable moment.

## Resuming any session

1. This file + `.scratch/INDEX.md`.
1. `~/projects/critter/critter-core/SPEC.md` — canonical spec, architecture, phases.
1. `git -C ~/projects/critter log` — what actually landed.
1. Original source: `unzip -p ~/Downloads/Critter.zip Critter/<File>.java` (read-only; key engine file is `CritterWorld.java`).

## Skills

- **grill-me** — the planning session.
- **diagnose** — if a ported critter's behavior diverges from the 2006 one (reproduce → minimise → hypothesise → fix → regression-test).
- **handoff-lifecycle / sec-review** — at digestion: the TUI/CLI is "notes turned into things a machine will execute," so run the exit gate or get an explicit waiver (low-risk: local single-user Rust project, no credentials/network surface expected).
