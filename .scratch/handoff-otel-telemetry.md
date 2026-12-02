# Handoff — OTel telemetry: local Grafana + AWS CloudWatch (hybrid)

**Status:** new (user direction 2026-12-01) · **Date:** 2026-12-01 · **Repo:** local-llm

## What this is

User direction (2026-12-01): "the next big step for this platform will be that kind of telemetry" — explore OpenCode's **OTel telemetry** path: a **local Grafana** container plus the ability to send data to **AWS CloudWatch**. Explicit framing: *hybrid cloud/local platform*. This handoff scopes the exploration; nothing is built yet.

Origin: the usage-stats rescope research (digested 2026-12-01) screened the standard monitoring candidates on zero-friction / no-proxy / local-first. OTel was the **only no-proxy candidate** that survived that screen: OpenCode v2.4.2 supports OTel natively (side-channel export, no traffic rewrite), so it does not re-route LLM traffic or credentials — but it needs a standing collector + dashboard infra, which is why it was parked rather than adopted. The rescope verdict closed with `opencode stats` staying the usage/cost foundation; OTel telemetry **complements** it (behavior/traces), it does not replace it.

## What we know (carried from the digested verdict — verified 2026-12-01)

- **Native OTel in v2.4.2:** `OTEL_EXPORTER_OTLP_ENDPOINT` env var (+ `opencode service set env`) — no proxy, no base-URL swap, no SDK. Export is side-channel.
- **Ecosystem references found in research** (none adopted): `@devtheops/opencode-plugin-otel`, `schemaitat/opencode-otel-observability` (reference stack: collector + Tempo + Prometheus + Loki + Grafana), SigNoz / LangWatch / Dynatrace integrations.
- **Local store stays primary for cost ground truth:** `~/.local/share/opencode/opencode.db` → `session_v2` (per-session cost/tokens/time). `opencode stats` + the sqlite escape hatch (now in `opencode/skills/usage-stats/SKILL.md`) remain the cost source.
- **The local stack it would plug into:** `podman-compose.yml` (Open WebUI `:8080`, SearXNG `:8411`) under the `local-llm` user unit; `nginx-local` terminates TLS `:443 → :8080`. New containers are a live-stack change — verify per README Testing/Verification.

## Constraints (repo `AGENTS.md` + posture baseline — verify before acting)

- **AWS channel:** agent channel is `ai-agent` (static, tightly constrained, account `ai` 741297776185, us-west-2). All other profiles are human-only (SSO). Human-applies / agent-verifies: the agent proposes exact CLI calls; the user approves. Any new credential (e.g., for a CloudWatch push from the collector) is a trust/blast-radius decision the user must make — static creds in a container env are a live surface for sec-review.
- **New outbound traffic:** OTel→CloudWatch is *new* cloud traffic from a local platform (not a rewrite of existing traffic — which is why it clears the no-proxy bar), but it must still be discussed and approved before implementation.
- **Data sensitivity:** OpenCode sessions contain prompt/conversation content. What OTel actually exports (spans with content? only token counts/metadata?) is **unverified** — that is question 1 below, and it gates what may flow to AWS.
- **Local models:** Ollama-backed sessions report `cost: 0` — telemetry should be able to distinguish local vs cloud sessions (resource attributes), so dashboards can split them.

## Open questions to resolve (proposed order)

1. **What does v2.4.2 actually emit?** — spans/metrics/events, `gen_ai` semantic conventions, and *whether prompt content or only metadata/token counts* leave the machine. Verify empirically: stand up a trivial local collector (or `otelcol` debug mode) and inspect. **This gates the CloudWatch question** — it defines what we would be sending to AWS.
1. **Minimal local stack:** OTel Collector + Prometheus + Grafana (metrics) vs + Tempo (traces) vs + Loki (logs). Smallest useful set for "monitor LLM behavior". Containerize into the existing compose stack or standalone? Bind localhost-only, or behind `nginx-local` TLS?
1. **CloudWatch surface:** EMF logs via collector (`awsemf` exporter) vs CloudWatch Agent OTLP endpoint vs X-Ray. Which account (presumably `ai`), which credential, how injected, blast radius.
1. **Hybrid semantics:** one collector, two pipelines (local Prometheus + AWS fan-out); failure isolation (an AWS outage must not sink local telemetry).
1. **Scope decision:** metrics only (tokens/cost/steps) vs full traces (tool calls, session flow) vs + logs.

## Suggested shape for the next session (proposed, not decided)

1. Empirical probe of question 1 — read-only, local, minimal.
1. **grill-me** over the decision tree (stack size, CloudWatch surface + credential, scope).
1. If the user confirms: small pilot — local collector + Grafana container (live-stack change, user-committed), **sec-review before anything AWS-facing**.

## Suggested skills for the next agent

- **grill-me** — the decision tree above has real branches (stack size, CloudWatch surface, credential model, scope).
- **sec-review** — before the pilot touches AWS: new credential, new outbound network surface, trust change.
- **handoff** — keep this fresh across phases.
- **diagnose** — only if the native OTel export misbehaves (verify the v2.4.2 claim empirically first).
