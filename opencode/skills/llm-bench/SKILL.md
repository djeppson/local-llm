---
name: llm-bench
description: Benchmark LLM inference performance across providers and models. Use when testing model throughput, latency, or comparing hardware performance.
---

# LLM Benchmark

Benchmark LLM inference performance across different providers and models. Measures both raw infrastructure throughput and end-to-end agent task completion time.

## Usage

```
/llm-bench --no-cache
/llm-bench --cache
```

## Treatments

### --no-cache
- **Simulates**: Multi-user workload (one user sending a request)
- **Concurrency**: Single stream (concurrency=1)
- **Mechanism**: Unique nonce per request to break prefix caching
- **Measures**: "Cold" performance — model processes full prompt every time, no KV cache reuse

### --cache
- **Simulates**: Parallelized subagent work (multiple agents working on the same task)
- **Concurrency**: 3-way (concurrency=3)
- **Mechanism**: No nonce (same prompt across requests, cache hits)
- **Measures**: "Warm" performance — model can reuse cached context

## Flags

### Required
- `--no-cache` or `--cache` — choose the treatment

### Optional
- `--context <tokens>` — prompt tokens target (default: 64,000)
- `--output <tokens>` — max_completion_tokens (default: 512)
- `--reasoning-effort <level>` — reasoning controls (none, low, medium, high, xhigh)
- `--provider <name>` — provider name (e.g., ollama-dj7900); defaults to current provider
- `--model <name>` — model name (e.g., qwen3.8:27b); defaults to current model
- `--base-url <url>` — OpenAI-compatible API base URL; defaults to current provider
- `--api-key-env <name>` — env var whose value is the bearer API key (default: OPENAI_API_KEY)

## Output

Results are persisted to `telemetry/<provider>-<model>-<treatment>.json`

Example: `telemetry/ollama-dj7900-qwen3.8-27b-nocache.json`

## Examples

### Benchmark qwen3.8:27b on dj7900 with no caching
```
/llm-bench --no-cache --provider ollama-dj7900 --model qwen3.8:27b
```

### Benchmark qwen4:35b-a3b on ultravision with caching
```
/llm-bench --cache --provider ollama-ultravision --model qwen4:35b-a3b
```

### Custom context length
```
/llm-bench --no-cache --context 37000 --output 512
```

### With reasoning controls
```
/llm-bench --cache --reasoning-effort high
```

## Implementation

The skill wraps the existing `bench.py` script with the two treatment flags and automatic file naming.

**Wrapper script**: `bin/llm-bench.py`
**Underlying benchmark**: `machine/ultravision/bench.py`

## Workflow

1. **Choose a treatment**: `--no-cache` or `--cache`
2. **Optionally specify provider/model**: or use current provider/model
3. **Run the benchmark**: the skill runs bench.py with the right arguments
4. **Persist results**: results are saved to telemetry/ directory
5. **Display summary**: the skill shows key metrics (tok/s, TTFT, etc.)

## Comparison

To compare performance between two machines:

1. Run benchmark on machine A: `/llm-bench --no-cache --provider ollama-dj7900 --model qwen3.8:27b`
2. Run benchmark on machine B: `/llm-bench --no-cache --provider ollama-ultravision --model qwen3.8:27b`
3. Compare the JSON files in telemetry/ directory

## Acceptance Reference

From `machine/llm-server/README.md` §3 (Ultra 27B-class 4-bit):
- **Single @37k**: ~40–46 tok/s decode, cold 37k prefill ~25–30 s
- **3-way @37k**: ~22–28 tok/s each, aggregate ~70–80 tok/s

These are the expected performance ranges for a 27B model at 4-bit on the Ultra class.