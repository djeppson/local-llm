# Bedrock GLM-5 prompt-cache behavior — why the bill has no cache lines

**Date:** 2026-12-08 · **Lane:** research/Q&A (no infra changes) · digested from the `bedrock-glm-cache` handoff.

## Question

The AWS Bedrock bill for `zai.glm-5` shows **no cache-read/cache-write usage-type lines**, despite a stable harness prefix that should yield high cache hits — while OpenCode's own stats record ~3M cache reads over 30 days for the same model (`amazon-bedrock zai.glm-5`: 4,946,480 input + 2,986,240 cache reads = 37.6%, 192 steps).

## Answer: the bill is correct by design

- AWS Bedrock's pricing page defines cache usage types **per model version**: GLM **5** has none (input/output only), while GLM **5.3/5.4** do. For GLM 5 there are simply no cache lines that can appear on the bill.
- GLM is absent from AWS's explicit prompt-caching support table (that table lists Claude / GPT-5.6+ / Nova / Ergo only) — no cachePoint/breakpoint control exists for GLM 5. Only **implicit, best-effort, per-server** caching.
- **Empirical confirmation (probe, 2026-12-08 — re-runnable via [`cache-probe.sh`](./cache-probe.sh) beside this note):** 8 identical static ~9K-token prompts sent via `aws bedrock-runtime converse` (`ai-agent` profile, us-west-2, model `zai.glm-5`) → all 8 responses carried only `inputTokens` / `outputTokens` / `totalTokens`; `cacheReadInputTokens` / `cacheWriteInputTokens` are **absent from the response shape entirely**, not merely zero. The Converse surface does not meter cache usage for GLM 5 at all.
- **Reconciliation with OpenCode's stats:** OpenCode reaches the model via the `mantle/chat` provider package = OpenAI chat-completions surface, which reports cached tokens OpenAI-style (`prompt_tokens_details.cached_tokens`) — that is where the recorded cache reads come from. Implicit caching **is** happening server-side; it is just invisible on the Converse surface and unbilled.
- **Implication:** cached tokens are served free for GLM 5. The bill's input volume (~5.15M @ $0.001/1K ≈ $5.16) tracks the observed *non-cached* figure (~4.95M), consistent with cache reads being excluded from billing entirely.

## Related gotchas

- The real self-service model ID is **`zai.glm-5`**; `zai.glm-5-mantle` is not a valid model ID (`-mantle` is part of the OpenCode provider package name, not the ID). Invoke-channel details: [`security/README.md`](../security/README.md).
- aws-cli 2.40.2's bundled `bedrock-runtime` service model (2023-09-30) has **no** `ListFoundationModels` operation — model IDs can't be enumerated from this CLI; rely on repo docs.
- Converse request shape: content blocks are `content: [{"text": "<str>"}]` (flat string, not nested).
- The ~37.6% Bedrock cache-hit rate (vs 83–90% on local Ollama / HF GLM with the same stable prefix) is fleet routing + best-effort implicit caching, not the harness. AWS docs warn cross-region inference profiles increase cache writes.
- Wanting cache lines as billable usage types for GLM 5 would be an **AWS-side** feature request, not an OpenCode issue.

## Sources

- https://docs.aws.amazon.com/bedrock/latest/userguide/prompt-caching.html — caching semantics, explicit-support table, best-effort implicit caching.
- https://aws.amazon.com/bedrock/pricing/ — per-model-version cache pricing (GLM 5 none; 5.3/5.4 yes).
