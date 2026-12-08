---
name: aws-posture
description: Organization's AWS posture baseline — account map, agent-channel guardrails, credential/SSO handling, human-applies review gate. Use before any AWS work - running aws CLI commands, discussing AWS accounts/credentials/SCP/IAM/SSO, or planning AWS infrastructure changes.
---

# AWS Posture Baseline

User decision 2026-11-28; the ambient guardrail stub lives in the user-wide `opencode/AGENTS.md`. This skill is the body. Verify posture before acting.

## Account map

- **Management account `djeppson`** — org admin, SSO-managed. Source of truth for organization-wide state (SCPs, account inventory). When auditing SCPs, check both the account level and the organization root.
- **Member account `ai`** — Bedrock, us-west-2; hosts the agent channel.

Account IDs are intentionally not recorded in prose docs (user preference — a hardcoded ID is a reference easily missed or staled by later changes); resolve at runtime, e.g. `aws sts get-caller-identity`.

## Guardrails

- **Agent channel: local AWS CLI, profile `ai-agent` only.** The `ai-agent` profile runs on long-lived, tightly-constrained static credentials scoped to the `ai` account. The agent never modifies its own boundaries.
- **All other profiles are human-only.** Human-controlled profiles are managed via SSO (Identity Center) with a ~1h blast radius (ephemeral ⇒ a leak self-expires). Any use needs to be discussed with the user _prior_ to command execution and _must_ be explicitly approved.
- **Human-applies / agent-verifies.** For privileged operations (SCPs, permission sets, SSO, IAM writes): the agent proposes the exact CLI call; the approval prompt on `aws` CLI calls **is** the review gate. Never assert an AWS action exists without verifying against the local CLI service model (`aws <svc> help`).

## Credential management

- SSO sessions expire (~1h). On `ExpiredToken` / `UnrecognizedClient`, advise the user to run `aws sso login --profile <p>` — the CLI then picks up refreshed credentials.
- The static `ai-agent` credentials do not expire.
