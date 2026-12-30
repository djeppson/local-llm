#!/usr/bin/env python3
"""Run a parameterized concurrent chat-completions benchmark.

The script uses curl for HTTP and ThreadPoolExecutor for real client-side
concurrency. It understands both Splash and Ollama OpenAI-compatible streams.
"""

import argparse
import json
import os
import subprocess
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass
from pathlib import Path
from typing import Optional


TOPICS = (
    "microservices-authentication-flow",
    "websocket-real-time-communication-system",
    "api-gateway-patterns",
    "distributed-cache-strategies",
    "event-driven-architecture",
    "concurrency-control-mechanisms",
)

SECTION_PARAGRAPHS = (
    "This area requires careful analysis because it involves complex system interactions.",
    "The implementation patterns we present here reflect best practices encountered in real-world deployments.",
    "When evaluating these approaches, consider both computational efficiency and maintenance overhead.",
    "From an architectural perspective, this structuring enables clear separation of concerns.",
    "Future extensions should adhere strictly to these established patterns to maintain consistency.",
)

STATUS_MARKER = "__BENCHMARK_HTTP_STATUS__:"
PRINT_LOCK = threading.Lock()


@dataclass
class Result:
    lane: int
    round: int
    ok: bool = False
    error: str = ""
    wall_s: float = 0.0
    ttft_s: Optional[float] = None
    decode_s: Optional[float] = None
    queue_s: Optional[float] = None
    prompt_tokens: int = 0
    completion_tokens: int = 0
    words: int = 0
    server_ttft_s: Optional[float] = None
    server_decode_s: Optional[float] = None
    decode_tokens_per_s: Optional[float] = None
    prompt_tokens_per_s: Optional[float] = None


def positive_int(value: str) -> int:
    try:
        number = int(value)
    except ValueError as exc:
        raise argparse.ArgumentTypeError("must be an integer") from exc
    if number < 1:
        raise argparse.ArgumentTypeError("must be at least 1")
    return number


def positive_float(value: str) -> float:
    try:
        number = float(value)
    except ValueError as exc:
        raise argparse.ArgumentTypeError("must be a number") from exc
    if number <= 0:
        raise argparse.ArgumentTypeError("must be greater than 0")
    return number


def large_prompt(topic: str, lane: int, round_number: int, context_size: int) -> str:
    """Build a deterministic prompt with approximately context_size tokens."""
    target_words = max(32, int(context_size * 0.75))
    header = (
        f"# {topic.upper()}\n\n"
        "Provide detailed analysis covering core concepts, architecture, trade-offs, "
        "pitfalls, and specific code samples.\n\n"
        f"Lane: {lane + 1}; round: {round_number + 1}.\n\n"
    )
    sections = (
        "Architecture Overview",
        "Data Flow Patterns",
        "Security Considerations",
        "Performance Optimization",
        "Fault Tolerance Strategies",
        "API Design Principles",
        "Microservices Coordination",
        "Real-time Communication Protocols",
    )
    chunks = [header]
    word_count = len(header.split())
    section_number = 0
    while word_count < target_words:
        section_number += 1
        title = sections[(section_number - 1) % len(sections)]
        paragraphs = " ".join(SECTION_PARAGRAPHS)
        section = f"## Section {section_number}: {title}\n\n{paragraphs}\n\n"
        chunks.append(section)
        word_count += len(section.split())
    chunks.append("\n---\n\nSummarize the important trade-offs and recommendations.\n")
    return "".join(chunks)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Benchmark concurrent chat completions with streaming metrics."
    )
    parser.add_argument("--endpoint", required=True, help="Chat completions URL")
    parser.add_argument("--model", required=True, help="Served model identifier")
    parser.add_argument("--lanes", type=positive_int, default=1, help="Concurrent workers")
    parser.add_argument("--rounds", type=positive_int, default=1, help="Rounds per lane")
    prompt_group = parser.add_mutually_exclusive_group()
    prompt_group.add_argument("--prompt", help="Custom prompt; {lane} and {round} are replaced")
    prompt_group.add_argument("--prompt-file", type=Path, help="Read the prompt from a file")
    parser.add_argument(
        "--context-size",
        type=positive_int,
        default=65536,
        help="Approximate tokens in each generated built-in prompt (default: 65536)",
    )
    parser.add_argument(
        "--output-tokens",
        type=positive_int,
        default=8192,
        help="Requested maximum completion tokens (default: 8192)",
    )
    parser.add_argument(
        "--timeout",
        type=positive_float,
        default=1800,
        help="Per-request curl timeout in seconds (default: 1800)",
    )
    parser.add_argument(
        "--api-key-env",
        default="SPLASH_API_KEY",
        help="Environment variable containing the bearer key (default: SPLASH_API_KEY)",
    )
    parser.add_argument("--temperature", type=float, default=0.7)
    return parser.parse_args()


