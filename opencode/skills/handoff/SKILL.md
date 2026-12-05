---
name: handoff
description: Compact the current conversation into a handoff document to wrap up the session for another agent to pick up in the future.
argument-hint: "What will the next session be used for?"
---

Write a handoff document summarising the current conversation so a fresh agent can continue the work. Save to the `.scratch/` folder (create if it does not exist) in the current workspace.

Include a "suggested skills" section in the document, naming which skills the next agent should call the Skill tool for.

Do not duplicate content already captured in other artifacts (scripts, commits, diffs). Reference them by path or URL instead. Keep the prose at the level of decisions: what was decided, why, and what the next session needs.

Open the document with the goal: one paragraph stating why the work exists, plus a state line (what's done, what's next). A fresh agent should understand the purpose from those two things alone.

When updating an existing handoff, compress completed phases into one-paragraph records — replace, never append beside. The document should stay roughly the same size as the work progresses; if it grows phase over phase, something is being over-detailed or relitigated.

Redact any sensitive information, such as API keys, passwords, or personally identifiable information.

If the user passed arguments, treat them as a description of what the next session will focus on and tailor the doc accordingly.
