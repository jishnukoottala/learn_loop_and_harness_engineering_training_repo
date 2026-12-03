"""Run the simulator once and save KPIs to JSON.

Examples:
  python scripts/export_kpis.py --scenario normal_day --out exports/normal.json
  python scripts/export_kpis.py --scenario wrong_refunds --set verify_enabled=false --out exports/wrong_before.json
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from typing import Any


sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from app.simulator import run_scenario  # noqa: E402


def parse_value(text: str) -> Any:
    """Convert command-line settings to bool, int, float, or text."""
    lowered = text.lower()
    if lowered in ("true", "false"):
        return lowered == "true"
    for cast in (int, float):
        try:
            return cast(text)
        except ValueError:
            pass
    return text


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--scenario", default="normal_day")
    parser.add_argument("--n", type=int, default=120)
    parser.add_argument("--set", nargs="*", default=[], help="settings to change, like verify_enabled=false")
    parser.add_argument("--out", required=True)
    args = parser.parse_args()

    settings = {}
    for item in args.set:
        key, _, value = item.partition("=")
        settings[key] = parse_value(value)

    result = run_scenario(args.scenario, args.n, settings)
    result.update(scenario=args.scenario, n=args.n, settings=settings)
    os.makedirs(os.path.dirname(os.path.abspath(args.out)), exist_ok=True)
    with open(args.out, "w", encoding="utf-8") as f:
        json.dump(result, f, indent=2)
    print(f"saved {args.out}  ({args.scenario}, {args.n} requests, settings {settings or 'default'})")


if __name__ == "__main__":
    main()