def make_prompt(args: argparse.Namespace, lane: int, round_number: int) -> str:
    if args.prompt_file is not None:
        base_prompt = args.prompt_file.read_text(encoding="utf-8")
    elif args.prompt is not None:
        base_prompt = args.prompt
    else:
        topic = TOPICS[lane % len(TOPICS)]
        base_prompt = large_prompt(topic, lane, round_number, args.context_size)
    return base_prompt.replace("{lane}", str(lane + 1)).replace("{round}", str(round_number + 1))


def error_message(event: dict) -> str:
    error = event.get("error")
    if isinstance(error, dict):
        return str(error.get("message") or error)
    return str(error)


def merge_dict(target: dict, source: dict) -> None:
    """Merge nested stream fields without discarding earlier metric groups."""
    for key, value in source.items():
        if isinstance(value, dict) and isinstance(target.get(key), dict):
            merge_dict(target[key], value)
        else:
            target[key] = value


def apply_event(event: dict, usage: dict, timings: dict, metrics: dict, output_parts: list) -> bool:
    """Collect usage, timings, metrics, and output; report whether output arrived."""
    for field, target in (("usage", usage), ("timings", timings), ("metrics", metrics)):
        value = event.get(field)
        if isinstance(value, dict):
            merge_dict(target, value)
    has_output = False
    for choice in event.get("choices", []):
        delta = choice.get("delta") or choice.get("message") or {}
        texts = [delta.get(field) for field in ("content", "reasoning_content", "reasoning")]
        if choice.get("text"):
            texts.append(choice["text"])
        for text in texts:
            if isinstance(text, str) and text:
                output_parts.append(text)
                has_output = True
    return has_output


