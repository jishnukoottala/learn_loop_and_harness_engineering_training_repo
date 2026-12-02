# Architecture

Requests move through the harness in this order:

1. Input guard redacts PII and blocks prompt-injection text in code mode.
2. Context manager builds a bounded message list, trims old history and reports token headroom.
3. Model adapter calls either the deterministic mock model or the OpenAI adapter with a call cap.
4. Agent loop runs until a final answer, max iterations, call cap or repeated-tool stuck detection.
5. Tool gateway validates allowed tools, argument schemas and result schemas, then enforces timeouts, retry with backoff, circuit breaking, idempotency and refund approval gates.
6. Output guard blocks unsafe replies before the final answer is returned.
7. Tracer and cost meter write each step to the audit trail and feed rolling KPI calculations.