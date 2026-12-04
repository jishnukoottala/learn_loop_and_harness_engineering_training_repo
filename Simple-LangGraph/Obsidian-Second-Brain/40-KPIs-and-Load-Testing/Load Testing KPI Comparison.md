---
tags: [kpi, load-testing, production-readiness]
date: 2026-12-03
---

# Load Testing KPI Comparison

## Scope

- Project: Simple-LangGraph
- Endpoint: `POST /api/chat`
- Synthetic user model: 50,000 synthetic iterations/requests
- Load profile: 200 k6 VUs or 200 JMeter threads
- Generation mode in request: disabled with `disabled_blocks: ["generation"]`

## KPI table

| KPI | k6 | JMeter |
|---|---:|---:|
| Synthetic iterations | 50,000 | 50,000 |
| Load shape | 200 VUs | 200 threads x 250 loops |
| Errors | 0 | 0 |
| Error rate | 0.00% | 0.00% |
| Duration | ~105.8 sec | ~119.8 sec |
| Throughput | ~472.38 req/sec | ~417.30 req/sec |
| Avg latency | ~314.35 ms | ~6.77 ms |
| P90 latency | ~389.20 ms | ~13 ms |
| P95 latency | ~440.81 ms | ~16 ms |
| P99 latency | ~577.46 ms | ~50 ms |
| Max latency | ~1052.79 ms | 460 ms |
| Post-load health | OK | OK |

## Interpretation

The local retrieval path handled 50,000 synthetic requests with zero observed errors in both tools. The system meets provisional SLO gates for local CPU-only retrieval testing.

## Caveats

- This is not a 50,000-concurrent-user proof.
- Hosted OpenAI generation was not load tested.
- Server CPU, memory, and runtime metrics were not captured.
- Results are local-machine measurements and should be repeated in production-like infrastructure.

## Verdict

Conditionally ready for local retrieval-path load. Not yet production-ready for hosted LLM generation or large distributed concurrency.

