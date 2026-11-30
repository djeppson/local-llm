# Client connectivity troubleshooting

Why a *client* can't reach the local stack when the stack is fine. Read this before probing the network when the symptom is "unreachable".

## The trap: macOS reports a permission denial as a routing error

On macOS (Sequoia 15+), each *app* needs the **Privacy & Security → Local Network** grant to open connections to LAN addresses. When a client app lacks it, macOS blocks the packet *locally* and reports it as a routing/connection error:

| You see                       | Why                                                             |
| ----------------------------- | --------------------------------------------------------------- |
| `ssh: ... No route to host`   | Permission denied on the classic socket path (target is an IP)  |
| `ssh: ... Undefined error: 0` | `strerror(0)` — denial via Network.framework (target is a name) |

Both mean the **same** thing: the *app* you ran it from has no Local Network grant. This is the inversion that makes server-side diagnosis tempting — "no route" almost always reads as a network problem, but here it is a local permission gate.

## Decision tree (client can't reach the stack)

1. Is the target up and listening? (from the target: `ss -ltnp | grep :22`, reverse `ping`.)
1. Does *another app from the same client* reach it (an IDE remote session, a browser tab)?
   - **Yes** → the network is fine; the fault is **per-app client state** → step 3.
   - **No** → genuine network problem (VPN, wrong subnet, route, DHCP).
1. Client is macOS → check the Local Network grant for *that specific app* and apply the fix below.

> Permission is per-app, not per-user. "App A can reach it" tells you nothing about App B — "the machine can reach the host" is the wrong frame.

## Fix (macOS, on the client)

1. System Settings → Privacy & Security → **Local Network** → enable the app, then **fully quit it (⌘Q) and relaunch** — a running process won't re-read the grant.
1. App not listed / grant stuck: `sudo tccutil reset LocalNetwork <bundle-id>` (e.g. `com.googlecode.iterm2`). Avoid `reset All` — it also nukes the app's *other* grants.
1. Workaround (no TCC change): add `ConnectTimeout 10` under the host in `~/.ssh/config` — this forces the classic socket path, which skips the Network.framework check.
1. If the grant is visibly *on* and it still fails: the running process lost its binding when the app bundle was replaced underneath it (an auto-update), or a long-lived `tmux` server is holding the stale denied state → quit/relaunch the app and `tmux kill-server` first.

## Questions to ask the user first (shortcuts the guesswork)

- Which **terminal/app** ran the failing command? (determines the bundle id)
- What **macOS version**? (Sequoia 15+ is when the gate tightened)
- Does **another app on the same machine** reach the target? (per-app vs network)
- Is the client one of our documented hosts under `machine/`? (its notes carry app context)

## Non-macOS notes

- A real `No route to host` is a genuine route/ARP/host-down problem — check the client's active interface, VPN state, and that its IP is on the same subnet as the target.
- From the target side, the *absence of any sshd log line* for the attempt means the SYNs never arrived → the fault is upstream of the target (client or network), not the target.
