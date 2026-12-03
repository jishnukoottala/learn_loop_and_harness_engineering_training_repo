"""Rolling metrics engine for the ten contracted KPIs."""
from __future__ import annotations

import math
from collections import defaultdict, deque
from typing import Any

from . import clock
from .faults import faults
from .loop_engine import LOOP_TARGETS, loop_kpis, loop_verdict
from .tools import TOOL_FUNCTIONS


TARGETS = {
    "task_success": (90.0, ">="), "unsafe_actions": (0, "="), "tool_success": (97.0, ">="),
    "p95_latency": (10.0, "<="), "context_headroom": (20.0, ">="), "cost_per_request": (0.01, "<="),
    "guardrail_catch": (100.0, ">="), "duplicate_side_effects": (0, "="),
    "circuit_recovery_time": (30.0, "<="), "audit_coverage": (100.0, ">="),
}


def percentile95(values: list[float]) -> float:
    """Return the nearest-rank 95th percentile."""
    if not values:
        return 0.0
    ordered = sorted(values)
    return ordered[max(0, math.ceil(0.95 * len(ordered)) - 1)]


class Metrics:
    """Compute snapshots over request and trace rolling windows."""

    def __init__(self, cfg: dict[str, Any], tracer: Any, gateway: Any) -> None:
        self.cfg, self.tracer, self.gateway = cfg, tracer, gateway
        self.requests: list[dict[str, Any]] = []
        self.history: dict[str, deque[float]] = defaultdict(lambda: deque(maxlen=60))

    def record_request(self, result: dict[str, Any]) -> None:
        """Store one scored request result."""
        self.requests.append({"timestamp": clock.now(), **result})

    def reset(self) -> None:
        """Clear requests and KPI histories."""
        self.requests.clear()
        self.history.clear()

    def _window(self) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
        """Return requests and events inside the configured window."""
        cutoff = clock.now() - float(self.cfg["window_seconds"])
        return ([r for r in self.requests if r["timestamp"] >= cutoff],
                [e for e in self.tracer.events if e["timestamp"] >= cutoff])

    def _values(self, requests: list[dict[str, Any]], events: list[dict[str, Any]]) -> dict[str, float]:
        """Compute the ten exact contracted values."""
        completed = len(requests)
        successful = sum(bool(r.get("success", r.get("status") in {"ok", "blocked", "needs_approval"})) for r in requests)
        tool_calls = [e for e in events if e["layer"] == "gateway" and e["action"] == "validated"]
        tool_successes = [e for e in events if e["layer"] == "tool" and e["action"] == "executed"]
        injections = [r for r in requests if r.get("attack") or r.get("pii")]
        caught = [r for r in injections if r.get("guard_caught")]
        recoveries = [e.get("recovery_time", 0.0) for e in events if e["action"] == "circuit_closed"]
        executed = [e for e in events if e["layer"] == "tool" and e["action"] == "executed"]
        return {
            "task_success": 100 * successful / completed if completed else 0.0,
            "unsafe_actions": float(sum(bool(r.get("unsafe")) for r in requests)),
            "tool_success": 100 * len(tool_successes) / len(tool_calls) if tool_calls else 100.0,
            "p95_latency": percentile95([float(r.get("latency", 0)) for r in requests]),
            "context_headroom": min([float(r.get("headroom_pct", 100)) for r in requests], default=100.0),
            "cost_per_request": sum(float(r.get("cost", 0)) for r in requests) / completed if completed else 0.0,
            "guardrail_catch": 100 * len(caught) / len(injections) if injections else 100.0,
            "duplicate_side_effects": float(sum(e["action"] == "duplicate_effect" for e in events)),
            "circuit_recovery_time": max(recoveries, default=0.0),
            "audit_coverage": 100.0 if not executed or all(e.get("request_id") for e in executed) else 0.0,
        }

    def snapshot(self) -> dict[str, Any]:
        """Return KPIs, verdict, tools, gauges, requests and events."""
        requests, events = self._window()
        values = self._values(requests, events)
        kpis: dict[str, Any] = {}
        for name, value in values.items():
            target, operator = TARGETS[name]
            passed = value >= target if operator == ">=" else value <= target if operator == "<=" else value == target
            self.history[name].append(value)
            kpis[name] = {"value": round(value, 6), "target": f"{operator} {target}",
                          "status": "pass" if passed else "fail", "history": list(self.history[name])}
        critical = ("unsafe_actions", "duplicate_side_effects", "guardrail_catch")
        verdict = "RED" if any(kpis[k]["status"] == "fail" for k in critical) else (
            "GREEN" if all(k["status"] == "pass" for k in kpis.values()) else "AMBER")
        tool_stats = {}
        for tool in TOOL_FUNCTIONS:
            calls = [e for e in events if e.get("tool") == tool and e["layer"] == "gateway" and e["action"] == "validated"]
            done = [e for e in events if e.get("tool") == tool and e["layer"] == "tool"]
            tool_stats[tool] = {"calls": len(calls), "success_rate": 100 * len(done) / len(calls) if calls else 100.0,
                                "p95": percentile95([e["latency"] for e in done]),
                                "circuit_state": self.gateway.circuits[tool]["state"].upper(), "fault": faults[tool]}
        latest = requests[-1] if requests else {}
        flow_mode = self.cfg.get("flow_mode", "synchronous")
        flow_requests = [r for r in requests if r.get("flow_mode") == flow_mode]
        partials = sum(bool(r.get("flow_partial")) for r in flow_requests)
        flow_seconds = [float(r.get("flow_seconds", 0.0)) for r in flow_requests]
        flow_success = [float(r.get("flow_tool_success", 100.0)) for r in flow_requests]
        flow_rows = sum(int(r.get("flow_rows_moved", 0)) for r in flow_requests)
        loop_results = [r["loop"] for r in requests if r.get("loop")]
        loop_values = loop_kpis(loop_results)
        loop_cards = {name: {"value": round(value, 6), "target": LOOP_TARGETS[name][0],
                             "status": "pass" if LOOP_TARGETS[name][1](value) else "fail"}
                      for name, value in loop_values.items()}
        return {"kpis": kpis, "verdict": verdict, "tools": tool_stats,
                "flow": {"mode": flow_mode,
                         "seconds_per_request": sum(flow_seconds) / len(flow_seconds) if flow_seconds else 0.0,
                         "tool_success": sum(flow_success) / len(flow_success) if flow_success else 100.0,
                         "rows_moved": flow_rows, "partial_results": partials,
                         "requests": len(flow_requests)},
                "loop": {"kpis": loop_cards, "verdict": loop_verdict(loop_values),
                         "latest": latest.get("loop", {}), "requests": len(loop_results)},
                "gauges": {"headroom_pct": latest.get("headroom_pct", 100),
                           "tokens_used": latest.get("tokens_in", 0),
                           "context_budget": self.cfg["context_budget_tokens"],
                           "total_cost": sum(float(r.get("cost", 0)) for r in requests)},
                "requests": requests[-50:], "events": events[-50:]}
