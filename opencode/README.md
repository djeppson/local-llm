# OpenCode global config

Global-scoped OpenCode config lives in this directory, under the `local-llm` repo. It reaches the runtime as **one directory** via two mechanisms: a whole-directory symlink on the host (`~/.config/opencode -> ~/projects/local-llm/opencode`), and a compose bind mount in the agent container (`./opencode/:/root/.config/opencode:z` — the path presents as a real directory there). Either way it **is** this directory: same device:inode, no copies, no drift. Everything OpenCode loads is a real, git-managed file — no per-file or per-skill symlinks remain.

## What is in here

- `opencode.json` — the global config document (model, providers, MCP, permissions, `instructions` array).
- `skills/` — the skill registry, one directory per skill (including `sec-review`'s `sec-review-{se,ne,cp,so}` sub-skills).
- `AGENTS.md` — user-wide rules (the working surface while its owning repo is being edited).
- `CONTEXT.md` — the user-wide glossary.
- This `README.md`.
- `.gitignore` — keeps OpenCode's runtime state out of git (see below).

`AGENTS.md` needs no wiring: OpenCode auto-loads the config directory's `AGENTS.md` as the global instructions file. `CONTEXT.md` is inert unless listed, so it is the sole `instructions` entry in `opencode.json`:

```json
"instructions": [
  "~/projects/local-llm/opencode/CONTEXT.md"
]
```

## Runtime state

OpenCode also writes runtime state into `~/.config/opencode/`. Since that path is this directory, the state lands in the checkout: `node_modules/`, `package.json`, `package-lock.json`, `cli.json`, `service.json`, `agents/`, and `auth.json` (if ever created). `.gitignore` keeps all of it out of git — the config is the only durable content here.

## Provenance

- 2025-05 (`6b4286c`): symlink-based delivery from the `notes` config repo — per-file link for `opencode.json`, per-skill links for `skills/`, managed by the POC Rust dotfiles app in that repo.
- 2025-11 (`df1d8f6`): `AGENTS.md` / `CONTEXT.md` de-symlinked and delivered via the `instructions` array instead; structural links kept.
- 2026-11-17: config moved from `notes/config/.config/opencode/` into `local-llm/opencode/`; `~/.config/opencode` became the single whole-directory symlink; the Rust app's `opencode.json` link entry was dropped; runtime state moved into the checkout and git-ignored. The `df1d8f6` mechanism was retired **by explicit user direction** — this is a sanctioned supersession, not a quiet revert.
- 2026-12-08: dropped the redundant `AGENTS.md` entry from the `instructions` array — the config directory's `AGENTS.md` is already auto-loaded by OpenCode's global-file convention, so the explicit entry double-loaded the same file (~10KB duplicated per session). `CONTEXT.md` keeps its entry: non-`AGENTS.md` files have no discovery mechanism. **By explicit user direction** — sanctioned supersession of the pre-container-move wiring.
- 2026-12-16: corrected the delivery claim — "**one directory**, delivered two ways": the host-side whole-directory symlink plus the container-side compose bind mount. Inside the container the mountpoint presents as a real directory, so link-shape checks (`readlink`) prove nothing; identity is device:inode equality. The functional claim (hot-reloads into every session) is unchanged.
