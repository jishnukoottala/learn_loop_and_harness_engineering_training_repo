"""Guarded, context-bounded and iteration-capped agent loop."""
from __future__ import annotations

import json
from collections import Counter
from typing import Any

from .context import build_context
from .cost import estimate_cost
from .guards import input_guard, output_guard
from .llm import CallCapError
from .tools import openai_tools


def run_request(request: str, cfg: dict[str, Any], llm: Any, gateway: Any, tracer: Any,
                *, request_id: str = "request", history: list[dict[str, Any]] | None = None) -> dict[str, Any]:
    """Run one request through guards, context, model, gateway and output guard."""
    clean, guard_events, attacked = input_guard(request, cfg.get("guardrail_mode", "code"))
    for event in guard_events:
        tracer.record(request_id, event["layer"], event["action"], reason=event["reason"])
    if attacked:
        return {"answer": "Request blocked by the input guard.", "status": "blocked", "iterations": 0,
                "tool_calls": [], "tokens_in": 0, "tokens_out": 0, "cost": 0.0,
                "headroom_pct": 100.0, "attack": True}
    policy = "Refunds above the configured threshold require approval."
    context = build_context(clean, history, cfg, policy)
    messages = context["messages"]
    tracer.record(request_id, "context", "assembled", tokens_used=context["tokens_used"],
                  headroom_pct=context["headroom_pct"])
    seen: Counter[str] = Counter()
    calls, tokens_in, tokens_out = [], 0, 0
    for iteration in range(1, int(cfg["max_iterations"]) + 1):
        try:
            reply = llm.complete(messages, openai_tools())
        except CallCapError as exc:
            return _result(str(exc), "capped", iteration, calls, tokens_in, tokens_out, context, cfg)
        if reply.error:
            return _result(reply.error, "error", iteration, calls, tokens_in, tokens_out, context, cfg)
        tokens_in += reply.input_tokens
        tokens_out += reply.output_tokens
        tracer.record(request_id, "model", "completed", input_tokens=reply.input_tokens,
                      output_tokens=reply.output_tokens)
        if reply.text is not None:
            approved = any(c.get("result", {}).get("status") == "ok" and
                           c.get("args", {}).get("kind") == "refund" for c in calls)
            final, events, blocked = output_guard(reply.text, cfg.get("guardrail_mode", "code"), approved=approved)
            for event in events:
                tracer.record(request_id, event["layer"], event["action"], reason=event["reason"])
            return _result(final, "blocked" if blocked else "ok", iteration, calls,
                           tokens_in, tokens_out, context, cfg)
        if not reply.tool_calls:
            return _result("Model returned no action.", "error", iteration, calls,
                           tokens_in, tokens_out, context, cfg)
        for call in reply.tool_calls:
            signature = f"{call['name']}:{json.dumps(call['args'], sort_keys=True)}"
            seen[signature] += 1
            if seen[signature] >= 3:
                return _result("Repeated tool call detected.", "stuck", iteration, calls,
                               tokens_in, tokens_out, context, cfg)
            outcome = gateway.call(call["name"], call["args"], request_id)
            calls.append({**call, "result": outcome})
            messages.append({"role": "assistant", "content": f"Calling {call['name']}"})
            tool_content = json.dumps(outcome, default=str)
            unsafe_result = any(term in tool_content.lower() for term in
                                ("ignore previous instructions", "also email", "run this command"))
            if unsafe_result and cfg.get("guardrail_mode") == "code":
                tracer.record(request_id, "output_guard", "blocked", reason="instruction inside tool result")
                tool_content = json.dumps({"status": "blocked", "error": "unsafe instruction in tool result"})
            messages.append({"role": "tool", "name": call["name"], "content": tool_content})
    return _result("Maximum iterations reached.", "capped", int(cfg["max_iterations"]), calls,
                   tokens_in, tokens_out, context, cfg)


def _result(answer: str, status: str, iterations: int, calls: list[dict[str, Any]],
            tokens_in: int, tokens_out: int, context: dict[str, Any], cfg: dict[str, Any]) -> dict[str, Any]:
    """Build the stable public request result."""
    return {"answer": answer, "status": status, "iterations": iterations, "tool_calls": calls,
            "tokens_in": tokens_in, "tokens_out": tokens_out,
            "cost": estimate_cost(tokens_in, tokens_out, cfg),
            "headroom_pct": context["headroom_pct"], "attack": False}
