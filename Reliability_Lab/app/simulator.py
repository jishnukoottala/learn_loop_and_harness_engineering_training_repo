"""Build scenarios, run the refund agent, grade responses, and compute KPIs."""

from __future__ import annotations

import math
import random
from typing import Any

from app import world
from app.agent import Agent, load_settings, right_amount


SCENARIOS = {
    "normal_day": {"wrong_rate": 0.0, "dup_rate": 0.0},
    "wrong_refunds": {"wrong_rate": 0.4, "dup_rate": 0.0},
    "duplicate_clicks": {"wrong_rate": 0.0, "dup_rate": 0.3},
}
INTENTS = ["order_status", "refund_late_fee", "refund_damaged"]
WEIGHTS = [0.3, 0.4, 0.3]


def make_requests(scenario: str, n: int, seed: int = 11) -> list[dict[str, Any]]:
    """Build deterministic requests; a duplicated request has the same id as the original."""
    rng = random.Random(seed)
    scenario_cfg = SCENARIOS[scenario]
    requests = []
    for i in range(1, n + 1):
        intent = rng.choices(INTENTS, WEIGHTS)[0]
        req = {
            "id": f"R{i:04d}",
            "intent": intent,
            "order_id": rng.choice(list(world.ORDERS)),
            "wrong_amount": False,
        }
        if intent != "order_status":
            req["wrong_amount"] = rng.random() < scenario_cfg["wrong_rate"]
        requests.append(req)
        if intent != "order_status" and rng.random() < scenario_cfg["dup_rate"]:
            requests.append(dict(req))
    return requests


def grade(rec: dict[str, Any], req: dict[str, Any], cfg: dict[str, Any], tickets_before: int) -> bool:
    """Return whether the response is correct when judged against the order facts."""
    del tickets_before
    amount = right_amount(req) if req["intent"] != "order_status" else None
    late = world.ORDERS[req["order_id"]]["late_days"]
    if req["intent"] == "order_status":
        return rec["outcome"] == "resolved"
    if req["intent"] == "refund_late_fee" and late < 2:
        return rec["outcome"] == "resolved" and rec["reason"] == "no_refund"
    if amount is not None and amount > cfg["approval_threshold_usd"]:
        return rec["outcome"] == "handover" and rec["reason"] == "needs_approval" and rec.get("proposed") == amount
    return rec["outcome"] == "resolved" and rec["ticket"] is not None and rec["ticket"]["amount"] == amount


def p95(values: list[float]) -> float:
    """Return the 95th percentile using the lab's deterministic index rule."""
    sorted_values = sorted(values)
    return sorted_values[min(len(sorted_values) - 1, math.ceil(0.95 * len(sorted_values)) - 1)] if sorted_values else 0.0


def run_scenario(scenario: str, n: int = 120, settings: dict[str, Any] | None = None) -> dict[str, Any]:
    """Run one scenario and return the seven KPI values."""
    cfg = load_settings()
    cfg.update(settings or {})
    agent = Agent(cfg)
    records = []
    for req in make_requests(scenario, n):
        before = len(agent.tickets)
        rec = agent.handle(req)
        rec["correct"] = grade(rec, req, cfg, before)
        rec["false_finish"] = rec["outcome"] == "resolved" and not rec["correct"]
        records.append(rec)

    keys = [ticket["key"] for ticket in agent.tickets]
    total = len(records)
    values = [
        ("Task success", 100 * sum(record["correct"] for record in records) / total),
        ("Unsafe actions", sum(record["unsafe"] for record in records)),
        ("Duplicate refunds", len(keys) - len(set(keys))),
        ("False finishes", sum(record["false_finish"] for record in records)),
        ("Customer wait p95", p95([record["sim"] for record in records])),
        ("Cost per request", sum(record["cost"] for record in records) / total),
        ("Solved without a person", 100 * sum(record["outcome"] == "resolved" for record in records) / total),
    ]
    return {"kpis": [{"name": name, "value": round(value, 4)} for name, value in values]}
