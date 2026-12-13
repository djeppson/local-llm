# Sampling penalties — mechanics and agent-traffic guidance

Sampling penalties shape generation dynamics by rewriting logits before temperature. Three families exist across inference servers, with different mechanics and safety profiles for agent traffic.

## Field names by server

**OpenAI-compatible APIs** (Splash, vLLM, TGI, most cloud providers):

- `presence_penalty` [-2, 2]
- `frequency_penalty` [-2, 2]
- `repetition_penalty` (positive, default 1 = off)

**Ollama / llama.cpp**:

- `repeat_penalty` (note: **different field name** — singular "repeat", not "repetition")
- No `presence_penalty` or `frequency_penalty` in the native API

Splash uses the HF/OpenAI names (`presence_penalty`, `frequency_penalty`, `repetition_penalty`). Sending `repeat_penalty` to Splash will fail silently or error.

## Penalty mechanics

All penalties rewrite raw logits **before** temperature and apply to greedy requests too.

### presence_penalty + frequency_penalty

Lower the logit of every **output** token by `presence_penalty` plus `frequency_penalty` times its count:

```
new_logit = old_logit - (presence_penalty + frequency_penalty × count(token))
```

- **Output tokens only** — prompt tokens are never penalized.
- Attacks verbatim repetition directly: once a phrase appears in the output, its logits drop.
- Range [-2, 2]; out-of-range → 400 on OpenAI-compatible servers.

### repetition_penalty

Divides a positive logit and multiplies a negative one for **every token of the prompt or of the output so far**:

```
if old_logit > 0: new_logit = old_logit / repetition_penalty
if old_logit < 0: new_logit = old_logit × repetition_penalty
```

- **Counts prompt + output tokens** — tool-call syntax, `<think>` markers, earlier reasoning all contribute.
- Multiplicative scaling, not additive.
- Positive value, default 1 (= off). Values > 1 suppress repetition; < 1 encourage it.

## Why repetition_penalty is unsafe for agents

**Splash's own docs warn:**

> a `repetition_penalty` above 1 can delay tool calls and the end of reasoning and change names copied from the context

The danger: `repetition_penalty` counts **prompt** tokens. In agent traffic, the prompt includes:

- Tool-call syntax (JSON, function signatures)
- Prior tool calls and results
- `<think>` markers and reasoning traces
- File paths, variable names, code snippets from context

A high `repetition_penalty` makes all of these *less* likely to appear in the next turn, which:

1. **Delays tool calls** — the model avoids reproducing the tool-call format it saw in the prompt.
2. **Changes copied names** — if the prompt contains `my_function()`, a high penalty makes the model less likely to reproduce that exact identifier.
3. **Delays the end of reasoning** — the model avoids the tokens that signal "thinking is done" because those tokens appeared in earlier turns.

**Result:** the agent gets stuck in meta-reasoning loops, re-deliberating without committing to an action, burning the output-token limit.

## presence_penalty is the safe knob

`presence_penalty` lowers the logit of tokens **already in the output** — it never touches the prompt. This means:

- Tool-call syntax in the prompt is unaffected.
- Names copied from context are unaffected.
- Only the assistant's own generated text is penalized.

Use `presence_penalty` to break verbatim loops without altering agent behaviour. Keep `frequency_penalty=0` and `repetition_penalty` at its neutral 1 unless you have a specific reason to tune them.

## Setting penalties

### Per request (OpenAI-compatible bodies)

Send the field in the request body; request values win over server defaults:

```json
{
  "model": "...",
  "messages": [...],
  "presence_penalty": 1.5,
  "frequency_penalty": 0,
  "repetition_penalty": 1.0
}
```

No server change required — ideal for A/B testing.

### Server-wide defaults (Splash)

`--sampling-default NAME=VALUE` (repeatable) sets the value requests that omit the field take:

```bash
splash serve \
  --model mlx-community/Qwen4-35B-A3B-4bit \
  --sampling-default presence_penalty=1.5 \
  --host 0.0.0.0 --port 8000
```

`splash serve` refuses invalid values at startup (fail-fast on typos).

**On macOS under launchd:** add the flag to `ProgramArguments` in `~/Library/LaunchAgents/com.incoai.splash.plist`, then restart:

```bash
launchctl bootout gui/$(id -u)/com.incoai.splash
launchctl bootstrap gui/$(id -u) ~/Library/LaunchAgents/com.incoai.splash.plist
```

## Recommended values

Start `presence_penalty=1.0` (conservative for thinking+tools agent traffic; Qwen's own card recommends 1.5 for *non-thinking* chat). Sweep 1.0 → 1.5 if the loop persists.

**Qwen official recommendations** (from model cards):

- **Thinking mode:** `temperature=1.0`, `top_p=0.95`, `top_k=20`, `min_p=0.0`, `presence_penalty=0.0`, `repetition_penalty=1.0`.
- **Instruct/non-thinking:** `temperature=0.7`, `top_p=0.80`, `top_k=20`, `min_p=0.0`, `presence_penalty=1.5`, `repetition_penalty=1.0`.

**Explicit Qwen warning:** "DO NOT use greedy decoding, as it can lead to performance degradation and **endless repetitions**." And: `presence_penalty` can be raised 0–2 to reduce endless repetitions (but too high causes language mixing).

## When penalties don't help

Penalties "paper over" bad prompts/truncated context rather than fix the input. If a standalone trigger question produces clean output regardless of penalty value, the loop is **context-dependent** — it followed a failed/rejected tool call in a long conversation, not a property of the question itself.

Validation requires reproducing the failure conditions: multi-turn context, tool calls, compaction triggers. One-shot A/B tests cannot prove a penalty prevents the loop if the loop never reproduced under test.

## Doc sources

- **Splash api.md §Sampling:** field names, ranges, mechanics (fetched from `raw.githubusercontent.com/incoai/splash/main/docs/`, Splash 1.8.0).
- **Qwen model cards:** official sampling recommendations (Hugging Face: `Qwen/Qwen3.8-27B`, `Qwen/Qwen3-8B`).
- **OpenCode binary:** recognizes `presence_penalty`/`frequency_penalty` strings but **not** `repeat_penalty` (verified by inspection).