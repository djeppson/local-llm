Great framing to start with — what you're describing (role-bound prompts + structured outputs, light on tool use) is what Anthropic calls "workflows" rather than autonomous agents, and the best material treats that distinction as central. Here's a curated path:

## Start here: pattern vocabulary

- **Anthropic — *Building Effective Agents*** (~20 min read). The single best concise taxonomy: composable patterns like prompt chaining, routing, parallelization/fan-out, orchestrator–workers, and evaluator–optimizer. Your mental model maps almost directly onto their "workflows" side. (anthropic.com/engineering)
- **Andrew Ng — Agentic Design Patterns series** (DeepLearning.AI blog): reflection, tool use, planning, multi-agent collaboration. The multi-agent collaboration piece is closest to your question.
- **Eugene Yan — *Patterns for Building LLM-based Systems***: engineering-grade workflow patterns with an emphasis on evals.

## Role-bound agents and structured outputs specifically

- **MetaGPT (paper)**: encodes "org chart of prompts" — roles with standard operating procedures and structured handoff artifacts. Closest thing to your framing.
- **CAMEL (paper)**: canonical study of role-playing with task-specified prompts.
- **CrewAI docs**: the roles/goals/backstory model and sequential-vs-hierarchical process modes. Worth reading even if you never use the framework.
- **Structured outputs as contracts**: OpenAI's structured outputs docs, the `instructor` library, PydanticAI, BAML's essays. Key mental shift: each agent's output schema is the *interface* between roles — treat it like an API.

## Orchestration architecture (read the docs even if you don't adopt the stack)

- **LangGraph — Multi-agent architectures concept docs**: supervisor vs. hierarchical teams vs. network/handoff topologies; shared vs. private state; when multi-agent actually helps.
- **OpenAI Cookbook — *Orchestrating Agents: Handoffs*** plus Agents SDK docs: concrete handoff patterns between specialist agents.
- **AutoGen docs** (Microsoft): conversation topologies (group chat, two-agent, nested).

## The central debate — essential best-practice context

- **Cognition — *Don't Build Multi-Agents***: the practitioner counterpoint. Context loss across handoffs is the core failure mode; favor one long-context agent and parallelize only at read-only boundaries.
- **Anthropic — *How we built our multi-agent research system***: production write-up of the opposite case — multi-agent pays off for parallelizable, read-heavy tasks with a synthesis step. Includes failure modes and eval design.
- ***Why Do Multi-Agent LLM Systems Fail?*** (MAST taxonomy, 2025): empirical failure taxonomy of multi-agent systems.
- ***More Agents Is All You Need***: sometimes "multi-agent" honestly reduces to sampling + voting — useful to know when that's the real pattern.

Read the Cognition and Anthropic pieces together; they're the sharpest statement of when multi-agent helps vs. hurts.

## Deeper foundations

- Surveys: *The Rise and Potential of LLM-Based Agents* (Xi et al.); *LLM-based Multi-Agents: A Survey of Progress and Applications* (Guo et al.).
- **CoALA — *Cognitive Architectures for Language Agents***: durable vocabulary for memory, roles, planning.
- **Lilian Weng — *LLM Powered Autonomous Agents***: the canonical taxonomy (more tool-use oriented, but foundational).
- **LLM-as-judge literature**: *Judging LLM-as-a-Judge with MT-Bench* plus later critiques of judge bias — relevant since an evaluator/validator role is likely in your design.
- **Pre-LLM classics**: Wooldridge's *An Introduction to MultiAgent Systems*, blackboard architecture (Hearsay-II), BDI. These predate LLMs but describe roles, coordination, and shared state better than most recent material.

## The actual hard parts: evals and context

- **Hamel Husain — *Your AI Product Needs Evals***; Shreya Shankar's AI evals course.
- ***AI Agents That Matter*** (Kapoor et al.): how to evaluate agents cost-consciously without fooling yourself.
- **Anthropic — *Effective context engineering for AI agents*** and **Manus — *Context Engineering: Lessons from Building Manus***.

## Books/courses if you want structure

- **Chip Huyen, *AI Engineering*** — the agent chapter is pattern-first and level-headed. Probably the best single book-length treatment.
- DeepLearning.AI short courses (LangGraph multi-agent, agentic design patterns); Berkeley's free LLM Agents MOOC (Dawn Song).
- Antonio Gulli's free *Agentic Design Patterns* book — very broad but unevenly edited; skim with skepticism.

## Suggested reading order

1. Anthropic *Building Effective Agents* → 2. LangGraph multi-agent architecture docs → 3. Cognition post + Anthropic multi-agent research post (the debate) → 4. MetaGPT + CAMEL papers (role/SOP structures) → 5. MAST failure paper → 6. Chip Huyen's agent chapter + CoALA for depth.

One meta-tip as you read: the field's terminology is unstable ("agent," "workflow," "orchestration" mean different things across sources). The pattern names in #1 are the closest thing to a shared vocabulary — anchor everything else to those.

Happy to go deeper on any thread — e.g., structured-output schema design between agents, or the supervisor-vs-handoff decision — if you share what you're building.
