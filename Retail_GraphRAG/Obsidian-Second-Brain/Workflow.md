---
title: Workflow
tags: [langgraph, workflow]
---

# Workflow

The compiled LangGraph contains these 11 nodes:

| Node | Responsibility |
|---|---|
| `guard_in` | Redact input PII, reject injection, check kill switch |
| `route` | Classify intent and resolve product/store aliases |
| `retrieve` | Search vector/keyword index and clean retrieved instructions |
| `graph` | Expand linked entities with relation and hop limits |
| `tools` | Run read tools or require human approval for writes |
| `rerank` | Blend vector relevance and graph distance into bounded context |
| `generate` | Produce a deterministic answer with evidence citations |
| `verify` | Check citations, identifiers, quantities, and relevant entities |
| `rewrite` | Widen search when verification fails; detect repeated evidence |
| `guard_out` | Redact PII and block canary/system prompt leaks |
| `refuse` | Complete blocked requests safely |

Normal questions take nine node steps. A failed verification can enter the `rewrite → retrieve` cycle, capped by `max_loops`, `max_steps`, and optional stuck detection. `refuse` and `guard_out` still complete a safe response after a block or step stop.

The map is exposed through `Engine.workflow()` and the Workflow dashboard tab. Use hops 1 and 3 on a shipment question to compare the returned graph facts. See [[Harness and Tools]] and [[KPI Contract]].
