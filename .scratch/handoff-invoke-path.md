# Handoff: Invoke Path (quotas, logging, identity, OpenCode)

**Date:** 2026-11-07 **Status:** COMPLETE — all steps done. (2026-11-28) Inline policy `invoke-glm5` **APPLIED** on `ai-agent`; direct `zai.glm-5` `InvokeModel` **VERIFIED** (12 tokens). (2026-11-30) Step 5 (OpenCode config) **DONE** — project-local `opencode.json`, `amazon-bedrock/zai.glm-5` listed by `opencode models`. (2026-12-01) Step 6 **DONE** — Mantle statement added to `invoke-glm5`, OpenCode → GLM-5 invocation **CONFIRMED WORKING** end-to-end. Builds 1 (TPM cap) + 2 (invocation logging) SKIPPED by user decision.

**Context:** Last leg of the series: make day-to-day model use scoped, burned-capped, short-logged, and working from local OpenCode. Identity is a `bedrock-invoke` SSO permission set (1h sessions) — invoke-only, region-scoped, model-scoped; local tooling uses SSO short-lived credentials only, no static secrets.

## Triage (2026-11-21)

**Decision: Keep.** Tail of the AWS security chain — the "last mile" that actually wires GLM-5 into daily OpenCode use. All decisions locked, policy drafted, six-step build order PENDING.

**Next step + LOE:** Lower `zai.glm-5` TPM quota to 10,000 on `ai` via Service Quotas (step 1 of build order) — first unblocked action. **[S = \<1hr]** — single console/CLI quota change; the rest is build-out.

**Dependencies:** Depends on `model-gate-guardrails` (kept) being applied first — `zai.glm-5` must be active on `ai`/us-west-2. Upstream chain (`agent-security-posture` → `model-gate-guardrails`) both kept.

## Decided (current)

- Prompts land in a CloudWatch log group (not S3) with **3-day retention** and the AWS-managed key — short-fuse audit, no standing prompt archive.
- `zai.glm-5` TPM quota lowered to **10,000** — caps worst-case burn at ~$1.9/hr at GLM-5 output pricing.
- OpenCode uses the native `amazon-bedrock` provider, model `zai.glm-5`, region `us-west-2`. **POC identity (2026-11-28, user decision):** profile `ai-agent` (long-lived static credentials + inline invoke policy, `security/bedrock-invoke-poc.json`) — no `aws sso login` needed. The `bedrock-invoke` SSO permission-set path below is superseded for the POC; the user's end state is a standalone/reusable IAM policy in the shape of the policy below.
- **Region pinning is mandatory (2026-11-28):** the `ai-agent` profile is an **empty section** in `~/.aws/config` (no region, no endpoint — creds live only in `~/.aws/credentials`). Whatever calls it (OpenCode provider settings, boto3, CLI) must pin `us-west-2` explicitly; do not rely on a default region.

## `bedrock-invoke` permission set policy

```json
{
  "Version": "2012-10-17",
  "Statement": [{
    "Sid": "InvokeGLM5InRegionOnly",
    "Effect": "Allow",
    "Action": [
      "bedrock-runtime:InvokeModel",
      "bedrock-runtime:InvokeModelWithResponseStream",
      "bedrock-runtime:Converse",
      "bedrock-runtime:ConverseStream",
      "bedrock-runtime:CountTokens"
    ],
    "Resource": [
      "arn:aws:bedrock:us-west-2::foundation-model/zai.glm-5"
    ]
  }]
}
```

Notes:

- `::` (empty account segment) in the foundation-model ARN is correct — that's how system models are addressed.
- Do **not** add `zai.glm-4-7-flash` (ARN line or model-access request) until the use case earns it.
- If prompt caching is adopted later: this policy needs the prompt-cache actions + resource ARNs — verify the exact actions at that time.
- **Action-prefix correction (2026-12-01):** the live working inline policy `invoke-glm5` uses the `bedrock:` prefix (`bedrock:InvokeModel`, `bedrock:InvokeModelWithResponseStream`, `bedrock:CountTokens`) and the direct invoke **succeeded** through it — so `bedrock:` actions are valid for invoke, not merely management-plane. The earlier (2026-11-28) note claiming `bedrock:InvokeModel` "does not exist as an action" was wrong; the empirical direct-invoke is the ground truth. Both prefixes may be valid (AWS aliasing); use whichever is confirmed working, which here is `bedrock:`.
- If GLM-5.3 (cross-region) is ever revisited: this policy needs the `inference-profile/us.zai.glm-5.3` + destination-region model ARNs, and the region-deny SCP needs a scoped carve-out — reopen the region decision before touching either.

## Verified (2026-11-28) — direct invoke works

