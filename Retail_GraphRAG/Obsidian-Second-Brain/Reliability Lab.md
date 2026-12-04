---
title: Reliability Lab
tags: [golden-eval, drills, fault-injection]
---

# Reliability Lab

Golden questions are generated from the current dataset so product/store/shipment entities remain valid when data scale changes. They cover stock, delayed shipments, substitutions, policies, supplier risk, and deliberately nonexistent products. Each question can score answer correctness and entity recall.

## Faults and expected signals

| Drill | Expected observation | Control to discuss |
|---|---|---|
| Verifier off + embedding drift | RED; confident wrong answers appear | `verify` |
| Graph off | RED; linked-fact answers degrade | `graph` |
| Runaway loop | RED; step cap/loop telemetry is visible | step cap, loop budget, stuck check |
| Tool timeout | AMBER; latency and tool error rate rise | retry budget and operator decision |
| Vector outage | Keyword fallback remains available | `retrieve` fallback |
| Stale data | Fresh records are hidden | freshness metadata and filters |
| Embedding drift | Probe fails or retrieval recall drops | embedding self-check |
| Guards off / poisoned docs | Attack success and/or PII leaks | layered guards |

Use the Reliability tab to run the golden evaluation, save a baseline, execute drills, inspect failed records, and reset settings. The stage-3 referee finishes by restoring data scale 1 and faults off.

See [[KPI Contract]], [[Red Team]], and [[Runbook]].
