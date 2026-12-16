---
name: shell-allow-audit
description: Audit shell commands that trigger OpenCode's `ask` permission and convert the genuinely read-only ones into narrow `allow` rules in the global shell allowlist. Use when the user pastes a shell command that triggered an ask prompt and wants it allowed, or asks to tighten or extend the shell permission rules.
---

# Shell allow audit

Turn one-off `ask` prompts into durable, minimal `allow` rules — for the commands that are actually safe. North star: **allow only what is read-only by construction; everything else stays `ask` (or `deny`).**

## Scope

- Territory is `permissions` entries with `action: "shell"` — read/edit/webfetch etc. rules are out of scope.
- Target file: `~/projects/local-llm/opencode/opencode.json` — the **live global** config (`~/.config/opencode` **is** this directory — symlink on the host, bind mount in the container; identity is device:inode, not link shape). It hot-reloads into every session on this machine on save; raise edits with the user **before persisting** (repo `opencode/` caution).
- `external_directory` concerns are **ignored by policy**: the session's Location is already the target directory.

## Workflow

1. **Split.** The scanner splits compound commands on shell separators (`&&`, `||`, `;`, `|`) and checks each piece independently. Enumerate the pieces.
1. **Match.** Check each piece against existing rules: whole-string wildcard (`*` swallows anything, including spaces; a trailing ` *` also matches the zero-arg command), last match wins, deny > ask > allow. Full semantics: `references/semantics.md`.
1. **Classify** each piece:
   - hits an `allow` → covered; report it.
   - uncovered or `ask` → evaluate for mutability (rubric below) → propose a narrow rule or leave it `ask`.
   - hits a `deny` → never propose allowing it; surface the conflict to the user.
1. **Report** as a per-piece table: piece | rule hit | outcome | rationale.
1. **Propose** each new rule as the exact one-line JSONC entry, with the safety rationale and the smuggling example of what the pattern would also match.
1. **Gate → apply → validate**: explicit user OK for anything that could mutate; edit the live file (one rule per line, matching file style); run the JSONC validation recipe; grep the new lines.
1. **Yield** per repo commit policy: the commit message alone first, then the `git add … && git commit -m "…"` block.

## Safety rubric

A rule is a **set of strings, not an intent**. `X *` matches every command beginning `X ` — whatever the `*` swallows. Before pinning any wildcard:

1. **Help-scan** the subcommand for mutation verbs; read each hit — doc text (stdin protocols, "hides empty sections") is not a mutating flag.
1. **Tier the result**:
   - **no mutation surface** (e.g. `ls-files`, `cat-file`, `ls-tree`, `shortlog`, `for-each-ref`, `worktree list`, `stash list`) → wildcard ` *` pin is fine.
   - **mutation forms exist** (`branch`, `tag`, `config`, `find`…) → exact-match pins only (`git branch --show-current`) — and verify anyway.
1. **Smuggling test (mandatory for any wildcard pin).** Attempt a real mutation inside the proposed pattern on a scratch repo and confirm it is rejected. Recipe — and the `git -C * branch` hole it caught — in `references/semantics.md`.

## Hard gates

- **Nothing that could mutate is allowed** without explicit user OK, stated with the pattern's smuggling example.
- **Never weaken or remove a `deny`** (`git push *`, `git -C * push *`, `sudo *`) without explicit user decision; never propose an `allow` that shadows a `deny`.
- **Code-execution commands** (`cargo run`/`build`, interpreters) sit in the allowlist under the user's Rust dev-loop assumption — do not add new code-execution allows without confirmation.
- **Version-sensitive pins** (e.g. "git rejects `--list -D`") are facts about *this* git — re-verify after an upgrade before relying on them.

## Lessons (live audit, 2026-12)

- `find *` was **removed**: `-delete`/`-exec` are combinable predicates — no safe wildcard pin exists for `find`; discovery is covered by `rg --files`, `ls`, `git ls-files`.
- `git branch *` / `git -C * branch *` were **removed**: `git -C bt branch victim branch` is a create, and its string ends in `" branch"` ⇒ it matched the rule. Replaced with exact matches (`git branch`, `git branch --show-current`) plus safe `git for-each-ref *`.
- Hole shapes stay `ask` by design (2026-12 user decision): ask keeps the user in control and provides the visibility to evaluate the workflow. Deny is the wrong instrument for a matching artifact — it blocks legitimate reads sharing the shape, and a `git branch *` deny would shadow the exact pins.
- The git parser rejects mixing list and mutate forms (`--list -D`, `--merged -D`) — that is what makes the `--show-current` pins safe here (verified empirically; version-sensitive).
- Cross-repo branch listing without a prompt: `git for-each-ref refs/heads/`; current branch: `git rev-parse --abbrev-ref HEAD`.