- **Inline policy APPLIED + invoke VERIFIED.** `invoke-glm5` (repo file `security/bedrock-invoke-poc.json`, byte-identical content) is on `ai-agent` (user-confirmed). A direct `zai.glm-5` `InvokeModel` call returned a valid completion: `finish_reason: stop`, content `"ok"`, usage 10 prompt + 2 completion = **12 tokens**. Auth + authorization through the inline policy is confirmed end-to-end at the API layer.
- **Repro (no local boto3; `uv` avoids polluting the machine):** `AWS_PROFILE=ai-agent uv run --with boto3 python /tmp/opencode/glm5_smoke.py` — boto3 client `bedrock-runtime`, region pinned `us-west-2` in the client (the profile has none).
- **GLM-5's `InvokeModel` speaks OpenAI chat-completions shape.** Tried in order: Anthropic `inputs` → `missing field 'messages'`; Converse `messages/content:[{text}]` + `inferenceConfig` → `Invalid 'content' variant`; OpenAI `messages:[{role, content:<string>}]` + `max_tokens` + `temperature` → **works**, returns OpenAI `chat.completion`. **Main remaining risk for step 5:** OpenCode's native `amazon-bedrock` provider may not be a drop-in for GLM-5 if it sends Anthropic/Converse shapes — the OpenAI-compatible (Mantle) endpoint may be the right provider. Verify at hookup.
- **Scope check invalidated (and that's fine).** `list-foundation-models` under `ai-agent` is **not** denied: a pre-existing attached policy (matches `security/agent-ai-policy.json`, `BedrockModelAccessGate` statement) already grants the management-plane actions `bedrock:ListFoundationModels` / `GetFoundationModelAvailability` / `Create+DeleteFoundationModelAgreement` (Resource `*`), plus `bedrock:Get+PutModelInvocationLoggingConfiguration` and guardrail CRUD. So (a) invoke-only scope is proven by the direct invoke working, not by a list-denial; (b) the EULA soft-gate action `DeleteFoundationModelAgreement` (guardrails build-1 caveat) is already available; (c) invocation-logging config (skipped step 2) is already permitted if re-enabled later.
- **CLI gotchas (v2.34.45):** `list-foundation-models` rejects `--max-results`; `invoke-model`'s binary response is awkward with `--outfile` (both parameter and global positions fail in this build). Use boto3 / `uv run --with boto3` for a binary invoke.

## Build order

1. SKIPPED (2026-11-28, user decision) — `ai`: Service Quotas — lower `zai.glm-5` TPM to 10,000. Rationale: bypass rigid spend control for the POC; user keeps a close eye on spend. (Spend-guard SCP from guardrails build 3 still blocks provisioned capacity + Marketplace.)
1. SKIPPED (2026-11-28, user decision) — `ai` console: Bedrock invocation logging → CloudWatch (AWS-managed key); capture the log group name, then `aws logs put-retention-policy` → **3 days** (CLI). Rationale: POC simplification; CloudTrail already records who/when/model. Steps stand as drafted if the POC graduates.
1. DONE (2026-11-28) — identity policy on `ai-agent`: `security/bedrock-invoke-poc.json` applied by the user as inline policy `invoke-glm5` (the `bedrock-invoke` SSO permission-set path is superseded/unused). Direct `zai.glm-5` invoke verified through it (see "Verified" above). The policy stays the shape of the eventual standalone/reusable policy.
1. DONE (2026-11-28) — local profile: `ai-agent` already exists (static credentials, no SSO login). **Note:** it's an empty section (no region) — every caller must pin `us-west-2`. The drafted scope check (`list-foundation-models` "should be denied") is **invalidated**: a pre-existing attached policy already grants those management actions, so they're allowed; invoke-only scope is proven by the direct invoke instead.
1. DONE (2026-11-30) — Local: OpenCode V2 config in a project-local `opencode.json` at the repo root (NOT the global `opencode/` live config): `providers.amazon-bedrock.settings = { "profile": "ai-agent", "region": "us-west-2" }` plus an explicit `zai.glm-5` model entry; user selects via `/models`, not set as default. Shape validated against the v2 JSON schema (`opencode.ai/config.json`: `providers` is the current key — singular `provider` is deprecated; provider `settings` is free-form; per-model `package` override is legal) and matches the live global config's shape (`package`/`settings`/`models`). The model's `package` is pinned to `@opencode/ai/providers/amazon-bedrock/mantle/chat` (v2.4.2 binary strings) so the wire shape is OpenAI chat-completions — the shape GLM-5's invoke surface accepts per the 2026-11-28 direct-invoke verification. `opencode models` now lists `amazon-bedrock/zai.glm-5`.
1. DONE (2026-12-01) — **step 6: real invocation from OpenCode, CONFIRMED WORKING end-to-end.** Path: OpenCode → `amazon-bedrock/zai.glm-5` → Mantle provider → `bedrock-mantle:CreateInference` on `arn:aws:bedrock-mantle:us-west-2:741297776185:project/default`. **Root cause of the earlier failure was a pure authorization gap:** the Mantle route authorizes against `bedrock-mantle:CreateInference` on the **project ARN** — a different service + resource than the `bedrock:` foundation-model ARN the direct-invoke grant covered. SigV4 auth worked (call reached AWS signed as `ai-agent`); the "Login with opencode" prompt was a red herring (cloud-account UI, not the AWS path). **Fix:** added the `MantleInvokeGLM5DefaultProject` statement to the live inline policy `invoke-glm5` (no model-scoping `Condition` — kept broad for the POC); repo file `security/bedrock-invoke-poc.json` updated to match and used as the source of truth for the apply. Re-invocation from OpenCode succeeded. **Name reconciliation (RESOLVED):** the live inline policy is named `invoke-glm5`; the handoff's earlier `BedrockInvokePoc` name was stale/wrong. The repo filename `bedrock-invoke-poc.json` is just a file name — its **content was already byte-identical** to the live policy (no content desync), and now also carries the Mantle statement.

## Future direction

- Flex tier (~50% off on-demand, higher latency) and prompt caching (long agent loops) as volume grows — both need permission-set additions when adopted.
- `zai.glm-4-7-flash` if a cheaper/lighter second model earns it: one console request + one ARN line.
- GLM-5.3 (cross-region) only if in-region proves a real limit — see policy note; the region decision gets reopened first.
