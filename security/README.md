# Security

MFA/2FA: authenticator apps ([`mfa-totp.md`](./mfa-totp.md)) and hardware keys ([`mfa-security-key.md`](./mfa-security-key.md)), including per-account token assignments.

Agent AWS surface: the `agent-ai` scoped permission-set policy the agent may hold on the `ai` account — [agent-ai-policy.json](./agent-ai-policy.json).

Cert-issuer pipeline (AWS, unattended): certbot-in-Lambda → S3 → DynamoDB TTL re-issuance for `dj7900-local.darrenjeppson.com` and other personal domains. Delegation on record (2026-11-30): **issuance + S3 staging only, install always manual** — see [`nginx-local/README.md`](../nginx-local/README.md). Lambda role scope + S3 bucket policy: **user-asserted only, live verification deferred** (needs a human SSO profile — prior approval per use).
