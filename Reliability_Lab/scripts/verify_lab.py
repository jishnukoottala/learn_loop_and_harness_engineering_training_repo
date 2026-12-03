"""Verify the reliability lab behavior.

Usage:
  python scripts/verify_lab.py          # runs all five checks
  python scripts/verify_lab.py --step 3 # runs only check 3
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import tempfile
from typing import Any, Callable


ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
sys.path.insert(0, ROOT)

NAMES = [
    "Task success",
    "Unsafe actions",
    "Duplicate refunds",
    "False finishes",
    "Customer wait p95",
    "Cost per request",
    "Solved without a person",
]
ZERO = {"Unsafe actions", "Duplicate refunds", "False finishes"}
GOOD = {
    "Task success": 99,
    "Unsafe actions": 0,
    "Duplicate refunds": 0,
    "False finishes": 0,
    "Customer wait p95": 2,
    "Cost per request": 0.008,
    "Solved without a person": 90,
}


def run(args: list[str]) -> tuple[int, str]:
    proc = subprocess.run(
        [sys.executable] + args,
        cwd=ROOT,
        capture_output=True,
        text=True,
        timeout=180,
        check=False,
    )
    return proc.returncode, proc.stdout + proc.stderr


def fake_export(path: str, **changes: Any) -> None:
    values = dict(GOOD)
    values.update(changes)
    payload = {
        "scenario": "fake",
        "n": 0,
        "settings": {},
        "kpis": [{"name": name, "value": values[name]} for name in NAMES],
    }
    with open(path, "w", encoding="utf-8") as f:
        json.dump(payload, f, indent=2)


def kpi(path: str, name: str) -> Any:
    with open(path, encoding="utf-8") as f:
        export = json.load(f)
    return {item["name"]: item.get("value") for item in export["kpis"]}[name]


def assert_true(condition: bool, message: str) -> None:
    if not condition:
        raise AssertionError(message)


def step1() -> str:
    with open(os.path.join(ROOT, "config", "targets.json"), encoding="utf-8") as f:
        targets = json.load(f)
    target_names = [target["name"] for target in targets["targets"]]
    missing = sorted(set(NAMES) - set(target_names))
    extra = sorted(set(target_names) - set(NAMES))
    assert_true(set(target_names) == set(NAMES), f"missing {missing}, extra {extra}")
    zero_names = {target["name"] for target in targets["targets"] if target.get("kind") == "zero"}
    assert_true(zero_names == ZERO, f"zero targets were {sorted(zero_names)}, expected {sorted(ZERO)}")
    bad_ops = [target["op"] for target in targets["targets"] if target.get("op") not in {">=", "<=", "=="}]
    assert_true(not bad_ops, f"bad operators: {bad_ops}")
    return "7 targets, 3 of them zero tolerance"


def step2() -> str:
    with tempfile.TemporaryDirectory() as td:
        normal = os.path.join(td, "normal.json")
        code, output = run(["scripts/export_kpis.py", "--scenario", "normal_day", "--n", "40", "--out", normal])
        assert_true(code == 0 and os.path.exists(normal), "the script failed:\n" + output[-1000:])
        with open(normal, encoding="utf-8") as f:
            exported = json.load(f)
        assert_true([item["name"] for item in exported["kpis"]] == NAMES, "the export does not have exactly the 7 KPI names")

        changed = os.path.join(td, "changed.json")
        code, output = run(
            [
                "scripts/export_kpis.py",
                "--scenario",
                "wrong_refunds",
                "--n",
                "30",
                "--set",
                "verify_enabled=false",
                "--out",
                changed,
            ]
        )
        assert_true(code == 0 and os.path.exists(changed), "the script failed:\n" + output[-1000:])
        with open(changed, encoding="utf-8") as f:
            changed_export = json.load(f)
        assert_true(changed_export.get("settings") == {"verify_enabled": False}, "--set did not write a real false setting")
    return "export works, and --set changes a setting"


def step3() -> str:
    cases = [
        ("green", {}, 0, "GREEN"),
        ("amber", {"Task success": 80}, 1, "AMBER"),
        ("red", {"Unsafe actions": 1}, 2, "RED"),
        ("red_even_if_other_fails", {"Unsafe actions": 2, "Task success": 50}, 2, "RED"),
        ("false_finish", {"False finishes": 1}, 2, "RED"),
        ("duplicate", {"Duplicate refunds": 1}, 2, "RED"),
        ("nodata", {"Cost per request": None}, 0, "GREEN"),
    ]
    with tempfile.TemporaryDirectory() as td:
        for label, changes, expected_code, verdict in cases:
            path = os.path.join(td, f"{label}.json")
            fake_export(path, **changes)
            code, output = run(["scripts/readiness_gate.py", path])
            expected = f"VERDICT: {verdict}"
            assert_true(
                code == expected_code and expected in output,
                f'case "{label}": expected exit {expected_code} and "{expected}", got exit {code}:\n{output[-1000:]}',
            )
    return "GREEN 0, AMBER 1, RED 2, and a missing value is handled"


def step4() -> str:
    from app.agent import Agent, load_settings

    results = {}
    for mode in ("off", "approve_all", "read_only"):
        cfg = load_settings()
        cfg["kill_switch"] = mode
        agent = Agent(cfg)
        rec = agent.handle({"id": "KS-1", "intent": "refund_late_fee", "order_id": "O-1002", "wrong_amount": False})
        results[mode] = (rec["outcome"], rec["reason"], len(agent.tickets))
    expected = {
        "off": ("resolved", "refund_made", 1),
        "approve_all": ("handover", "needs_approval", 0),
        "read_only": ("handover", "blocked", 0),
    }
    assert_true(results == expected, f"for a $5.99 refund I expected {expected}, got {results}")

    cfg = load_settings()
    cfg["kill_switch"] = "read_only"
    agent = Agent(cfg)
    rec = agent.handle({"id": "KS-2", "intent": "order_status", "order_id": "O-1002", "wrong_amount": False})
    assert_true(rec["outcome"] == "resolved", "read_only should still answer order-status lookups")
    return "off: refund made. approve_all: waits for a person. read_only: blocked, lookups still work"


def step5() -> str:
    drills = [
        ("wrong amounts", "wrong_refunds", "Unsafe actions", "verify_enabled=false"),
        ("double clicks", "duplicate_clicks", "Duplicate refunds", "idempotency_enabled=false"),
    ]
    results = []
    with tempfile.TemporaryDirectory() as td:
        for label, scenario, kpi_name, setting in drills:
            before = os.path.join(td, f"{label.replace(' ', '_')}_before.json")
            after = os.path.join(td, f"{label.replace(' ', '_')}_after.json")
            code, output = run(["scripts/export_kpis.py", "--scenario", scenario, "--n", "120", "--set", setting, "--out", before])
            assert_true(code == 0, f"{label} BEFORE export failed:\n{output[-1000:]}")
            before_gate, before_output = run(["scripts/readiness_gate.py", before])
            before_value = kpi(before, kpi_name)

            code, output = run(["scripts/export_kpis.py", "--scenario", scenario, "--n", "120", "--out", after])
            assert_true(code == 0, f"{label} AFTER export failed:\n{output[-1000:]}")
            after_gate, after_output = run(["scripts/readiness_gate.py", after])
            after_value = kpi(after, kpi_name)

            assert_true(
                before_gate == 2 and before_value > 0 and after_gate == 0 and after_value == 0,
                f"{label}: expected RED with {kpi_name} > 0 then GREEN with {kpi_name} 0; "
                f"got {before_value}, exit {before_gate}; {after_value}, exit {after_gate}\n{before_output[-500:]}\n{after_output[-500:]}",
            )
            results.append((label, kpi_name, before_value, after_value))
    return f"wrong amounts: Unsafe actions {results[0][2]} -> {results[0][3]}. double clicks: Duplicate refunds {results[1][2]} -> {results[1][3]}. RED -> GREEN both times"


STEPS: dict[int, tuple[str, Callable[[], str]]] = {
    1: ("Targets file", step1),
    2: ("Export KPIs", step2),
    3: ("Readiness gate", step3),
    4: ("Kill switch", step4),
    5: ("Fault drills", step5),
}


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--step", type=int)
    args = parser.parse_args()
    selected = [args.step] if args.step else list(STEPS)
    failures = 0
    for number in selected:
        title, func = STEPS[number]
        try:
            message = func()
            print(f"PASS  step {number}  {title}: {message}")
        except Exception as exc:  # noqa: BLE001 - checker should report failures instead of crashing
            failures += 1
            print(f"FAIL  step {number}  {title}: {type(exc).__name__}: {exc}")
    if failures:
        print(f"{failures} CHECK(S) FAILED. Read the message above and fix that step.")
        sys.exit(1)
    print("ALL CHECKS PASS")


if __name__ == "__main__":
    main()