def send_request(task: dict, args: argparse.Namespace) -> Result:
    lane = task["lane"]
    round_number = task["round"]
    result = Result(lane=lane, round=round_number)
    prompt = make_prompt(args, lane, round_number)
    payload = {
        "model": args.model,
        "messages": [{"role": "user", "content": prompt}],
        "temperature": args.temperature,
        "max_completion_tokens": args.output_tokens,
        "stream": True,
        "stream_options": {"include_usage": True},
    }
    payload_text = json.dumps(payload)

    command = [
        "curl",
        "-sS",
        "-N",
        "--max-time",
        str(args.timeout),
        "--request",
        "POST",
        args.endpoint,
        "-H",
        "Content-Type: application/json",
        "--data-binary",
        "@-",
    ]
    api_key = os.environ.get(args.api_key_env)
    if api_key:
        command.extend(["-H", f"Authorization: Bearer {api_key}"])
    command.extend(["-w", f"\n{STATUS_MARKER}%{{http_code}}\n"])

    output_parts = []
    raw_lines = []
    raw_body_lines = []
    usage = {}
    timings = {}
    metrics = {}
    first_token_at = None
    http_status = None
    process = None
    parse_error = None
    saw_sse = False
    sse_data = []
    stderr = ""
    return_code = -1
    started = time.monotonic()

    def consume_event(event: dict) -> None:
        nonlocal parse_error, first_token_at
        if not isinstance(event, dict):
            parse_error = parse_error or "response event is not a JSON object"
            return
        if event.get("error"):
            parse_error = parse_error or f"server error: {error_message(event)}"
            return
        if apply_event(event, usage, timings, metrics, output_parts) and first_token_at is None:
            first_token_at = time.monotonic()

    def dispatch_sse() -> None:
        nonlocal parse_error, sse_data
        if not sse_data:
            return
        data = "\n".join(sse_data)
        sse_data = []
        if data == "[DONE]":
            return
        try:
            event = json.loads(data)
        except json.JSONDecodeError as exc:
            parse_error = parse_error or f"invalid SSE JSON: {exc}"
            return
        consume_event(event)

    try:
        process = subprocess.Popen(
            command,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            bufsize=1,
        )
        process.stdin.write(payload_text)
        process.stdin.close()
        for line in process.stdout:
            if line.startswith(STATUS_MARKER):
                status_text = line[len(STATUS_MARKER):].strip()
                http_status = status_text.split()[0] if status_text else None
                continue
            raw_lines.append(line.rstrip())
            if len(raw_lines) > 20:
                raw_lines.pop(0)
            stripped = line.lstrip()
            if stripped.startswith("data:"):
                saw_sse = True
                sse_data.append(stripped[5:].strip())
            elif not line.strip() and saw_sse:
                dispatch_sse()
            elif saw_sse:
                continue
            else:
                raw_body_lines.append(line)
        if saw_sse and sse_data:
            dispatch_sse()
        if not saw_sse:
            raw_body = "".join(raw_body_lines).strip()
            if raw_body:
                try:
                    event = json.loads(raw_body)
                except json.JSONDecodeError as exc:
                    parse_error = parse_error or f"invalid JSON response: {exc}"
                else:
                    consume_event(event)
    except Exception as exc:
        parse_error = parse_error or f"{type(exc).__name__}: {exc}"
        if process is not None and process.poll() is None:
            process.kill()
    finally:
        if process is not None:
            if process.poll() is None:
                try:
                    process.wait(timeout=args.timeout + 5)
                except subprocess.TimeoutExpired:
                    process.kill()
                    parse_error = parse_error or f"request exceeded {args.timeout + 5} seconds"
            stderr = process.stderr.read()
            return_code = process.wait()
            for pipe in (process.stdin, process.stdout, process.stderr):
                if pipe is not None and not pipe.closed:
                    pipe.close()

    result.wall_s = time.monotonic() - started
    if first_token_at is not None:
        result.ttft_s = first_token_at - started
        result.decode_s = max(0.0, result.wall_s - result.ttft_s)

    if return_code != 0:
        detail = stderr.strip() or " ".join(raw_lines)[-500:]
        curl_error = f"curl exit {return_code}: {detail}"
        parse_error = f"{curl_error}; {parse_error}" if parse_error else curl_error
    if http_status is None:
        parse_error = parse_error or "missing HTTP status"
    elif http_status != "200":
        status_error = f"HTTP {http_status}"
        parse_error = f"{status_error}; {parse_error}" if parse_error else status_error
    if parse_error:
        result.error = parse_error
        return result

    result.prompt_tokens = usage.get("prompt_tokens", 0) or 0
    result.completion_tokens = usage.get("completion_tokens", 0) or 0
    result.words = len("".join(output_parts).split())
    if not usage and not output_parts and not timings and not metrics:
        result.error = "empty or unrecognized response"
        return result

    request_latency = metrics.get("request_latency", {})
    if not isinstance(request_latency, dict):
        request_latency = {}
    queue_ms = request_latency.get("queue_to_start_ms")
    if queue_ms is None:
        queue_ms = request_latency.get("queue_ms")
    if queue_ms is None:
        queue_ms = metrics.get("queue_to_start_ms", metrics.get("queue_ms"))
    if queue_ms is not None:
        result.queue_s = queue_ms / 1000

    if request_latency.get("ttft_ms") is not None:
        result.server_ttft_s = request_latency["ttft_ms"] / 1000
    elif metrics.get("ttft_ms") is not None:
        result.server_ttft_s = metrics["ttft_ms"] / 1000

    if request_latency.get("first_token_to_done_ms") is not None:
        result.server_decode_s = request_latency["first_token_to_done_ms"] / 1000
    elif request_latency.get("decode_ms") is not None:
        result.server_decode_s = request_latency["decode_ms"] / 1000
    elif timings.get("predicted_ms") is not None:
        result.server_decode_s = timings["predicted_ms"] / 1000

    if timings.get("predicted_per_second") is not None and timings["predicted_per_second"] > 0:
        result.decode_tokens_per_s = timings["predicted_per_second"]
    elif result.server_decode_s and result.server_decode_s > 0 and result.completion_tokens > 0:
        result.decode_tokens_per_s = result.completion_tokens / result.server_decode_s
    elif result.decode_s and result.decode_s > 0 and result.completion_tokens > 0:
        result.decode_tokens_per_s = result.completion_tokens / result.decode_s

    if timings.get("prompt_per_second") is not None:
        result.prompt_tokens_per_s = timings["prompt_per_second"]

    result.ok = True
    return result


def run_lane(lane: int, args: argparse.Namespace) -> list:
    """Run one lane's rounds sequentially while other lanes run concurrently."""
    results = []
    for round_number in range(args.rounds):
        try:
            result = send_request({"lane": lane, "round": round_number}, args)
        except Exception as exc:
            result = Result(
                lane=lane,
                round=round_number,
                error=f"worker request failed: {type(exc).__name__}: {exc}",
            )
        results.append(result)
        print_result(result)
    return results


def optional_seconds(value: Optional[float]) -> str:
    return f"{value:.2f}s" if value is not None else "n/a"


def print_result(result: Result) -> None:
    label = f"[lane {result.lane + 1}, round {result.round + 1}]"
    if result.error:
        with PRINT_LOCK:
            print(f"{label} ERROR: {result.error}", file=sys.stderr, flush=True)
        return
    decode_rate = (
        f"{result.decode_tokens_per_s:.1f} tok/s"
        if result.decode_tokens_per_s is not None
        else "n/a tok/s"
    )
    with PRINT_LOCK:
        print(
            f"{label} OK | wall={result.wall_s:.2f}s "
            f"ttft={optional_seconds(result.ttft_s)} "
            f"server_ttft={optional_seconds(result.server_ttft_s)} "
            f"decode={optional_seconds(result.decode_s)} "
            f"server_decode={optional_seconds(result.server_decode_s)} "
            f"decode_rate={decode_rate} queue={optional_seconds(result.queue_s)} | "
            f"words={result.words} completion_tokens={result.completion_tokens}",
            flush=True,
        )


