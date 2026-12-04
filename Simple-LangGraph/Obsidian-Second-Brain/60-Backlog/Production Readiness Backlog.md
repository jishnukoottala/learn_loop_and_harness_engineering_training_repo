---
tags: [backlog, production-readiness]
---

# Production Readiness Backlog

## High priority

- [ ] Add server-side CPU, memory, and event-loop/threadpool telemetry.
- [ ] Add structured request logs with endpoint, status, latency, and request mode.
- [ ] Define production SLOs for retrieval-only and generation-enabled paths.
- [ ] Run production-like distributed load tests.
- [ ] Add quota-controlled load tests for hosted OpenAI generation.

## Medium priority

- [ ] Add response caching for repeated benchmark questions.
- [ ] Add circuit breaker or rate limit around hosted generation.
- [ ] Add runbook for `.env` configuration and secret rotation.
- [ ] Add CI tests for `/api/chat` disabled-block combinations.

## Low priority

- [ ] Add richer Obsidian notes for individual source files.
- [ ] Add screenshots of each UI tab.
- [ ] Add architecture decision records per major design choice.

