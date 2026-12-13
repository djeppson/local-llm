#!/usr/bin/env python3
"""LLM benchmark wrapper — the /llm-bench skill.

Wraps the existing bench.py with the two treatment flags (--no-cache, --cache)
and automatic file naming. Persists results to telemetry/ directory.

Usage:
  /llm-bench --no-cache [--context 64000] [--output 512] [--reasoning-effort low]
  /llm-bench --cache [--context 64000] [--output 512] [--reasoning-effort low]

Treatments:
  --no-cache  Single stream (concurrency=1), unique nonce per request to break prefix caching
  --cache     3-way concurrency (concurrency=3), no nonce (same prompt across requests)

Output:
  telemetry/<provider>-<model>-<treatment>.json
  Example: telemetry/ollama-dj7900-qwen3.8-27b-nocache.json
"""

import argparse
import json
import os
import subprocess
import sys
import time
from pathlib import Path

# Default workload: 64k context, 512 output (the "pressure test")
DEFAULT_CONTEXT = 64_000
DEFAULT_OUTPUT = 512

# Telemetry directory for persisted results
TELEMETRY_DIR = Path(__file__).parent.parent / "telemetry"


def parse_args():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument(
        "--no-cache",
        action="store_true",
        help="single stream, unique nonce per request (simulates multi-user workload)",
    )
    ap.add_argument(
        "--cache",
        action="store_true",
        help="3-way concurrency, no nonce (simulates parallelized subagent work)",
    )
    ap.add_argument(
        "--context",
        type=int,
        default=DEFAULT_CONTEXT,
        help=f"prompt tokens target (default: {DEFAULT_CONTEXT})",
    )
    ap.add_argument(
        "--output",
        type=int,
        default=DEFAULT_OUTPUT,
        help=f"max_completion_tokens (default: {DEFAULT_OUTPUT})",
    )
    ap.add_argument(
        "--reasoning-effort",
        choices=["none", "low", "medium", "high", "xhigh"],
        help="request-level reasoning effort where the server supports it",
    )
    ap.add_argument(
        "--provider",
        help="provider name (e.g., ollama-dj7900); defaults to current provider if set",
    )
    ap.add_argument(
        "--model",
        help="model name (e.g., qwen3.8:27b); defaults to current model if set",
    )
    ap.add_argument(
        "--base-url",
        help="OpenAI-compatible API base URL; defaults to current provider if set",
    )
    ap.add_argument(
        "--api-key-env",
        default="OPENAI_API_KEY",
        help="env var whose value is the bearer API key (default: OPENAI_API_KEY)",
    )
    return ap.parse_args()


def get_configured_provider():
    """Read provider configuration from opencode.json."""
    config_path = Path(__file__).parent.parent / "opencode" / "opencode.json"
    if not config_path.exists():
        return None, None

    with open(config_path) as f:
        config = json.load(f)

    # Get default model if specified
    default_model = config.get("model", "")
    if "/" in default_model:
        provider, model = default_model.split("/", 1)
    else:
        provider, model = None, None

    return provider, model


def get_provider_base_url(provider_name):
    """Get base URL for a provider from opencode.json."""
    config_path = Path(__file__).parent.parent / "opencode" / "opencode.json"
    if not config_path.exists():
        return None
    
    with open(config_path) as f:
        config = json.load(f)
    
    providers = config.get("providers", {})
    if provider_name not in providers:
        return None
    
    provider_config = providers[provider_name]
    settings = provider_config.get("settings", {})
    base_url = settings.get("baseURL", "")
    
    return base_url if base_url else None


def warmup_model(base_url, model, api_key_env="OPENAI_API_KEY"):
    """Send a simple request to warm up the model and avoid measuring cold-start."""
    import urllib.request
    
    headers = {"Content-Type": "application/json"}
    key = os.environ.get(api_key_env)
    if key:
        headers["Authorization"] = f"Bearer {key}"
    
    body = {
        "model": model,
        "messages": [{"role": "user", "content": "hello"}],
        "max_completion_tokens": 1,
    }
    
    req = urllib.request.Request(
        base_url.rstrip("/") + "/chat/completions",
        data=json.dumps(body).encode(),
        headers=headers,
    )
    
    try:
        with urllib.request.urlopen(req, timeout=60) as resp:
            resp.read()  # consume response
        return True
    except Exception:
        return False