def mean(values: list) -> Optional[float]:
    values = [value for value in values if value is not None]
    return sum(values) / len(values) if values else None


def format_metric(value: Optional[float], unit: str) -> str:
    return f"{value:.2f} {unit}" if value is not None else "n/a"


def print_summary(results: list, total_wall_s: float, task_count: int, lanes: int) -> None:
    successful = [result for result in results if result.ok]
    failed = [result for result in results if not result.ok]
    total_words = sum(result.words for result in successful)
    total_completion_tokens = sum(result.completion_tokens for result in successful)
    aggregate_words = total_words / total_wall_s if total_wall_s > 0 else 0.0
    aggregate_tokens = total_completion_tokens / total_wall_s if total_wall_s > 0 else 0.0

    print("\n=== Aggregate metrics ===")
    print(f"Requests: {len(successful)}/{task_count} succeeded; {len(failed)} failed")
    print(f"Wall time: {total_wall_s:.2f}s")
    print(f"Output: {total_words:,} words; {total_completion_tokens:,} completion tokens")
    print(f"Aggregate throughput: {aggregate_words:.1f} words/s; {aggregate_tokens:.1f} tokens/s")
    print(f"Mean client TTFT: {format_metric(mean([r.ttft_s for r in successful]), 's')}")
    print(f"Mean server TTFT: {format_metric(mean([r.server_ttft_s for r in successful]), 's')}")
    print(f"Mean client decode latency: {format_metric(mean([r.decode_s for r in successful]), 's')}")
    print(f"Mean server decode latency: {format_metric(mean([r.server_decode_s for r in successful]), 's')}")
    print(f"Mean decode throughput: {format_metric(mean([r.decode_tokens_per_s for r in successful]), 'tokens/s')}")
    print(f"Mean prompt throughput: {format_metric(mean([r.prompt_tokens_per_s for r in successful]), 'tokens/s')}")
    queue_values = [r.queue_s for r in successful if r.queue_s is not None]
    print(
        f"Queueing: mean={format_metric(mean(queue_values), 's')} "
        f"max={format_metric(max(queue_values) if queue_values else None, 's')}"
    )
    print("Per-lane results:")
    for lane in range(lanes):
        lane_results = [result for result in successful if result.lane == lane]
        if lane_results:
            lane_queue_values = [r.queue_s for r in lane_results if r.queue_s is not None]
            print(
                f"  Lane {lane + 1}: requests={len(lane_results)} "
                f"words={sum(r.words for r in lane_results)} "
                f"mean_decode={format_metric(mean([r.decode_s for r in lane_results]), 's')} "
                f"mean_queue={format_metric(mean(lane_queue_values), 's')}"
            )
    if failed:
        print("Failed requests:")
        for result in failed:
            print(f"  Lane {result.lane + 1}, round {result.round + 1}: {result.error}")


def main() -> int:
    args = parse_args()
    if args.prompt_file is not None and not args.prompt_file.is_file():
        print(f"prompt file not found: {args.prompt_file}", file=sys.stderr)
        return 2
    task_count = args.lanes * args.rounds
    print(
        f"Benchmark: {args.endpoint}\n"
        f"Model: {args.model}\n"
        f"Work: {args.lanes} lanes x {args.rounds} rounds = {task_count} requests\n"
        f"Prompt: {'file' if args.prompt_file else 'custom' if args.prompt else f'generated ~{args.context_size} tokens'}\n"
        f"Output limit: {args.output_tokens} tokens; timeout: {args.timeout}s"
    )
    results = []
    total_start = time.monotonic()
    with ThreadPoolExecutor(max_workers=args.lanes) as executor:
        futures = {executor.submit(run_lane, lane, args): lane for lane in range(args.lanes)}
        for future in as_completed(futures):
            lane = futures[future]
            try:
                lane_results = future.result()
            except Exception as exc:
                lane_results = [
                    Result(lane=lane, round=round_number, error=f"worker failed: {exc}")
                    for round_number in range(args.rounds)
                ]
                for result in lane_results:
                    print_result(result)
            results.extend(lane_results)
    total_wall_s = time.monotonic() - total_start
    results.sort(key=lambda result: (result.lane, result.round))
    print_summary(results, total_wall_s, task_count, args.lanes)
    return 1 if any(not result.ok for result in results) else 0


if __name__ == "__main__":
    sys.exit(main())
