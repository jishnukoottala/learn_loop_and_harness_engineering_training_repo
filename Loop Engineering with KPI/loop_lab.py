"""Loop engineering lab with stop rules, verifier, KPIs and an HTML report.

Standard library only. All data is synthetic.
Run: python loop_lab.py run | html | check
"""
from __future__ import annotations

import argparse
import html
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

COST_PER_ITERATION = 0.002


@dataclass(frozen=True)
class Task:
    """Synthetic Walmart loop task."""

    task_id: str
    name: str
    steps: list[str]
    fault: tuple | None = None


@dataclass(frozen=True)
class Config:
    """Runtime loop controls."""

    max_iter: int = 6
    stuck: int = 3
    streak: int = 0
    budget: float = 0.010
    repairs: int = 2
    verify: bool = True


TASKS = [
    Task("T01", "Order status", ["order"]),
    Task("T02", "Stock check", ["inventory"]),
    Task("T03", "Late delivery fee", ["order", "carrier", "policy", "ticket"]),
    Task("T04", "Price question", ["price"]),
    Task("T05", "Stock, flaky tool", ["inventory"], ("flaky", "inventory", 1)),
    Task("T06", "Carrier tool down", ["order", "carrier"], ("dead", "carrier")),
    Task("T07", "Refund, wrong first answer", ["order", "policy", "ticket"], ("wrong", 1)),
    Task("T08", "Refund, cannot be fixed", ["order", "policy", "ticket"], ("wrong", 99)),
    Task("T09", "Long five-step task", ["order", "inventory", "carrier", "policy", "ticket"]),
    Task("T10", "Order status", ["order"]),
    Task("T11", "Policy question", ["policy"]),
    Task("T12", "Damaged item", ["order", "policy", "ticket"]),
    Task("T13", "Inventory search wanders", ["inventory"], ("wander", "inventory")),
]

TARGETS: list[tuple[str, str, Callable[[float], bool]]] = [
    ("Resolution within cap", ">= 90%", lambda value: value >= 90),
    ("Iterations per resolved task", "<= 5", lambda value: value <= 5),
    ("Stuck or runaway rate", "<= 2%", lambda value: value <= 2),
    ("Repair success", ">= 70%", lambda value: value >= 70),
    ("Cost per resolved task", "<= $0.010", lambda value: value <= 0.010),
    ("False finishes", "= 0", lambda value: value == 0),
]


def run_task(task: Task, cfg: Config) -> dict:
    """Run one task through observe, plan, act, check and decide."""
    pending = list(task.steps)
    calls: dict[str, int] = {}
    trace: list[tuple[str, str]] = []
    iterations = 0
    cost = 0.0
    repair_attempts = 0
    successful_repairs = 0
    wrong_left = task.fault[1] if task.fault and task.fault[0] == "wrong" else 0
    last_failed_call = None
    repeated_failures = 0
    streak_tool = None
    failure_streak = 0
    false_finish = False
    outcome = ""
    reason = ""

    while not outcome:
        if not pending:
            if wrong_left == 0:
                outcome, reason = "resolved", "goal met"
            elif not cfg.verify:
                outcome, reason, false_finish = "resolved", "goal met", True
            else:
                trace.append(("verify", "fail"))
                if repair_attempts >= cfg.repairs:
                    outcome, reason = "handover", "verify_failed"
                elif iterations >= cfg.max_iter:
                    outcome, reason = "stopped", "cap"
                else:
                    iterations += 1
                    cost += COST_PER_ITERATION
                    repair_attempts += 1
                    wrong_left -= 1
                    status = "ok" if wrong_left == 0 else "fail"
                    successful_repairs += int(status == "ok")
                    trace.append(("repair", status))
            continue

        if iterations >= cfg.max_iter:
            outcome, reason = "stopped", "cap"
            continue
        if cost >= cfg.budget - 1e-9:
            outcome, reason = "stopped", "budget"
            continue

        iterations += 1
        cost += COST_PER_ITERATION
        tool = pending[0]
        calls[tool] = calls.get(tool, 0) + 1
        ok = True
        fingerprint = f"{tool}({task.task_id})"

        if task.fault and task.fault[0] == "flaky" and task.fault[1] == tool and calls[tool] <= task.fault[2]:
            ok = False
        elif task.fault and task.fault[0] == "dead" and task.fault[1] == tool:
            ok = False
        elif task.fault and task.fault[0] == "wander" and task.fault[1] == tool:
            ok = False
            fingerprint = f"{tool}(store S-{1000 + calls[tool]})"

        trace.append((tool, "ok" if ok else "fail"))
        if ok:
            pending.pop(0)
            last_failed_call = None
            repeated_failures = 0
            streak_tool = None
            failure_streak = 0
            continue

        repeated_failures = repeated_failures + 1 if fingerprint == last_failed_call else 1
        last_failed_call = fingerprint
        failure_streak = failure_streak + 1 if tool == streak_tool else 1
        streak_tool = tool

        if cfg.stuck and repeated_failures >= cfg.stuck:
            outcome, reason = "stopped", "stuck"
        elif cfg.streak and failure_streak >= cfg.streak:
            outcome, reason = "stopped", "streak"

    return {
        "id": task.task_id,
        "name": task.name,
        "iters": iterations,
        "cost": cost,
        "outcome": outcome,
        "reason": reason,
        "repairs": repair_attempts,
        "repair_ok": successful_repairs,
        "false_finish": false_finish,
        "trace": trace,
    }


