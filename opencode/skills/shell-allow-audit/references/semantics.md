# Semantics & test recipes

Matching facts as established in the 2026-12 audit, from the OpenCode permissions docs (https://opencode.ai/docs/permissions/) — check the live docs when in doubt.

## How shell rules match

- **Whole-string wildcard**: the rule string is matched against the full command piece; `*` matches any run of characters, including spaces. `wc *` covers `wc -l f`, not `wcp`.
- **Trailing ` *` also matches the zero-arg command** (e.g. `cat *` covers bare `cat`).
- **Last match wins**; effect precedence is **deny > ask > allow**.
- The **scanner splits** compound commands on `&&`, `||`, `;`, `|` and checks each piece independently — so a mutating tail in a long `&&` chain is still evaluated on its own.

## Live config

- File: `opencode/opencode.json` in this repo (`~/.config/opencode` **is** this directory — symlink on the host, bind mount in the container; identity is device:inode, not link shape).
- **Hot-reloads on save** — an edit is live in every session on this machine immediately.
- The repo-root `opencode.json` is providers-only (no shell rules) — there is no local override to worry about.
- Style: one rule per line; JSONC with pre-existing trailing commas (valid — do not "fix" them).
- The file itself is the source of truth for the current allow/deny inventory; do not copy the inventory into the skill.
- Query the inventory with targeted grep (e.g. `grep -n` on the command prefix), not whole-file reads — the providers block is irrelevant to permission work; read the whole permissions array only as part of a full audit.

## JSONC validation recipe

```sh
python3 -c "
import re, json
s = open('opencode/opencode.json').read()
json.loads(re.sub(r',(\s*[}\]])', r'\1', s))
print('JSONC OK')
"
```

Plain `python3 -m json.tool` **fails** on the pre-existing trailing commas — do not read that as a real error.

## Smuggling test recipe

The test that caught the `git -C * branch *` hole (2026-12):

```sh
mkdir -p /tmp/opencode && cd /tmp/opencode
rm -rf bt && git init -q bt
git -C bt commit -q --allow-empty -m init
git -C bt branch -q branch          # decoy ref: its name completes the pattern's literal suffix

# Candidate rule:  git -C * branch *
git -C bt branch victim branch      # real CREATE — and the string ends in " branch" ⇒ matches the candidate
```

Reading the result:

- mutation **succeeds** and the string matches the pattern ⇒ the rule is a **hole** ⇒ reject the pattern (this is what happened with `git -C * branch *`).
- git **rejects** it (usage error) ⇒ the pin is safe **on this git version**.

Also verify the parser-level mixes that an exact-match pin depends on — all usage errors on the 2026-12 git:

```sh
git branch --list -D x; git branch --merged -D x; git branch -D x --show-current
```

Re-run these after any git upgrade before relying on the pins.

## Help-scan recipe

```sh
git <sub> --help 2>&1 | grep -inE 'delet|remov|creat|add|move|drop|set|store|write'
```

Read each hit in context: `--batch` (stdin/stdout query protocol) and `--remove-empty` (hides empty output sections) are documentation-level text, not mutations. Flag only genuine state-changing verbs.
