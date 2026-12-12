#!/usr/bin/env python3
"""Decode benchmark — the llm-server §3 workload anchor.

Canonical scenario: N concurrent streams of a ~37k-token context against a
live OpenAI-compatible server, measuring prefill (TTFT) and sustained decode
rate. Written for the baseline measurement and re-pointed at different
server-method candidates (see benchmark handoff, R2) so every method is
measured on the same workload.

Stdlib only (runs on the host box; reaches the server over the LAN).

Usage:
  python3 bench.py --base-url http://ultravision:8000/v1 \
      --model mlx-community/Qwen3.8-27B-4bit \
      [--scenarios single,3way] [--context 37000] [--output 512] \
      [--json out.json] [--api-key-env NAME] \
      [--reasoning-effort none|low|medium|high|xhigh] [--no-thinking]

Acceptance reference (machine/llm-server/README.md §3, Ultra 27B-class 4-bit):
  single @37k  ~40–46 tok/s decode, cold 37k prefill ~25–30 s
  3-way  @37k  ~22–28 tok/s each, aggregate ~70–80 tok/s
"""

import argparse
import json
import os
import sys
import threading
import time
import urllib.error
import urllib.request

# Realistic prose, tiled until the tokenizer hits the context target.
FILLER = """\
For autoregressive generation, each output token requires reading the entire
model from DRAM. Generation is memory-bandwidth-bound, not compute-bound.
The per-token cost on a 27B model at 4-bit with a 37k-token context is a
read of roughly 23.5 GB versus a fraction of a gigaflop of compute, so the
math finishes long before the read does, and extra compute is wasted for
generation. The bandwidth ceiling is simply bandwidth divided by the model
bytes plus the KV cache bytes, and in practice real efficiency lands at about
seventy percent of the raw ceiling once scheduling and kernel overheads are
counted. Extra bandwidth buys a proportional amount of throughput for a
bandwidth-bound model, which is why the chosen machine underwrites the 1,200
gigabyte per second tier rather than raw compute, and why the plan's
acceptance scenarios are expressed in per-stream and aggregate tokens per
second at a fixed context length.
Prefill is the other bound. Long-context prefill is compute-heavy because
every new prompt token attends to every token already in the sequence, and
dense 27B models on the Ultra class are measured around thirteen hundred to
fifteen hundred prefill tokens per second in the fifteen to sixty thousand
token range. Hybrid attention designs change the economics: a model in which
most layers keep a constant-size recurrent state instead of a growing KV
cache shrinks the per-stream memory footprint by roughly an order of
magnitude, which is what makes three concurrent long-context streams fit in
unified memory at all, and it is the reason the plan expects a favourable
measurement rather than the dense-model interpolation.
The workload being benchmarked is agent decode: several concurrent
sessions, each carrying a large prompt context, each producing a
moderate-length answer. The model under test is a hybrid-reasoning model:
a request may spend its whole completion budget on internal reasoning
tokens (the 2026-12-12 first run did — `finish_reason: length` with zero
visible content), in which case the reported rate is a conservative,
thinking-inclusive number rather than the agent-content decode rate the
§3 acceptance estimates. The thinking-vs-content split is the thing to
resolve on re-run (see benchmark handoff,
"Telemetry baseline").
"""

INSTRUCTION = (
    "\n\nThe text above is a reference document. Summarize it in exactly "
    "five short bullet points, one line each."
)


def request_headers(api_key_env):
    """Auth headers: bearer key read from an env var, never the command line."""
    headers = {"Content-Type": "application/json"}
    key = os.environ.get(api_key_env) if api_key_env else None
    if key:
        headers["Authorization"] = f"Bearer {key}"
    return headers


def reasoning_controls(args):
    """Request keys that steer the thinking-vs-content split.

    Server-specific and best-effort: both keys are honored by servers that
    support reasoning controls. Merged into every request body so the probe
    and the streams see identical controls.
    """
    controls = {}
    if getattr(args, "reasoning_effort", None):
        controls["reasoning_effort"] = args.reasoning_effort
    if getattr(args, "no_thinking", False):
        controls["chat_template_kwargs"] = {"enable_thinking": False}
    return controls


