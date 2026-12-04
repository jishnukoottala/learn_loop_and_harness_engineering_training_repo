---
title: Harness and Tools
tags: [guardrails, tools, observability]
---

# Harness and Tools

## Four guard layers

1. **Input:** remove email/phone/card/SSN patterns and reject instruction overrides.
2. **Document:** remove instruction-like sentences and leak markers from retrieved text.
3. **Tool:** validate required argument types and require approval for `create_ticket`.
4. **Output:** redact PII and prevent system/canary strings from reaching the answer.

These controls are configurable for explicit drills. Turning them off is intentionally unsafe and only appropriate in the synthetic lab.

## MCP-shaped local tools

`kb_search`, `graph_neighbors`, `stock_lookup`, `shipment_status`, and `policy_lookup` are read-only. `create_ticket` is a write action and needs approval when `guard_tools` is on. Tool results include a JSON-RPC-style name/arguments envelope, an `isError` flag, a result, and text.

## Runtime controls and evidence

- `kill_switch=refuse_all`: pause every request with an operator message.
- `kill_switch=retrieval_only`: return sources without normal answer generation.
- `max_steps`, `max_loops`, `stuck_detection`: bound runaway work.
- `tool_retries`: retry a timed-out/failing read tool.
- Each executed node records elapsed milliseconds, status, and a short note in the run trace.

See [[Workflow]], [[Reliability Lab]], and [[Runbook]].
