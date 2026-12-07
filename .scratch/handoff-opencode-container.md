# Handoff: OpenCode in a Podman Container

**Created:** 2026-12-03 · **State:** **active — slimmed 2026-12-06 (digestion in progress).** Cutover COMPLETE: the agent runs in the compose container (single DB writer = container server pid 1; in-container smoke green: AWS `ai-agent` identity, webfetch, `/tmp` scratch, skills, tooling). Durable record distilled into [`docs/opencode-container.md`](../docs/opencode-container.md) (topology, isolation model, decisions, pairing/gating findings, sec-review record). **Remaining: nice-to-have tests + one open user decision** (below). Terminal digestion (removal + sec-review exit gate) once those are done or waived.

## Remaining pieces

1. ~~**④ Backup confirmation**~~ — **done 2026-12-06** (host-side session; host sqlite 3.54.1 online backup → `~/backups/opencode-state-20261206/opencode.db`, 235M; `PRAGMA integrity_check` → ok).

1. ~~**Browser-pairing redemption test**~~ — **PASS 2026-12-06** (host-side session: `POST /api/pair` issued code, `GET /auth/connect/{code}` redeemed → 200 + token).

1. **Reboot-durability check** — container restart: bind-mounted state survives, tmpfs `/tmp` wipes (by design), `restart: always` brings the service back, host client reconnects.

1. **⑥ Settled `external_directory` posture — user decision.** Today `*`=ask (user reverted deny→ask 2026-12-05 for visibility); gating shape confirmed 2026-12-06 (user-declinable TUI prompt; decline = hard abort). Settled posture (ask vs deny) re-opens after observation.

1. **P4 (deferred, tracked):** Zed ACP integration or documented gap; SSH read-only deploy keys per repo; other credentials (`.hf-cli`, `.gnupg`, `.netrc`); egress proxy upgrade if the threat model hardens. Listed in the docs note's follow-ons.

## Digestion record

- **2026-12-06:** durable record distilled → [`docs/opencode-container.md`](../docs/opencode-container.md); process-bound commentary de-referenced (handoff IDs/dates → self-contained prose) in `agent-image/{Dockerfile,build.sh,acceptance.sh}` and `podman-compose.yml` (opencode + ollama blocks); host-inventory note (nginx-local rootful) → `machine/dj7900/containers.md`; repo AGENTS.md live-map + docs/README.md component table updated. Full pre-digestion narrative remains in this file's git history.