def http_json(base_url, path, body, timeout=1800, headers=None):
    req = urllib.request.Request(
        base_url.rstrip("/") + path,
        data=json.dumps(body).encode(),
        headers=headers or {"Content-Type": "application/json"},
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return resp.status, json.loads(resp.read().decode())
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read().decode() or "{}")


def probe_tokens_per_char(base_url, model, controls, headers, probe_chars=20_000):
    """One cheap request to calibrate the Qwen tokenizer for this prompt."""
    text = FILLER * (probe_chars // len(FILLER) + 1)
    text = text[:probe_chars]
    status, data = http_json(
        base_url,
        "/chat/completions",
        {
            "model": model,
            "messages": [{"role": "user", "content": text}],
            "max_completion_tokens": 1,
            **controls,
        },
        headers=headers,
    )
    if status != 200:
        raise RuntimeError(f"probe failed: HTTP {status}: {str(data)[:300]}")
    prompt_tokens = data["usage"]["prompt_tokens"]
    return prompt_tokens / len(text)


def run_stream(base_url, model, prompt, max_tokens, label, controls, headers):
    body = {
        "model": model,
        "messages": [{"role": "user", "content": prompt}],
        "max_completion_tokens": max_tokens,
        "stream": True,
        "stream_options": {"include_usage": True},
        **controls,
    }
    req = urllib.request.Request(
        base_url.rstrip("/") + "/chat/completions",
        data=json.dumps(body).encode(),
        headers=headers,
    )
    out = {
        "label": label,
        "ok": False,
        "ttft_s": None,
        "decode_s": None,
        "wall_s": None,
        "prompt_tokens": None,
        "completion_tokens": None,
        "reasoning_tokens": None,
        "decode_tps": None,
        "finish_reason": None,
        "error": None,
    }
    try:
        t0 = time.monotonic()
        first, last = None, None
        with urllib.request.urlopen(req, timeout=3600) as resp:
            for raw in resp:
                line = raw.decode("utf-8", "replace").strip()
                if not line.startswith("data:"):
                    continue
                payload = line[len("data:"):].strip()
                if payload == "[DONE]":
                    break
                chunk = json.loads(payload)
                choices = chunk.get("choices") or [{}]
                delta = choices[0].get("delta") or {}
                if delta.get("content") or delta.get("reasoning"):
                    now = time.monotonic()
                    first = first if first is not None else now
                    last = now
                if chunk.get("usage"):
                    out["prompt_tokens"] = chunk["usage"].get("prompt_tokens")
                    out["completion_tokens"] = chunk["usage"].get("completion_tokens")
                    details = chunk["usage"].get("completion_tokens_details") or {}
                    out["reasoning_tokens"] = details.get("reasoning_tokens")
                reason = choices[0].get("finish_reason")
                if reason:
                    out["finish_reason"] = reason
        end = time.monotonic()
    except Exception as e:  # noqa: BLE001 — report any failure, keep going
        out["error"] = f"{type(e).__name__}: {e}"
        out["wall_s"] = round(time.monotonic() - t0, 2) if "t0" in dir() else None
        return out
    out["wall_s"] = round(end - t0, 2)
    if first is not None:
        out["ttft_s"] = round(first - t0, 3)
    if first is not None and last is not None:
        out["decode_s"] = round(last - first, 3)
    n = out["completion_tokens"]
    if out["decode_s"] and out["decode_s"] > 0 and n and n > 2:
        out["decode_tps"] = round((n - 1) / out["decode_s"], 1)
    out["ok"] = out["decode_tps"] is not None and out["error"] is None
    return out


def scenario(args, prompt, label_prefix):
    n = args.concurrency if args.scenario == "3way" else 1
    controls = reasoning_controls(args)
    headers = request_headers(args.api_key_env)
    results = [None] * n
    lock = threading.Lock()

    def worker(i):
        # Add a unique nonce to each stream to break prefix caching.
        # Without this, identical prompts across streams create cache hits
        # that don't reflect real-world concurrent load.
        import uuid
        nonce = uuid.uuid4().hex[:8]
        unique_prompt = f"[{nonce}]\n\n{prompt}"
        r = run_stream(
            args.base_url, args.model, unique_prompt, args.output, f"{label_prefix}-{i + 1}",
            controls, headers,
        )
        with lock:
            results[i] = r

    threads = [threading.Thread(target=worker, args=(i,)) for i in range(n)]
    t0 = time.monotonic()
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    wall = round(time.monotonic() - t0, 2)
    good = [r for r in results if r["ok"]]
    per = [r["decode_tps"] for r in good]
    sum_rates = round(sum(per), 1) if per else None
    toks = sum(r["completion_tokens"] or 0 for r in good)
    return {
        "scenario": args.scenario,
        "wall_s": wall,
        "streams": results,
        "aggregate": {
            "streams_ok": len(good),
            "mean_tps_per_stream": round(sum(per) / len(per), 1) if per else None,
            "sum_tps": sum_rates,
            "total_completion_tokens": toks,
            "throughput_tps": round(toks / wall, 1) if wall and toks else None,
        },
    }


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--base-url", required=True)
    ap.add_argument("--model", required=True)
    ap.add_argument("--scenarios", default="single,3way")
    ap.add_argument("--context", type=int, default=37_000, help="prompt tokens target")
    ap.add_argument("--output", type=int, default=512, help="max_completion_tokens")
    ap.add_argument("--concurrency", type=int, default=3)
    ap.add_argument("--json", help="also write results to this file")
    ap.add_argument("--prompt-chars", type=int, default=0,
                    help="skip 37k build; use this many filler chars (smoke tests)")
    ap.add_argument("--api-key-env", default="OPENAI_API_KEY",
                    help="env var whose value is the bearer API key "
                         "(default: OPENAI_API_KEY; empty/unset = no auth header)")
    ap.add_argument("--reasoning-effort",
                    choices=["none", "low", "medium", "high", "xhigh"],
                    help="request-level reasoning effort where the server supports it "
                         "(none = disable thinking, content only)")
    ap.add_argument("--no-thinking", action="store_true",
                    help="template-level switch: disable thinking tokens (content only)")
    args = ap.parse_args()
    args.scenario = None  # set per-iteration

    controls = reasoning_controls(args)
    headers = request_headers(args.api_key_env)
    tpc = probe_tokens_per_char(args.base_url, args.model, controls, headers)
    if args.prompt_chars:
        prompt = FILLER * (args.prompt_chars // len(FILLER) + 1)
        prompt = prompt[: args.prompt_chars] + INSTRUCTION
    else:
        target = max(args.context - 60, 1000)  # 60 ≈ chat-template overhead
        prompt = FILLER * (int(target / tpc) + 1)
        prompt = prompt[: int(target / tpc)] + INSTRUCTION

    report = {
        "date": time.strftime("%Y-%m-%d %H:%M:%S %Z"),
        "base_url": args.base_url,
        "model": args.model,
        "tokens_per_char": round(tpc, 4),
        "prompt_chars": len(prompt),
        "max_output_tokens": args.output,
        "controls": controls,
        "results": [],
    }

    for name in args.scenarios.split(","):
        name = name.strip()
        if not name:
            continue
        args.scenario = name
        print(f"== scenario {name} ==", flush=True)
        result = scenario(args, prompt, name)
        result["prompt_chars"] = len(prompt)
        report["results"].append(result)
        agg = result["aggregate"]
        for s in result["streams"]:
            line = (
                f"  {s['label']}: ttft={s['ttft_s']}s decode={s['decode_s']}s "
                f"prompt={s['prompt_tokens']} completion={s['completion_tokens']} "
                f"(reasoning={s['reasoning_tokens']}) tps={s['decode_tps']} "
                f"finish={s['finish_reason']}"
            )
            if s["error"]:
                line += f" ERROR {s['error']}"
            print(line, flush=True)
        print(
            f"  aggregate: ok={agg['streams_ok']} mean/stream={agg['mean_tps_per_stream']} "
            f"sum={agg['sum_tps']} tok/s wall={result['wall_s']}s "
            f"throughput={agg['throughput_tps']} tok/s",
            flush=True,
        )

    text = json.dumps(report, indent=2)
    print(text)
    if args.json:
        with open(args.json, "w") as f:
            f.write(text + "\n")
        print(f"wrote {args.json}")
    if not all(s["ok"] for r in report["results"] for s in r["streams"]):
        sys.exit(2)


if __name__ == "__main__":
    main()
