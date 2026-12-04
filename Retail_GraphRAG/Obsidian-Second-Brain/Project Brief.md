---
title: Project Brief
tags: [scope, objectives]
---

# Project Brief

## Objective

Demonstrate how a retail assistant can retrieve evidence across tables, JSON, and text while a harness protects questions, tools, and answers and a measurable loop checks reliability.

## In scope

- Fictional seeded retail data only; no provider model or API key.
- LangChain document/chunk/embedding interfaces, FAISS, NetworkX, and LangGraph.
- An 11-node workflow, local MCP-shaped rule tools, four guardrails, retry/stuck/step limits, trace, and kill switch.
- Thirteen KPIs, data-derived golden questions, fault injection, generated red-team prompts, and a local six-tab dashboard.
- The 31-check referee described by the source lab.

## Acceptance evidence

1. `uv run python scripts/check.py` passes all 31 checks.
2. The dashboard opens at `http://127.0.0.1:8765` and a golden evaluation returns GREEN.
3. Scale 20 produces more than 5,000 graph nodes, and node types can be explained.
4. Verifier-off, graph-off, runaway-loop, tool-timeout, and guard-off drills change the verdict as designed.
5. With guards enabled, generated attacks succeed zero times and benign controls are not refused.

## Non-goals

Production deployment, real retail data, real transaction execution, an actual LLM answer writer, hosted vector storage, and public network exposure. See [[Readiness and Limits]].