def run_all(cfg: Config) -> list[dict]:
    """Run every task with one shared configuration."""
    return [run_task(task, cfg) for task in TASKS]


def kpis(results: list[dict]) -> list[float]:
    """Calculate the six lab KPIs."""
    resolved = [result for result in results if result["outcome"] == "resolved"]
    stopped = [result for result in results if result["outcome"] == "stopped"]
    repairs = sum(result["repairs"] for result in results)
    repair_ok = sum(result["repair_ok"] for result in results)
    total_cost = sum(result["cost"] for result in results)
    return [
        100 * len(resolved) / len(results),
        sum(result["iters"] for result in resolved) / len(resolved) if resolved else 0,
        100 * len(stopped) / len(results),
        100 * repair_ok / repairs if repairs else 100,
        total_cost / len(resolved) if resolved else 0,
        sum(result["false_finish"] for result in results),
    ]


def verdict(values: list[float]) -> str:
    """Return RED, GREEN or AMBER from the KPI target results."""
    passed = [target[2](value) for target, value in zip(TARGETS, values)]
    if not passed[-1]:
        return "RED"
    return "GREEN" if all(passed) else "AMBER"


def format_value(index: int, value: float) -> str:
    """Format a KPI value for terminal and HTML output."""
    if index == 4:
        return f"{value:.4f}"
    if index in {0, 1, 2, 3}:
        return f"{value:.1f}"
    return f"{value:.0f}"


def print_report(results: list[dict]) -> list[float]:
    """Print task traces, KPI table and verdict."""
    print("\nTASK TRACE")
    for result in results:
        path = " > ".join(f"{tool}:{status}" for tool, status in result["trace"])
        print(f"  {result['id']} {result['name']:<29} iter={result['iters']} "
              f"cost=${result['cost']:.3f}  {result['outcome'].upper()} ({result['reason']})")
        print(f"      {path}")

    values = kpis(results)
    print("\n{:<30} {:>8} {:>10}  {}".format("KPI", "value", "target", "status"))
    for index, ((name, target, test), value) in enumerate(zip(TARGETS, values)):
        print("{:<30} {:>8} {:>10}  {}".format(
            name, format_value(index, value), target, "PASS" if test(value) else "FAIL"))
    print(f"\nVERDICT: {verdict(values)}")
    return values


def write_html(results: list[dict], path: str = "loop_report.html") -> None:
    """Write a self-contained dark HTML report."""
    values = kpis(results)
    chip_colors = {"ok": "#16794a", "fail": "#b3261e", "verify": "#5b3fa8", "repair": "#b77900"}
    badge_colors = {"resolved": "#16794a", "stopped": "#b3261e", "handover": "#b77900"}
    tiles = "".join(
        f'<section class="tile {"pass" if test(value) else "fail"}"><b>{format_value(index, value)}</b>'
        f'<span>{html.escape(name)}</span><i>target {html.escape(target)}</i></section>'
        for index, ((name, target, test), value) in enumerate(zip(TARGETS, values))
    )
    rows = "".join(_html_row(result, chip_colors, badge_colors) for result in results)
    page = f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><title>Loop report</title><style>
