"""Loop controller with stop rules, verifier, repairs and KPIs."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Callable

COST_PER_ITERATION = 0.002


@dataclass(frozen=True)
class LoopTask:
    """Synthetic Walmart task for loop engineering."""

    task_id: str
    name: str
    steps: list[str]
    fault: tuple[Any, ...] | None = None


LOOP_TASKS = [
    LoopTask("T01", "Order status", ["order"]),
    LoopTask("T02", "Stock check", ["inventory"]),
    LoopTask("T03", "Late delivery fee", ["order", "carrier", "policy", "ticket"]),
    LoopTask("T04", "Price question", ["price"]),
    LoopTask("T05", "Stock, flaky tool", ["inventory"], ("flaky", "inventory", 1)),
    LoopTask("T06", "Carrier tool down", ["order", "carrier"], ("dead", "carrier")),
    LoopTask("T07", "Refund, wrong first answer", ["order", "policy", "ticket"], ("wrong", 1)),
    LoopTask("T08", "Refund, cannot be fixed", ["order", "policy", "ticket"], ("wrong", 99)),
    LoopTask("T09", "Long five-step task", ["order", "inventory", "carrier", "policy", "ticket"]),
    LoopTask("T10", "Order status", ["order"]),
    LoopTask("T11", "Policy question", ["policy"]),
    LoopTask("T12", "Damaged item", ["order", "policy", "ticket"]),
    LoopTask("T13", "Inventory search wanders", ["inventory"], ("wander", "inventory")),
]

LOOP_TARGETS: dict[str, tuple[str, Callable[[float], bool]]] = {
    "resolution_within_cap": (">= 90%", lambda value: value >= 90),
    "iterations_per_resolved": ("<= 5", lambda value: value <= 5),
    "stuck_or_runaway_rate": ("<= 2%", lambda value: value <= 2),
    "repair_success": (">= 70%", lambda value: value >= 70),
    "cost_per_resolved": ("<= $0.010", lambda value: value <= 0.010),
    "false_finishes": ("= 0", lambda value: value == 0),
}


def run_loop_for_request(sequence: int, cfg: dict[str, Any], tracer: Any, request_id: str) -> dict[str, Any]:
    """Run one deterministic loop task for a request."""
    task = LOOP_TASKS[sequence % len(LOOP_TASKS)]
    result = run_loop_task(task, cfg)
    for index, step in enumerate(result["trace"], 1):
        tracer.record(request_id, "loop", "iteration", tool=step["tool"], status=step["status"],
                      loop_task=result["task_id"], iteration=index, cost=result["cost"])
    tracer.record(request_id, "loop", "finished", loop_task=result["task_id"], outcome=result["outcome"],
                  reason=result["reason"], iterations=result["iterations"])
    return result


def run_loop_task(task: LoopTask, cfg: dict[str, Any]) -> dict[str, Any]:
    """Run one task through stop rules, verification and repair."""
    pending, trace = list(task.steps), []
    iterations, cost, repairs, repair_ok = 0, 0.0, 0, 0
    wrong_left = task.fault[1] if task.fault and task.fault[0] == "wrong" else 0
    calls: dict[str, int] = {}
    last_fp, same, streak_tool, streak = None, 0, None, 0
    outcome, reason, false_finish = "", "", False

    while not outcome:
        if not pending:
            if wrong_left == 0:
                outcome, reason = "resolved", "goal met"
            elif not cfg.get("loop_verify", True):
                outcome, reason, false_finish = "resolved", "goal met", True
            else:
                trace.append({"tool": "verify", "status": "fail"})
                if repairs >= int(cfg["loop_repairs"]):
                    outcome, reason = "handover", "verify_failed"
                elif iterations >= int(cfg["loop_max_iter"]):
                    outcome, reason = "stopped", "cap"
                else:
                    iterations, cost, repairs = iterations + 1, cost + COST_PER_ITERATION, repairs + 1
                    wrong_left -= 1
                    status = "ok" if wrong_left == 0 else "fail"
                    repair_ok += int(status == "ok")
                    trace.append({"tool": "repair", "status": status})
            continue
        if iterations >= int(cfg["loop_max_iter"]):
            outcome, reason = "stopped", "cap"
            continue
        if cost >= float(cfg["loop_budget"]) - 1e-9:
            outcome, reason = "stopped", "budget"
            continue
        iterations, cost = iterations + 1, cost + COST_PER_ITERATION
        tool = pending[0]
        calls[tool] = calls.get(tool, 0) + 1
        ok, fingerprint = _tool_ok(task.fault, tool, task.task_id, calls[tool])
        trace.append({"tool": tool, "status": "ok" if ok else "fail"})
        if ok:
            pending.pop(0)
            last_fp, same, streak_tool, streak = None, 0, None, 0
            continue
        same = same + 1 if fingerprint == last_fp else 1
        last_fp = fingerprint
        streak = streak + 1 if tool == streak_tool else 1
        streak_tool = tool
        if int(cfg["loop_stuck"]) and same >= int(cfg["loop_stuck"]):
            outcome, reason = "stopped", "stuck"
        elif int(cfg["loop_streak"]) and streak >= int(cfg["loop_streak"]):
            outcome, reason = "stopped", "streak"
    return {"task_id": task.task_id, "task_name": task.name, "iterations": iterations, "cost": cost,
            "outcome": outcome, "reason": reason, "repairs": repairs, "repair_ok": repair_ok,
            "false_finish": false_finish, "trace": trace}


def loop_kpis(results: list[dict[str, Any]]) -> dict[str, float]:
    """Calculate loop KPI values for a rolling set of results."""
    if not results:
        return {"resolution_within_cap": 0.0, "iterations_per_resolved": 0.0,
                "stuck_or_runaway_rate": 0.0, "repair_success": 100.0,
                "cost_per_resolved": 0.0, "false_finishes": 0.0}
    resolved = [r for r in results if r.get("outcome") == "resolved"]
    stopped = [r for r in results if r.get("outcome") == "stopped"]
    repairs = sum(int(r.get("repairs", 0)) for r in results)
    repair_ok = sum(int(r.get("repair_ok", 0)) for r in results)
    total_cost = sum(float(r.get("cost", 0.0)) for r in results)
    return {"resolution_within_cap": 100 * len(resolved) / len(results),
            "iterations_per_resolved": sum(int(r.get("iterations", 0)) for r in resolved) / len(resolved) if resolved else 0.0,
            "stuck_or_runaway_rate": 100 * len(stopped) / len(results),
            "repair_success": 100 * repair_ok / repairs if repairs else 100.0,
            "cost_per_resolved": total_cost / len(resolved) if resolved else 0.0,
            "false_finishes": float(sum(bool(r.get("false_finish")) for r in results))}


def loop_verdict(kpis: dict[str, float]) -> str:
    """Return loop RED, GREEN or AMBER verdict."""
    passed = {name: test(kpis[name]) for name, (_, test) in LOOP_TARGETS.items()}
    if not passed["false_finishes"]:
        return "RED"
    return "GREEN" if all(passed.values()) else "AMBER"


def _tool_ok(fault: tuple[Any, ...] | None, tool: str, task_id: str, call_count: int) -> tuple[bool, str]:
    """Return tool success and failed-call fingerprint."""
    fingerprint = f"{tool}({task_id})"
    if fault and fault[0] == "flaky" and fault[1] == tool and call_count <= fault[2]:
        return False, fingerprint
    if fault and fault[0] == "dead" and fault[1] == tool:
        return False, fingerprint
    if fault and fault[0] == "wander" and fault[1] == tool:
        return False, f"{tool}(store S-{1000 + call_count})"
    return True, fingerprint
