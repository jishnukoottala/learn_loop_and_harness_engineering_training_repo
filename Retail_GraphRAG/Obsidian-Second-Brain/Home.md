---
title: Retail GraphRAG — Second Brain
tags: [retail-graphrag, harness-engineering, graph-rag]
---

# Retail GraphRAG — Second Brain

> [!summary] Mission
> Build a deterministic, offline retail GraphRAG lab, put a measurable safety harness around it, deliberately inject failures, and inspect the evidence in a local dashboard.

## Start here

- [[Project Brief]] — objectives, scope, and acceptance criteria.
- [[Architecture]] — components and information flow.
- [[Knowledge Base]] — synthetic data, chunking, embeddings, FAISS, and graph traversal.
- [[Workflow]] — the 11-node LangGraph and bounded retry path.
- [[Harness and Tools]] — guardrails, MCP-shaped tools, trace, and kill switch.
- [[KPI Contract]] — all 13 targets and verdict rules.
- [[Reliability Lab]] — golden questions, baselines, and fault drills.
- [[Red Team]] — attack families, judges, and guard responsibilities.
- [[Runbook]] — setup, run, validation, and reset commands.
- [[Data Dictionary]] — generated record types, fields, and graph relations.
- [[Readiness and Limits]] — demo evidence, caveats, and production gaps.

## Useful local paths

- Project guide: `../README.md`
- Settings: `../config/settings.json`
- Application code: `../app/`
- Referee: `../scripts/check.py`
- Dashboard: `../web/index.html`

## Concept map

`Synthetic data` → [[Knowledge Base]] → `Vector + graph evidence` → [[Workflow]] → [[Harness and Tools]] → [[KPI Contract]] → [[Reliability Lab]] / [[Red Team]]
