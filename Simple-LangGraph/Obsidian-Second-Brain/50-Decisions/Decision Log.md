---
tags: [decision]
---

# Decision Log

## 2026-12-03: Disable answer generation during high-volume load tests

Status: Accepted

Context: The app can call a real OpenAI model when `.env` enables hosted generation. High-volume load tests could consume quota and produce misleading external-dependency latency.

Decision: Use `disabled_blocks: ["generation"]` for 50,000-iteration k6 and JMeter load tests.

Consequences:

- Local retrieval-path capacity can be measured safely.
- Hosted generation still needs a separate quota-controlled performance test.

## 2026-12-03: Keep second brain inside the project folder

Status: Accepted

Context: Obsidian is not available on PATH in the current environment.

Decision: Create an Obsidian-compatible vault at `Obsidian-Second-Brain` inside the Simple-LangGraph project.

Consequences:

- The folder can be opened as a vault in Obsidian later.
- Project knowledge stays colocated with the codebase.

