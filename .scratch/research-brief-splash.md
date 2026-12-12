# Research brief: Splash recipe for Qwen4-35B-A3B on ultravision

You are a dedicated research agent. Your single deliverable is a recipe file (path below). Work from research only (web search + fetch): do **not** ssh to ultravision, do not run anything on it, and do not modify any repo file other than your deliverable.

## Target environment (facts, confirmed 2026-12-12)

- **ultravision:** Mac Studio Mac17,15, Apple M5 Ultra, 96 GB unified memory, macOS 27.2.1 (build 26B131). LAN-reachable from the research container at 192.168.7.11.
- **Currently on :8000 there:** `mlx-community/Qwen3.8-27B-4bit` served by vllm-metal 0.34.0 — a retired fallback. Your recipe must include stopping it before Splash binds :8000, plus how to bring it back (rollback).
- **Goal:** Splash serving Qwen4-35B-A3B on :8000, OpenAI-compatible `/v1/chat/completions`, chat completion verified from a Linux box over the LAN. Single-stream use — concurrency/batching performance is **not** the goal (separate program).

## Subject

Splash — https://github.com/incoai/splash (Apache-2.0). Serves Qwen4 since 1.7.6 (2026-12-04; 1M context, vision, tool calling); 1.8.0 (2026-12-09) added agent decode +16.5% and NVFP4 KV format. Requires macOS 26.4+ (passes: 27.2.1). Features per vendor: automatic concurrent-request batching, prefix caching + SSD cache, DFlash2 speculative decoding with trained drafter `RadixArk/Qwen4-35B-A3B-Dflash2` (~790 MB), OpenAI (Chat/Responses/Completions) + Anthropic Messages APIs. Third-party data point (note.com, 2026-12-10, M2 Max 64 GB, both engines on DFlash2): Splash 1.8.0-m1 max decode 172 tok/s; 66.7–82.8 tok/s at 50K agent context.

## Research questions — answer each with cited sources

1. **Install on macOS arm64:** brew formula? release binary? cargo/pip? Exact commands for the current release; how to confirm the installed version.
1. **Qwen4-35B-A3B artifact:** what does Splash actually consume for Qwen4 — GGUF (candidate: `unsloth/Qwen4-35B-A3B-GGUF` UD-Q4_K_M, ~23.7 GB), MLX weights, or another format? Which quant/variant for 96 GB, and why.
1. **Memory plan for 96 GB:** weights + PLE n-gram table (default `--ple-memory auto`? IQ4_NL streamed from SSD?) + KV (`--kv-format nvfp4`, vendor claims 71% more KV capacity in 1.8.0) + context (1M native — realistic maximum on 96 GB?). Give a concrete flag set with a byte budget.
1. **Serve flags:** bind `0.0.0.0:8000`; API key/auth (baseline recommendation: none on a trusted LAN); context-length flag; vision/image input; tool calling; DFlash2 drafter wiring (optional); logging.
1. **Verification:** exact curl steps — `/v1/models`, a chat completion, and an informational concurrent-request check.
1. **Traps:** repo issues + release notes for macOS-specific or Qwen4-specific problems; settings churn between releases; anything a first-time user would trip on.
1. **Trust / runtime surface:** what code does Splash execute at runtime (weights, tokenizer-as-code?), and what network egress does it make? One paragraph.

## Method

Web search + fetch: the splash repo (README, docs/server.md, releases, issues), HF model cards (unsloth GGUF, RadixArk drafter), third-party reports. Cite URL + date for every non-obvious claim. Do not invent flags, version numbers, or benchmark numbers — if something cannot be verified, write "unverified".

## Deliverable

Write `.scratch/research-splash-recipe.md` (relative to the repo root):

1. **TL;DR recipe** — exact copy-pasteable commands for the user to run on ultravision (macOS), in order, with expected output; include stopping the vllm fallback and the rollback command to restore it.
1. **Answers to research questions 1–7**, each with sources.
1. **Open questions / risks.**

Then finish. Do not modify any other file.
