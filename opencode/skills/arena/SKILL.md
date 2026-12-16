---
name: arena
description: Interactive multi-model comparison — nominate competing models, fan out a prompt across them, read and judge the outputs yourself. Use when comparing model capabilities or deciding which model to use for a task.
---

# Arena — interactive multi-model comparison

The arena is a **decision-support tool**, not a measurement system. You nominate the fighters, fire a prompt at them, and judge the outputs yourself. No metrics, no scoring, no accumulation — pure comparison UX.

## Workflow

1. **User provides a prompt and nominates models** — either explicit IDs ("compare qwen3.8:27b vs gemma4:26b") or natural language ("put the two Qwen variants against each other").

1. **Skill resolves model names** using the addressing logic below.

1. **Orchestrator spawns subagent child sessions** — one per nominated model. Each child receives the prompt and runs against its assigned model.

1. **Responses collected and presented** in labeled sections with objective metadata.

1. **User compares and judges** — the arena stays a mirror, not a referee.

## Model addressing

### Exact match (unambiguous)

If the user specifies a model ID that maps to exactly one provider declaration in `opencode.json`, proceed directly.

Example: "compare qwen3.8:27b vs gemma4:26b" — both tags are declared under specific providers, so launch immediately.

### Ambiguous input

If the user says something like "qwen" (without version/tag), and multiple models match:

```
I found multiple qwen variants in your configured providers:
  • qwen3.8:27b (dj7900, ultravision)
  • qwen4:35b-a3b (ultravision)

Which did you mean? Or would you like me to list all available models?
```

Wait for clarification before proceeding.

### Unrecognized or typo'd input

If no match found (e.g., "quen4:36b-a3b"):

```
I couldn't find 'quen4:36b-a3b' in your configured providers.

Did you mean 'qwen4:35b-a3b'? Or would you like me to discover what models 
are available from your providers?
```

Offer discovery as a fallback rather than failing silently.

## Model discovery

When the user asks to discover available models, or when addressing fails and discovery is offered:

1. **Query each configured provider** for its model list:

   - Ollama instances: `GET http://<host>:11434/api/tags`
   - Cloud APIs: consult provider documentation or `/v1/models` endpoint

1. **Filter out non-chat models** (embedding-only, etc.) unless the user explicitly wants them.

1. **Present the list** grouped by provider, with context limits and capabilities when available.

Example output:

```
Available models from your providers:

Ollama (dj7900):
  • qwen3.8:27b (96k context)
  • deepseek-r1:8b (64k context)
  • granite4.1:3b
  • gemma4:26b (64k context)

Ollama (ultravision):
  • qwen3.8:27b (96k context)
  • qwen4:35b-a3b (96k context)

Splash (ultravision):
  • mlx-community/Qwen4-35B-A3B-4bit (131k context, vision)
```

Then ask: "Which models would you like to compare?"

## Orchestration mechanism

Once model names are resolved, the orchestrator **spawns subagent child sessions** using the OpenCode task tool:

```javascript
// Conceptual example — actual implementation uses the task/subagent API
const competitions = [
  { model: "ollama-dj7900/qwen3.8:27b", prompt: userPrompt },
  { model: "ollama-ultravision/gemma4:26b", prompt: userPrompt }
];

// Launch all in parallel
results = await Promise.all(
  competitions.map(c => task({
    model: c.model,
    prompt: c.prompt,
    // No custom system prompt — the agent continues its default behavior
  }))
);
```

**Key constraints:**

- Subagents don't see the main conversation's history (they receive only the prompt you give them)
- Each child receives the **raw prompt** exactly as the user wrote it, without any framing or meta-instructions
- Parameters (context window, max tokens, reasoning effort) come from the provider configuration in `opencode.json`, not per-invocation
- The orchestrator (main session) remains neutral — it does not edit, summarize, or interpret results beyond presentation

## Output contract

When results return, present them in **labeled sections**:

```markdown
# Comparison: qwen3.8:27b vs gemma4:26b

**Prompt:**  
[original prompt text]

---

## #1 qwen3.8:27b (via ollama-dj7900)

[raw response content]

**Status:** ✓ Completed | Latency: 3.2s | Tokens: ~847

---

## #2 gemma4:26b (via ollama-ultravision)

[raw response content]

**Status:** ✓ Completed | Latency: 2.8s | Tokens: ~1,203

---

### Metadata summary

| Model | Status | Latency | Tokens | 
| --- | --- | --- | --- |
| qwen3.8:27b (dj7900) | ✓ | 3.2s | ~847 |
| gemma4:26b (ultravision) | ✓ | 2.8s | ~1,203 |

No commentary, no analysis, no recommendations — just the raw outputs.
```

If a fighter fails, show the error in its section but still present whichever fighters succeeded.

## Notes

- **No persistence**: comparisons are ephemeral, live in the chat session
- **No caching**: each invocation is independent
- **Neutral presentation**: the arena never editorializes about which model is "better"
- **User judgment**: the whole point is that *you* read the outputs and decide for yourself
