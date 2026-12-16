# Handoff: Arena Skill Design

**Goal:** Create an "arena" skill that enables systematic model/engine comparison and performance benchmarking across multiple LLM providers (Ollama-hosted models, cloud APIs).

## State

✅ **Completed:** Proof-of-concept exploration demonstrating multi-model concurrent execution via OpenCode subagent orchestration pattern. Validated approach works with 7+ distinct models running in parallel sessions, returning structured responses for comparison.

🔄 **Next:** Define architecture decisions before implementation—specifically: scope boundaries, metric definitions, output format standardization, and configuration strategy (global vs project-local).

---

## Key Decisions Made

### Architecture Pattern
- Use `general` agent type from built-in OpenCode agents
- Each "competitor" gets its own child session with unique numbered identifier (#1-20 tested successfully)
- Concurrent launching pattern: fire all requests without waiting for completion, let them run independently in background
- Return results as soon as each completes (streaming-style response collection)

### Model Discovery Strategy
The POC dynamically discovered available models by querying `/api/tags` endpoint on localhost:11434. Found 7 chat models excluding embedding-only models like nomic-embed-text. Future versions could support:
- Automatic discovery from configured Ollama instance(s)
- Explicit whitelist configuration per-project
- Hybrid: discover + filter by capability tags (tools, thinking, vision)

---

## Unresolved Questions (Must Resolve Before Implementation)

### Question 3: Scope Boundaries
What exactly does "arena" mean? Options considered:

a) Human-readable multi-model output — user asks one question → fans out to N models → returns all responses for manual comparison  
b) Automated evaluation harness — define metrics (accuracy, latency, cost), programmatic scoring and regression testing  
c) Benchmark suite — pre-built test cases with expected outputs, automatic grading over time  
d) Playground/demo tool — interactive UI where users try prompts across models, share results publicly  

User leaning toward **(b)** primary with potential (a) emerging as consequence based on mode selection instructions within the skill itself.

### Question 4: Configuration Location
Where should this live?

a) Global OpenCode agent (`~/.config/opencode/agents/arena.md`) — accessible anywhere  
b) Project-local subagent definition (`.opencode/agents/benchmark.md`) — tied to repo context  
c) Standalone CLI/tool outside OpenCode entirely  
d) MCP server exposing "run_competition" as callable tool  

No decision yet. Depends on whether this is meant to be personal utility, team-shared tool, or general-purpose OpenCode feature.

---

## Technical Constraints Identified

From environment inspection:
- Local llm host runs docker/podman-compose stack at `/root/projects/local-llm`
- Ollama API exposed on `localhost:11434` with JSON tag listing endpoint
- Models include mix of sizes (3B to 27B params), quantization levels (Q4_K_M, Q6_K, Q2_0), contexts (128k-256k tokens)
- Current GPU capacity unknown but successful concurrent execution suggests reasonable headroom for 20 simultaneous requests

---

## Suggested Skills

For next agent continuing this work:

1. **grill-me** — Continue probing requirements until shared understanding achieved. User explicitly requested deep questioning to resolve ambiguity around arena functionality.

2. **handoff-lifecycle** — Manage this handoff through digestion phase (checklist, exit gate review, cleanup).

3. **deep-code-review** — When implementation begins, ensure adversarial lens applied especially around resource limits, error handling, and timeout scenarios.

---

## Files Referenced

Not applicable yet—no code written during POC phase. Future artifacts will likely include:
- Agent definition markdown file(s)
- Configuration schema (JSON/YAML for model filtering options)
- Example usage patterns in documentation
- Possibly wrapper scripts if going route C (standalone CLI)

---

*Last updated: After completing 20-agent concurrent philosopher-perspective POC demonstrating viable multi-model comparison infrastructure.*