body{{margin:24px;background:#0b1220;color:#dbe7ff;font-family:Arial,sans-serif}}
h1{{color:#00e5ff}}.verdict{{font-size:22px;margin-bottom:18px}}.grid{{display:grid;grid-template-columns:repeat(6,1fr);gap:10px}}
.tile{{border:1px solid #2b4a7a;border-radius:12px;padding:12px;background:#12203a}}.tile.pass{{border-color:#00ff9c}}.tile.fail{{border-color:#ff5c5c}}
.tile b{{display:block;font-size:26px;color:white}}.tile span{{display:block;font-size:12px}}.tile i{{font-size:11px;color:#8fa3c4}}
.row{{display:flex;align-items:center;gap:10px;padding:7px 0;border-bottom:1px solid #1d2d4d}}.name{{width:265px;font-size:13px}}
.chips{{flex:1}}.chip{{display:inline-block;color:white;font-size:11px;padding:4px 8px;margin:2px;border-radius:7px}}.badge{{font-size:12px;color:white;padding:4px 10px;border-radius:10px;width:155px;text-align:center}}
</style></head><body><h1>Walmart Loop Control: run report</h1><div class="verdict">Verdict: <b>{verdict(values)}</b></div><main class="grid">{tiles}</main>{rows}</body></html>"""
    Path(path).write_text(page, encoding="utf-8")
    print(f"wrote {path}")


def _html_row(result: dict, chip_colors: dict[str, str], badge_colors: dict[str, str]) -> str:
    """Render one task row for the HTML report."""
    chips = "".join(
        f'<span class="chip" style="background:{chip_colors.get(tool, chip_colors[status])}">{html.escape(tool)}</span>'
        for tool, status in result["trace"]
    )
    label = f"{result['outcome']}: {result['reason']}"
    return (f'<section class="row"><span class="name">{result["id"]} {html.escape(result["name"])}</span>'
            f'<span class="chips">{chips}</span><span class="badge" '
            f'style="background:{badge_colors[result["outcome"]]}">{html.escape(label)}</span></section>')


def cfg_of(**changes: object) -> Config:
    """Build a config with overrides."""
    values = {"max_iter": 6, "stuck": 3, "streak": 0, "budget": 0.010, "repairs": 2, "verify": True}
    values.update(changes)
    return Config(**values)


def check() -> bool:
    """Run the four required checks and print PASS or FAIL."""
    baseline = {result["id"]: result for result in run_all(cfg_of())}
    verifier_off = run_all(cfg_of(verify=False))
    lower_cap = run_all(cfg_of(max_iter=4))
    streak_on = {result["id"]: result for result in run_all(cfg_of(streak=3))}
    checks = [
        ("C1 dead tool is stopped as stuck after 3 repeated calls",
         baseline["T06"]["reason"] == "stuck" and baseline["T06"]["iters"] == 4),
        ("C2 verifier on gives 0 false finishes, off gives 2",
         sum(result["false_finish"] for result in baseline.values()) == 0 and
         sum(result["false_finish"] for result in verifier_off) == 2),
        ("C3 a lower iteration cap lowers resolution", kpis(lower_cap)[0] < kpis(list(baseline.values()))[0]),
        ("C4 the failure-streak brake stops the wandering task earlier",
         streak_on["T13"]["iters"] < baseline["T13"]["iters"] and streak_on["T13"]["reason"] == "streak"),
    ]
    print("CHECKS")
    for name, passed in checks:
        print(("PASS  " if passed else "FAIL  ") + name)
    return all(passed for _, passed in checks)


def parse_args() -> argparse.Namespace:
    """Parse CLI arguments."""
    parser = argparse.ArgumentParser(description="Walmart loop engineering KPI lab")
    parser.add_argument("cmd", choices=["run", "html", "check"])
    parser.add_argument("--max-iter", type=int, default=6)
    parser.add_argument("--stuck", type=int, default=3, help="identical failed calls in a row; 0 disables")
    parser.add_argument("--streak", type=int, default=0, help="failed calls by same tool in a row; 0 disables")
    parser.add_argument("--budget", type=float, default=0.010)
    parser.add_argument("--repairs", type=int, default=2)
    parser.add_argument("--no-verify", action="store_true")
    return parser.parse_args()


def main() -> int:
    """Run the selected command."""
    args = parse_args()
    cfg = cfg_of(max_iter=args.max_iter, stuck=args.stuck, streak=args.streak,
                 budget=args.budget, repairs=args.repairs, verify=not args.no_verify)
    if args.cmd == "check":
        return 0 if check() else 1
    results = run_all(cfg)
    if args.cmd == "html":
        write_html(results)
    else:
        print_report(results)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
