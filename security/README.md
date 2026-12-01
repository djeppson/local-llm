# Security

MFA/2FA: authenticator apps ([`mfa-totp.md`](./mfa-totp.md)) and hardware keys ([`mfa-security-key.md`](./mfa-security-key.md)), including per-account token assignments.

Agent AWS surface: the `agent-ai` scoped permission-set policy the agent may hold on the `ai` account — [agent-ai-policy.json](./agent-ai-policy.json).

Guardrails on the `ai` account (applied 2026-11-28, verified):

- **Spend-guard SCP** `spend-guard` (p-9xaszm54, `arn:aws:organizations::422622447102:policy/o-tehe9bagfd/service_control_policy/p-9xaszm54`), attached to 741297776185 — blocks Bedrock provisioned capacity + Marketplace. Policy doc: [spend-guard-scp.json](./spend-guard-scp.json). `DenyMarketplace` deliberately overlaps org-root `deny-unused-svcs-regions` (`DenyUnusedGlobal`) so the guard stays self-contained if that policy is narrowed.
- **IAM Access Analyzer** `ai-account-analyzer` (us-west-2, 741297776185) — detective coverage, no findings target of this stack.
- **GLM-5 has no EULA/agreement offer flow** (`list-foundation-model-agreement-offers` → "Agreement not supported for this model") — the soft `DeleteFoundationModelAgreement` gate does not apply to `zai.glm-5`; durable blocking must be an IAM/SCP Deny.

Cert-issuer pipeline (AWS, unattended): certbot-in-Lambda → S3 → DynamoDB TTL re-issuance for `dj7900-local.darrenjeppson.com` and other personal domains. Delegation on record (2026-11-30): **issuance + S3 staging only, install always manual** — see [`nginx-local/README.md`](../nginx-local/README.md). Lambda role scope + S3 bucket policy: **user-asserted only, live verification deferred** (needs a human SSO profile — prior approval per use).
