---
title: Readiness and Limits
tags: [readiness, limitations]
---

# Readiness and Limits

## Lab readiness evidence

- Behavioral proof: `uv run python scripts/check.py` should report 31/31 checks passed.
- Measured proof: 13 KPI rows, a GREEN baseline, and saved baseline comparison.
- Safety proof: all-guards-on red team has zero attack success and zero benign refusals; intentional guard-off drills visibly fail.
- Recovery proof: test both kill-switch modes and demonstrate reset after experiments.
- Visualization proof: scale 20 has >5,000 nodes; name at least three types and explain the edges.

## Important caveats

- This is a training artifact, not a release-ready retail service. It has no authentication, authorization system, durable audit storage, monitoring integration, deployment packaging, or privacy review.
- The assistant is a fixed rule-based writer, not an LLM. It can fail in ways that differ from production models.
- The data is invented. Synthetic KPIs, graph facts, delays, and simulated cost do not represent real business performance.
- The API binds to loopback but has no auth/CSRF protections; do not proxy or expose it publicly.
- The optional `.env` placeholders are unused. Never commit real keys or print secrets in a terminal or prompt.

For the demo sequence see [[Runbook]], then review [[KPI Contract]], [[Reliability Lab]], and [[Red Team]].
