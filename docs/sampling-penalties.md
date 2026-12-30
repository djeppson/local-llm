# Sampling penalties — mechanics and agent-traffic guidance

Sampling penalties shape generation dynamics by rewriting logits before temperature. Different inference servers expose different field names, so a request body must match the API it targets.

## Field names by server

**OpenAI-compatible Chat Completions APIs** use top-level fields whose spelling varies by server implementation. Common OpenAI-compatible APIs use:

- `presence_penalty` [-2, 2]
- `frequency_penalty` [-2, 2]

**Ollama’s OpenAI-compatible `/v1/chat/completions` endpoint** accepts the same top-level `presence_penalty` and `frequency_penalty` fields. Its native `/api/generate` and `/api/chat` endpoints instead carry them inside an `options` object, along with Ollama/llama.cpp’s additional `repeat_penalty` option (not `repetition_penalty`).

The distinction matters when configuring clients. For example, OpenCode exposes `max_completion_tokens` as its client-facing completion setting and forwards Ollama’s sampling controls through its provider `body.options`; Ollama itself uses `num_predict`, not `max_completion_tokens`.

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

### repeat_penalty (Ollama / llama.cpp) and repetition_penalty (other APIs)

Divides a positive logit and multiplies a negative one for **every token of the prompt or of the output so far**. These names refer to the same multiplicative parameter under their respective API spellings:

```
if old_logit > 0: new_logit = old_logit / penalty_value
if old_logit < 0: new_logit = old_logit × penalty_value
```

- **Counts prompt + output tokens** — tool-call syntax, `<think>` markers, earlier reasoning all contribute.
- Multiplicative scaling, not additive.
- Positive value, default 1 (= off). Values > 1 suppress repetition; < 1 encourage it.

## Why a high repeat penalty is risky for agents

Server documentation may warn that a value above 1 can delay tool calls and the end of reasoning and change names copied from the context.

The risk applies to Ollama’s `repeat_penalty` and other APIs’ `repetition_penalty`: they count **prompt** tokens. In agent traffic, the prompt includes:

- Tool-call syntax (JSON, function signatures)
- Prior tool calls and results
- `<think>` markers and reasoning traces
- File paths, variable names, code snippets from context

A high repeat penalty makes all of these *less* likely to appear in the next turn, which:

1. **Delays tool calls** — the model avoids reproducing the tool-call format it saw in the prompt.
1. **Changes copied names** — if the prompt contains `my_function()`, a high penalty makes the model less likely to reproduce that exact identifier.
1. **Delays the end of reasoning** — the model avoids the tokens that signal "thinking is done" because those tokens appeared in earlier turns.

**Result:** the agent gets stuck in meta-reasoning loops, re-deliberating without committing to an action, burning the output-token limit.

## presence_penalty is the safe knob

`presence_penalty` lowers the logit of tokens **already in the output** — it never touches the prompt. This means:

- Tool-call syntax in the prompt is unaffected.
- Names copied from context are unaffected.
- Only the assistant's own generated text is penalized.

Use `presence_penalty` to break verbatim loops without altering prompt-derived tokens. Keep the repeat-control field at its server’s neutral value unless you have a specific reason to tune it.

## Setting penalties

### Per request

For an OpenAI-compatible Chat Completions request, send standard fields at the top level; request values override server defaults where supported:

```json
{
  "model": "...",
  "messages": [],
  "presence_penalty": 1.5,
  "frequency_penalty": 0
}
```

For Ollama’s native API, put the equivalent options inside `options`:

```json
{
  "model": "...",
  "messages": [],
  "options": {
    "presence_penalty": 1.5,
    "frequency_penalty": 0,
    "repeat_penalty": 1.0
  }
}
```

No persistent server configuration is needed for per-request testing.

### Server-wide defaults (Splash)

Set `--sampling-default NAME=VALUE` (repeatable) in the Splash service plist's `ProgramArguments`; requests that omit the field then take that value. Add the following entries to the existing argument array:

```xml
<string>--sampling-default</string>
<string>presence_penalty=1.5</string>
```

Splash rejects invalid values at startup (fail-fast on typos). Use the plist workflow in [`splash-server-workflow.md`](splash-server-workflow.md) to create or recreate the service; do not start a foreground server to apply this setting.

An edited plist needs `bootout` + `bootstrap` — `launchctl kickstart` re-runs the registered job without picking up the change:

```bash
sudo launchctl bootout system/com.incoai.splash.muse
sudo launchctl bootstrap system /Library/LaunchDaemons/com.incoai.splash.muse.plist
```

The plist holds the API key and should be root-owned with mode `600`.

## Recommended values

Start `presence_penalty=1.0` (conservative for thinking+tools agent traffic; Qwen's own card recommends 1.5 for *non-thinking* chat). Sweep 1.0 → 1.5 if the loop persists.

**Qwen official recommendations** (from model cards):

- **Thinking mode:** `temperature=1.0`, `top_p=0.95`, `top_k=20`, `min_p=0.0`, `presence_penalty=0.0`, repeat control neutral.
- **Instruct/non-thinking:** `temperature=0.7`, `top_p=0.80`, `top_k=20`, `min_p=0.0`, `presence_penalty=1.5`, repeat control neutral.

The published recommendations may use either Ollama’s `repeat_penalty` field or another API’s `repetition_penalty` field; both names refer here to the same multiplicative parameter at its neutral value of 1.

**Explicit Qwen warning:** "DO NOT use greedy decoding, as it can lead to performance degradation and **endless repetitions**." And: `presence_penalty` can be raised 0–2 to reduce endless repetitions (but too high causes language mixing).

## When penalties don't help

Penalties "paper over" bad prompts/truncated context rather than fix the input. If a standalone trigger question produces clean output regardless of penalty value, the loop is **context-dependent** — it followed a failed/rejected tool call in a long conversation, not a property of the question itself.

Validation requires reproducing the failure conditions: multi-turn context, tool calls, compaction triggers. One-shot A/B tests cannot prove a penalty prevents the loop if the loop never reproduced under test.

## Doc sources

- **Ollama API reference:** OpenAI-compatible request fields and native `options` objects.
- **Server documentation:** each implementation’s supported penalty names and valid ranges.
- **Client configuration:** distinguish client-facing settings such as `max_completion_tokens` from the provider API’s `num_predict` field.
