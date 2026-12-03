"""Read one KPI export and target file, then print KPI statuses and one verdict.

Exit code: 0 = GREEN, 1 = AMBER, 2 = RED.
"""

from __future__ import annotations

import argparse
import json
import operator
import os
import sys
from typing import Any


OPS = {">=": operator.ge, "<=": operator.le, "==": operator.eq}
HERE = os.path.dirname(os.path.abspath(__file__))
DEFAULT_TARGETS = os.path.join(HERE, "..", "config", "targets.json")


def evaluate(export: dict[str, Any], targets: dict[str, Any]) -> tuple[list[dict[str, Any]], str]:
    """Return table rows and GREEN, AMBER, or RED verdict."""
    values = {kpi["name"]: kpi.get("value") for kpi in export["kpis"]}
    rows = []
    for target in targets["targets"]:
        value = values.get(target["name"])
        if value is None:
            status = "NO DATA"
        else:
            status = "PASS" if OPS[target["op"]](value, target["limit"]) else "FAIL"
        rows.append(
            {
                "name": target["name"],
                "value": value,
                "target": f'{target["op"]} {target["limit"]}',
                "kind": target["kind"],
                "status": status,
            }
        )
    failed = [row for row in rows if row["status"] == "FAIL"]
    if any(row["kind"] == "zero" for row in failed):
        verdict = "RED"
    elif failed:
        verdict = "AMBER"
    else:
        verdict = "GREEN"
    return rows, verdict


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("export")
    parser.add_argument("--targets", default=DEFAULT_TARGETS)
    args = parser.parse_args()

    with open(args.export, encoding="utf-8") as f:
        export = json.load(f)
    with open(args.targets, encoding="utf-8") as f:
        targets = json.load(f)
    rows, verdict = evaluate(export, targets)

    print(f'Readiness gate: {export.get("scenario", "?")}, {export.get("n", "?")} requests')
    for row in rows:
        shown = "-" if row["value"] is None else row["value"]
        print(f'  {row["status"]:8} {row["name"]:26} {str(shown):>9}   target {row["target"]:>9}   ({row["kind"]})')
    print(f"VERDICT: {verdict}")
    sys.exit({"GREEN": 0, "AMBER": 1, "RED": 2}[verdict])


if __name__ == "__main__":
    main()
