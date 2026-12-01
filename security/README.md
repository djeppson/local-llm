# Security

MFA/2FA: authenticator apps ([`mfa-totp.md`](./mfa-totp.md)) and hardware keys ([`mfa-security-key.md`](./mfa-security-key.md)), including per-account token assignments.

Agent AWS surface: the `agent-ai` scoped permission-set policy the agent may hold on the `ai` account — [agent-ai-policy.json](./agent-ai-policy.json).

Guardrails on the `ai` account (applied 2026-11-28, verified):

- **Spend-guard SCP** `spend-guard` (p-9xaszm54, `arn:aws:organizations::422622447102:policy/o-tehe9bagfd/service_control_policy/p-9xaszm54`), attached to 741297776185 — blocks Bedrock provisioned capacity + Marketplace. Policy doc: [spend-guard-scp.json](./spend-guard-scp.json).
- **Region-restrict SCP** `deny-unused-svcs-regions` (p-7xvg2ef6, org-root attached) — denies services/regions outside us-east-1 and us-west-2. Policy doc: [deny-unused-svcs-regions-scp.json](./deny-unused-svcs-regions-scp.json). Bedrock actions (`bedrock:*`, `bedrock-mantle:*`) are exempted from region deny to support cross-region inference profiles.
- **IAM Access Analyzer** `ai-account-analyzer` (us-west-2, 741297776185) — detective coverage, no findings target of this stack.
- **GLM-5 has no EULA/agreement offer flow** (`list-foundation-model-agreement-offers` → "Agreement not supported for this model") — the soft `DeleteFoundationModelAgreement` gate does not apply to `zai.glm-5`; durable blocking must be an IAM/SCP Deny.
- **GLM-5.3 requires Z.AI sales engagement** — not available via self-service model access. The model appears in `list-foundation-models` but invocation returns "not available for this account, contact AWS Sales". Stick with `zai.glm-5` which has self-service access.

Invoke channel (`ai-agent` user): the `ai-agent` IAM user holds invoke-only static credentials + the inline policy **`invoke-glm5`** (repo file [bedrock-invoke-poc.json](./bedrock-invoke-poc.json)). It carries **two** statements because Bedrock exposes two inference surfaces that authorize against **different services + resources** — a grant on one does not cover the other:

- **Native invoke** — `bedrock:InvokeModel` / `InvokeModelWithResponseStream` / `CountTokens` on: (1) foundation-model ARNs `arn:aws:bedrock:*::foundation-model/*` (all regions), and (2) inference-profile ARNs `arn:aws:bedrock:*:741297776185:inference-profile/*` (all regions). The inference-profile resource is distinct from foundation-model — a grant on one does not cover the other. Region wildcards support cross-region routing for inference profiles. (`bedrock:` is the verified-working action prefix.)
- **Mantle / OpenAI-compatible** — `bedrock-mantle:CreateInference` on the **project ARN** `arn:aws:bedrock-mantle:us-west-2:741297776185:project/default`. This is the route OpenCode's `amazon-bedrock` provider takes (package pinned to the Mantle/chat one in `opencode.json`). A model-ARN-only grant does **not** cover the Mantle route — the grant must name the project resource.

Wire shape: `zai.glm-5`'s invoke surface speaks **OpenAI chat-completions** (`messages:[{role, content}]`; not Anthropic `inputs`, not Converse shapes) — which is why the OpenCode provider package is the Mantle/chat one. Profile gotcha: `ai-agent` is **region-empty** — every caller must pin `us-west-2` (OpenCode does this via `opencode.json` `settings.region`). Verified end-to-end: native direct invoke (2026-11-28, 12 tokens) + OpenCode→GLM-5 Mantle invocation (2026-12-01). GLM-5.3 investigated 2026-12-01 — model requires Z.AI sales engagement, not available via self-service; stick with `zai.glm-5`.

Cert-issuer pipeline (AWS, unattended): certbot-in-Lambda → S3 → DynamoDB TTL re-issuance for `dj7900-local.darrenjeppson.com` and other personal domains. Delegation on record (2026-11-30): **issuance + S3 staging only, install always manual** — see [`nginx-local/README.md`](../nginx-local/README.md). Lambda role scope + S3 bucket policy: **user-asserted only, live verification deferred** (needs a human SSO profile — prior approval per use).