def main():
    args = parse_args()

    # Validate treatment flag
    if not args.no_cache and not args.cache:
        print("Error: must specify --no-cache or --cache", file=sys.stderr)
        sys.exit(1)
    if args.no_cache and args.cache:
        print("Error: cannot specify both --no-cache and --cache", file=sys.stderr)
        sys.exit(1)

    # Determine treatment and concurrency
    treatment = "cache" if args.cache else "nocache"
    concurrency = 3 if args.cache else 1

    # Read provider and model from opencode.json if not specified via flags
    config_provider, config_model = get_configured_provider()
    provider = args.provider or config_provider
    model = args.model or config_model

    if not provider or not model:
        print("Error: could not detect provider/model. Use --provider and --model flags, or configure in opencode.json", file=sys.stderr)
        sys.exit(1)

    # Get base URL from provider configuration
    base_url = args.base_url or get_provider_base_url(provider)
    if not base_url:
        print(f"Error: could not detect base URL for provider '{provider}'", file=sys.stderr)
        sys.exit(1)

    # Generate output file name
    # Format: <provider>-<model>-<treatment>.json
    # Model IDs may contain "/" (HF-style names like mlx-community/Qwen4-...);
    # flatten to "-" so the result stays a single file under telemetry().
    safe_model = model.replace("/", "-")
    output_file = TELEMETRY_DIR / f"{provider}-{safe_model}-{treatment}.json"

    # Ensure telemetry directory exists
    TELEMETRY_DIR.mkdir(parents=True, exist_ok=True)
    output_file.parent.mkdir(parents=True, exist_ok=True)

    # Build bench.py command
    # We always use --json to write results, but we also want to see the output
    bench_args = [
        "--base-url", base_url,
        "--model", model,
        "--scenarios", "single,3way",  # always run both scenarios for comparison
        "--context", str(args.context),
        "--output", str(args.output),
        "--concurrency", str(concurrency),
        "--json", str(output_file),
        "--api-key-env", args.api_key_env,
    ]

    if args.reasoning_effort:
        bench_args.extend(["--reasoning-effort", args.reasoning_effort])

    # Run bench.py
    bench_script = Path(__file__).parent.parent / "machine" / "ultravision" / "bench.py"
    if not bench_script.exists():
        print(f"Error: bench.py not found at {bench_script}", file=sys.stderr)
        sys.exit(1)

    print(f"Starting benchmark: {provider}/{model}")
    print(f"  Treatment: {treatment}")
    print(f"  Context: {args.context} tokens, Output: {args.output} tokens, Concurrency: {concurrency}")
    print()
    
    # Warm up the model to avoid measuring cold-start
    print("Warming up model...", flush=True)
    if not warmup_model(base_url, model, args.api_key_env):
        print("Warning: warm-up request failed, continuing anyway", file=sys.stderr)
    print()

    start_time = time.time()
    result = subprocess.run(
        [sys.executable, str(bench_script)] + bench_args,
        capture_output=True,
        text=True,
        check=False,
    )
    elapsed = time.time() - start_time

    # Output results
    if result.returncode != 0:
        print(f"Error: bench.py failed with exit code {result.returncode}", file=sys.stderr)
        print(result.stderr, file=sys.stderr)
        sys.exit(result.returncode)

    # Print raw output from bench.py
    print(result.stdout)

    # Print summary
    print()
    print("=" * 80)
    print("SUMMARY")
    print("=" * 80)
    print(f"  Provider: {provider}")
    print(f"  Model: {model}")
    print(f"  Treatment: {treatment}")
    print(f"  Elapsed: {elapsed:.2f} s")
    print(f"  Results persisted to: {output_file}")

    # Load and display results
    if output_file.exists():
        with open(output_file) as f:
            data = json.load(f)

        # Handle structure with "results" key (array of scenario results)
        if "results" in data:
            results = data["results"]
            if isinstance(results, list):
                # Array format: [{scenario, streams, aggregate}, ...]
                for scenario_result in results:
                    name = scenario_result.get("scenario", "unknown")
                    aggregate = scenario_result.get("aggregate", {})
                    means = aggregate.get("mean_tps_per_stream")
                    if means:
                        print(f"\n{name.upper()}:")
                        print(f"  per-stream: {means:.1f} tok/s")
                        if "sum_tps" in aggregate:
                            print(f"  aggregate: {aggregate['sum_tps']:.1f} tok/s")

        # Extract aggregate metrics
        if "aggregate" in data:
            agg = data["aggregate"]
            if "throughput_tps" in agg:
                print(f"\nThroughput: {agg['throughput_tps']:.1f} tok/s")
            if "total_completion_tokens" in agg:
                print(f"Total tokens: {agg['total_completion_tokens']}")

if __name__ == "__main__":
    main()
